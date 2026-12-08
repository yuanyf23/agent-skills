"""批量把指定 DXF 用 CAXA 另存为原生 exb。

步骤：结束旧实例 → 用关联程序打开 DXF → 等窗口 → Ctrl+Shift+S → 填文件名 → 保存
→ 校验 OLE 头 → 用临时名替换正式文件名（避免覆盖确认框）。

用法：
    CAXA_DEST=<交付目录> python exbify.py            # 转 exbify.JOBS 里的默认清单
    CAXA_DEST=<交付目录> python exbify.py a.dxf b.dxf  # 转命令行指定的 DXF（stem 自动同名）
"""
import ctypes
import ctypes.wintypes as wt
import os
import shutil
import subprocess
import sys
import time

import caxa_saveas as CS

_HERE = os.path.dirname(os.path.abspath(__file__))
DEST = os.environ.get("CAXA_DEST") or os.path.join(os.path.dirname(_HERE), "out", "交付")

# 只在 DEST 里存在同名 DXF 时才会被转换；缺失的会打印 MISSING 跳过。
JOBS = [
    ("φ48圆柱夹块-A4竖放-完整图纸-20261113", "φ48圆柱夹块-A4竖放-完整图纸-20261113.dxf"),
    ("公司图框-A4竖放-空白模板-20261113", "公司图框-A4竖放-空白模板-20261113.dxf"),
]

if len(sys.argv) > 1:
    JOBS = [(os.path.splitext(os.path.basename(p))[0], os.path.basename(p)) for p in sys.argv[1:]]

user32 = ctypes.windll.user32

# 必须用 CAXA 可执行文件直接打开；os.startfile 依赖 .dxf 文件关联，机器上关联可能已被别的
# 软件抢走，那样根本不会出现 CAXA 窗口（表现为 NO WINDOW）。
CAXA_EXE = os.environ.get("CAXA_EXE") or r"D:\Program Files\CAXA\CAXA CAD\2025\Bin\CDRAFT_M.exe"


def kill_caxa():
    subprocess.run(["taskkill", "/F", "/IM", "CDRAFT_M.exe"],
                   capture_output=True)
    time.sleep(1.2)


def open_in_caxa(path):
    if os.path.exists(CAXA_EXE):
        subprocess.Popen([CAXA_EXE, path])
    else:
        os.startfile(path)


def wait_window(keyword, timeout=60):
    """等 CAXA 主窗口出现：标题里带本次文件名即可（不限定 .dxf 后缀）。"""
    t0 = time.time()
    while time.time() - t0 < timeout:
        for h, _, title, pid in CS.find_windows(keyword):
            if "caxa" in title.lower() or "电子图板" in title:
                return h, title, pid
        time.sleep(1.0)
    return None, None, None


def main():
    for stem, dxf in JOBS:
        src = os.path.join(DEST, dxf)
        final = os.path.join(DEST, stem + ".exb")
        tmp_name = stem + "_tmp.exb"
        tmp = os.path.join(DEST, tmp_name)

        print("\n=== %s ===" % stem)
        if not os.path.exists(src):
            print("  MISSING dxf:", src)
            continue
        kill_caxa()
        for stale in (tmp,):
            if os.path.exists(stale):
                try:
                    os.remove(stale)
                except OSError:
                    pass
        open_in_caxa(src)                      # 用 CAXA 打开（不走文件关联）
        hwnd, title, pid = wait_window(stem[:10])
        if not hwnd:
            print("  NO WINDOW")
            continue
        print("  opened:", title[:70])
        time.sleep(2.5)
        rc = CS.main(tmp, stem[:10])
        print("  saveas rc:", rc)
        time.sleep(1.5)
        # 保存后 CAXA 仍把临时文件当作当前文档占着句柄，必须先关掉才能改名。
        kill_caxa()
        time.sleep(1.2)
        if os.path.exists(tmp):
            with open(tmp, "rb") as f:
                head = f.read(8)
            ok = head == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
            print("  exb size=%d ole=%s" % (os.path.getsize(tmp), ok))
            if ok:
                # 用 os.replace 原子改名：不用 copyfile+remove，
                # 某些环境把 os.remove/shutil.rmtree 拦到回收站 API，会直接抛 OSError。
                for attempt in range(6):
                    try:
                        os.replace(tmp, final)
                        print("  -> written:", os.path.basename(final))
                        break
                    except PermissionError:
                        time.sleep(1.5)          # 句柄还没释放，等一会儿再改名
                else:
                    print("  RENAME FAILED, keep tmp for inspection")
            else:
                print("  NOT OLE, keep tmp for inspection")
        else:
            print("  NO OUTPUT FILE")
    kill_caxa()
    print("\nALL DONE")


if __name__ == "__main__":
    main()
