"""打开 exb/dxf → 抓窗口 → 按图框线定位 → 量标题栏文字居中 → 输出局部放大图。

为什么需要它：预览 PNG 用的是替代字体（CXGDT.ttf 的 cmap PIL 读不出），只能看版式，
不能判断"字在格子里是否居中"。真正量居中必须在 CAXA 里量像素。

做法（不依赖任何固定缩放步长）：
  1. 用 PrintWindow 抓窗口位图（不抢焦点）；
  2. 在绘图区里找"贯穿整幅面的长直线"= 图框左右 / 上下边，得到 px/mm 与原点；
  3. 用图纸坐标（mm）直接换算出每个格子、每段文字的像素范围去量留白；
  4. 顺手把标题栏、主视图裁出来放大存盘，便于人眼复核。

用法：
    python check_drawing.py <exb或dxf路径> <输出目录>
    python check_drawing.py <路径> <输出目录> 5.0     # 指定目标 px/mm（默认自动适配整幅）
"""
import ctypes
import ctypes.wintypes as wt
import os
import subprocess
import sys
import time

import numpy as np
from PIL import Image

import win_grab

user32 = ctypes.windll.user32
user32.SetProcessDPIAware()

EXE = r"D:\Program Files\CAXA\CAXA CAD\2025\Bin\CDRAFT_M.exe"
MMW, MMH = 210.0, 297.0
# 绘图区搜索范围（避开左侧特性栏、上方功能区、下方状态栏）
CX0, CY0, CX1, CY1 = 380, 320, 2500, 1465


def open_file(path):
    """等窗口标题里出现本文件名，才算真的打开了（否则会抓到还没加载文档的空窗口）。"""
    stem = os.path.splitext(os.path.basename(path))[0][:12]
    subprocess.run(["taskkill", "/F", "/IM", "CDRAFT_M.exe"], capture_output=True)
    time.sleep(1.2)
    subprocess.Popen([EXE, path])
    for _ in range(45):
        time.sleep(1.0)
        for hit in win_grab.find_window("CAXA"):
            if stem in (hit[1] or ""):
                time.sleep(3.0)
                return hit
    return None, None, None, None


def shot(hwnd, path):
    win_grab.grab(hwnd, path)
    return np.array(Image.open(path).convert("L"))


def frame_of(a):
    """找图框边：先用长竖线定左右（竖线几乎贯穿绘图区），再以图框宽度为基准找上下边。

    注意横线**不能**用"占搜索宽度的百分比"卡：图框只有 210mm 宽，在宽屏上只占搜索区
    的 25~40%，卡 30% 会漏掉，导致 FRAME NOT FOUND。
    """
    sub = a[CY0:CY1, CX0:CX1] > 110
    h, w = sub.shape
    cols = sub.sum(axis=0).astype(float)
    rows = sub.sum(axis=1).astype(float)
    if cols.max() < 30 or rows.max() < 30:
        return None
    # 用"和最长线比"的相对阈值，不用占画布百分比：
    # 图框边是最长的线（竖边≈整幅高、横边≈整幅宽），标题栏/尺寸线都短得多。
    # 绝对百分比会在窗口或幅面变化时失效（曾被 0.6×宽度 卡掉，误把 y=7.4 当底边）。
    vx = [CX0 + i for i in range(w) if cols[i] >= 0.85 * cols.max()]
    hy = [CY0 + i for i in range(h) if rows[i] >= 0.85 * rows.max()]
    if len(vx) < 2 or len(hy) < 2:
        return None
    return min(vx), max(vx), min(hy), max(hy)


def wheel(x, y, ticks):
    """滚轮缩放：必须先点一下画布，否则窗口没焦点时滚轮不生效。"""
    user32.SetCursorPos(int(x), int(y))
    time.sleep(0.2)
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.06)
    user32.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(0.3)
    step = 120 if ticks > 0 else -120
    for _ in range(abs(ticks)):
        user32.mouse_event(0x0800, 0, 0, step, 0)
        time.sleep(0.1)
    time.sleep(0.8)


def main(src, outdir, target_ppm=0.0):
    os.makedirs(outdir, exist_ok=True)
    hwnd, title, w, h = open_file(src)
    if not hwnd:
        print("NO WINDOW")
        return 1
    print("win", w, h, (title or "")[:50])
    time.sleep(2.0)

    png = os.path.join(outdir, "_full.png")
    a = shot(hwnd, png)
    fr = frame_of(a)
    if not fr:
        print("FRAME NOT FOUND")
        subprocess.run(["taskkill", "/F", "/IM", "CDRAFT_M.exe"], capture_output=True)
        return 2
    L, R, T, B = fr
    ppm = (R - L) / MMW
    print("frame1 L=%d R=%d T=%d B=%d  %.2f px/mm" % (L, R, T, B, ppm))

    # 图太小就看不清字形，放大一档再重新定位（缩放会改变原点，必须重测）
    if target_ppm and ppm < target_ppm * 0.95:
        need = target_ppm / ppm
        ticks = max(1, min(4, int(round(np.log(need) / np.log(1.18)))))
        wheel((L + R) / 2.0, (T + B) / 2.0, ticks)
        a = shot(hwnd, png)
        fr2 = frame_of(a)
        if fr2:
            L, R, T, B = fr2
            ppm = (R - L) / MMW
            print("frame2 L=%d R=%d T=%d B=%d  %.2f px/mm" % (L, R, T, B, ppm))
        else:
            print("re-detect failed, keep first mapping")

    def px(x):
        return int(round(L + ppm * x))

    def py(y):
        return int(round(B - ppm * y))

    img = Image.open(png)
    up = max(1.0, min(4.0, 26.0 / (ppm * 3.0)))     # 让 3mm 字高还原到约 26px

    # ---- 局部图：标题栏 / 主视图 ----
    for name, box in (("titleblock", (95, 0, 210, 60)), ("frontview", (30, 188, 172, 262))):
        b = (max(0, px(box[0])), max(0, py(box[3])), min(img.width, px(box[2])), min(img.height, py(box[1])))
        c = img.crop(b)
        c = c.resize((int(c.width * up), int(c.height * up)), Image.LANCZOS)
        c.save(os.path.join(outdir, "%s.png" % name))
        print("%-11s %s x%.1f -> %s" % (name, b, up, c.size))

    # ---- 量居中：标题栏主要字段 ----
    gray = np.array(img.convert("L")) > 110
    cells = [("零件名", 153.7, 210.0, 21.9, 43.4), ("材料", 97.3, 153.7, 21.9, 43.4),
             ("图号", 97.3, 153.7, 43.4, 58.0), ("公司名", 153.7, 210.0, 43.4, 58.0),
             ("共1页", 97.3, 153.7, 0.0, 7.4), ("比例", 153.7, 210.0, 0.0, 10.8)]
    print("\n%-6s %7s %7s %7s %7s %7s" % ("字段", "格宽", "字宽", "左", "右", "偏心"))
    ins = 1.6                                   # 内缩，避开框线本身
    for name, x1, x2, y1, y2 in cells:
        cx1, cx2 = px(x1 + ins), px(x2 - ins)
        cy1, cy2 = py(y2 - ins), py(y1 + ins)
        sub = gray[cy1:cy2, cx1:cx2]
        ys, xs = np.nonzero(sub)
        if len(xs) == 0:
            print("%-6s  空" % name)
            continue
        left = xs.min() / ppm + ins
        right = (sub.shape[1] - 1 - xs.max()) / ppm + ins
        print("%-6s %7.1f %7.2f %7.2f %7.2f %+7.2f%s"
              % (name, x2 - x1, (xs.max() - xs.min() + 1) / ppm, left, right,
                 (right - left) / 2,
                 "  <== 偏" if abs((right - left) / 2) > 1.0 else ""))

    subprocess.run(["taskkill", "/F", "/IM", "CDRAFT_M.exe"], capture_output=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2],
                  float(sys.argv[3]) if len(sys.argv) > 3 else 0.0))
