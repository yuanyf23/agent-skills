"""用 CAXA 真实打开图纸并截图，用于核对最终显示效果（而不是只读 DXF 文本）。

用法：
    python verify_drawing.py <图纸路径> <输出png> [裁剪框像素 x1,y1,x2,y2] [放大倍数]

全过程在一个进程内完成：启动 CAXA → 等窗口 → 截图 → 结束 CAXA。
CAXA 打开时会自动把整张图缩放到窗口内，所以整窗截图即可，需要看清细节再用裁剪框放大。
"""
import os
import subprocess
import sys
import time

import win_grab

CAXA_EXE = os.environ.get("CAXA_EXE") or r"D:\Program Files\CAXA\CAXA CAD\2025\Bin\CDRAFT_M.exe"


def kill_caxa():
    subprocess.run(["taskkill", "/F", "/IM", "CDRAFT_M.exe"], capture_output=True)
    time.sleep(1.2)


def wait_window(keyword, timeout=90):
    t0 = time.time()
    while time.time() - t0 < timeout:
        hits = win_grab.find_window(keyword)
        if hits:
            return hits[0]
        time.sleep(1.0)
    return None


def main(path, out, crop=None, scale=1):
    kill_caxa()
    if os.path.exists(CAXA_EXE):
        subprocess.Popen([CAXA_EXE, path])
    else:
        os.startfile(path)
    hit = wait_window("CAXA")
    if not hit:
        print("NO WINDOW")
        return 1
    hwnd, title, w, h = hit
    print("window:", title[:80], w, h)
    time.sleep(4.0)                     # 等图纸加载完再抓，否则抓到空白画布
    ok, size = win_grab.grab(hwnd, out)
    print("saved", out, size, "printwindow_ok=", ok)
    if crop:
        from PIL import Image
        im = Image.open(out)
        c = im.crop(tuple(int(v) for v in crop))
        if scale > 1:
            c = c.resize((c.width * scale, c.height * scale), Image.LANCZOS)
        c.save(out.replace(".png", "_crop.png"))
        print("crop ->", out.replace(".png", "_crop.png"), c.size)
    kill_caxa()
    return 0


if __name__ == "__main__":
    cr = None
    sc = 1
    if len(sys.argv) > 3:
        cr = [float(v) for v in sys.argv[3].split(",")]
    if len(sys.argv) > 4:
        sc = int(sys.argv[4])
    sys.exit(main(sys.argv[1], sys.argv[2], cr, sc))
