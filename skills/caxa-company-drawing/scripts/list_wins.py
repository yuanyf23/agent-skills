"""列出某进程（默认 CAXA）的所有顶层窗口及可见性/标题/类名，用于发现模态弹窗。"""
import ctypes
import ctypes.wintypes as wt
import sys

user32 = ctypes.windll.user32
user32.SetProcessDPIAware()

PID = int(sys.argv[1]) if len(sys.argv) > 1 else None
KW = sys.argv[2].lower() if len(sys.argv) > 2 else "caxa"

rows = []


@ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
def cb(hwnd, _):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    cls = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, cls, 256)
    r = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    title = buf.value
    if KW in title.lower() or KW in cls.value.lower() or (PID and pid.value == PID and title):
        rows.append((hwnd, pid.value, bool(user32.IsWindowVisible(hwnd)), cls.value,
                     title, r.left, r.top, r.right - r.left, r.bottom - r.top))
    return True


user32.EnumWindows(cb, 0)
for h, pid, vis, cls, title, x, y, w, hh in rows:
    print("hwnd=%-9d pid=%-6d vis=%-5s %-28s (%d,%d %dx%d) %s"
          % (h, pid, vis, cls, x, y, w, hh, title))
if not rows:
    print("none")
