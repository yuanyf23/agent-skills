"""把一条命令真正敲进 CAXA 的命令行（含回车），用于 ZOOM 等视图操作。

为什么不用 MCP 的 send_command：它常常只把字符打进命令行、不发回车，
结果命令停在输入行上，图形毫无反应。

用法：
    python caxa_cmd.py ZOOM
    python caxa_cmd.py "ZOOM" "A"       # 多条按顺序发，每条各自回车
"""
import ctypes
import ctypes.wintypes as wt
import sys
import time

import win_grab

user32 = ctypes.windll.user32
user32.SetProcessDPIAware()

KEYEVENTF_KEYUP = 0x2
VK_RETURN = 0x0D


def foreground(hwnd):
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


def type_text(s):
    for ch in s:
        vk_sc = user32.VkKeyScanW(ord(ch))
        vk, shift = vk_sc & 0xFF, (vk_sc >> 8) & 0xFF
        if vk == 0xFF:
            continue
        if shift & 1:
            user32.keybd_event(0x10, 0, 0, 0)
        user32.keybd_event(vk, 0, 0, 0)
        time.sleep(0.02)
        user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
        if shift & 1:
            user32.keybd_event(0x10, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.03)


def enter():
    user32.keybd_event(VK_RETURN, 0, 0, 0)
    time.sleep(0.03)
    user32.keybd_event(VK_RETURN, 0, KEYEVENTF_KEYUP, 0)


def click(x, y):
    """在画布上点一下，把键盘焦点从功能区抢回绘图区（否则敲的字只堆在命令行不执行）。"""
    user32.SetCursorPos(int(x), int(y))
    time.sleep(0.2)
    user32.mouse_event(0x0002, 0, 0, 0, 0)          # LEFTDOWN
    time.sleep(0.05)
    user32.mouse_event(0x0004, 0, 0, 0, 0)          # LEFTUP
    time.sleep(0.4)


def main(cmds):
    hits = win_grab.find_window("CAXA")
    if not hits:
        print("NO WINDOW")
        return 1
    hwnd, title, w, h = hits[0]
    foreground(hwnd)
    r = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    click(r.left + int(w * 0.55), r.top + int(h * 0.45))
    for c in cmds:
        type_text(c)
        time.sleep(0.2)
        enter()
        time.sleep(1.0)
        print("sent:", c)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
