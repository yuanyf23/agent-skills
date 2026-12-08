"""在 CAXA 里把图纸放大到指定区域再截图，用于核对最终的**显示效果**（字形、居中、压线）。

DXF 文本只能证明坐标，证明不了 CAXA 用 CXGDT.ttf 渲染出来的样子，所以要有这一步。

用法：
    python zoom_grab.py <输出png> <相对X> <相对Y> <滚轮档数>

相对坐标是相对 CAXA 窗口左上角的像素位置，滚轮档数为正表示放大（每档约 1.1 倍）。
先用 win_grab.py 抓一张整窗图，量出目标区域在窗口里的像素位置即可。

实现要点：CAXA 的缩放只认光标下的滚轮，命令行注入 ZOOM 常常只把字打进命令行不回车，不可靠。
"""
import ctypes
import ctypes.wintypes as wt
import sys
import time

import win_grab

user32 = ctypes.windll.user32
user32.SetProcessDPIAware()
MOUSEEVENTF_WHEEL = 0x0800


def foreground(hwnd):
    """把窗口拉到前台（SetForegroundWindow 对非前台进程会失败，用 AttachThreadInput 接管）。"""
    fg = user32.GetForegroundWindow()
    fg_tid = user32.GetWindowThreadProcessId(fg, None)
    my_tid = ctypes.windll.kernel32.GetCurrentThreadId()
    tgt_tid = user32.GetWindowThreadProcessId(hwnd, None)
    user32.AttachThreadInput(my_tid, fg_tid, True)
    user32.AttachThreadInput(my_tid, tgt_tid, True)
    user32.ShowWindow(hwnd, 9)
    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)
    user32.AttachThreadInput(my_tid, fg_tid, False)
    user32.AttachThreadInput(my_tid, tgt_tid, False)
    time.sleep(0.6)


def wheel_at(x, y, ticks):
    user32.SetCursorPos(int(x), int(y))
    time.sleep(0.3)
    step = 120 if ticks > 0 else -120
    for _ in range(abs(ticks)):
        user32.mouse_event(MOUSEEVENTF_WHEEL, 0, 0, step, 0)
        time.sleep(0.12)
    time.sleep(0.8)


def main(out, rx, ry, ticks, kw="CAXA"):
    hits = win_grab.find_window(kw)
    if not hits:
        print("NO WINDOW")
        return 1
    hwnd, title, w, h = hits[0]
    r = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    print("window=%dx%d at (%d,%d)  %s" % (w, h, r.left, r.top, title[:60]))
    foreground(hwnd)
    wheel_at(r.left + rx, r.top + ry, ticks)
    # 抓图前把光标挪到标题栏外面的空白处：CAXA 会在光标位置画十字光标，
    # 停在标题栏里会污染截图（量字位时尤其碍事）。
    user32.SetCursorPos(r.left + 30, r.top + 30)
    time.sleep(0.5)
    ok, size = win_grab.grab(hwnd, out)
    print("saved", out, size, "printwindow_ok=", ok)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4])))
