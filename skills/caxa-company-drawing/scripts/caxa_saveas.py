"""把 CAXA 当前打开的图纸「另存为」原生 exb（自动填路径 + 点保存 + 处理覆盖确认）。
用法: python caxa_saveas.py <目标exb全路径> [窗口标题关键字]
"""
import ctypes
import ctypes.wintypes as wt
import sys
import time

user32 = ctypes.windll.user32
user32.SetProcessDPIAware()

VK = {"ctrl": 0x11, "shift": 0x10}
KEYEVENTF_KEYUP = 0x2
BM_CLICK = 0xF5
WM_SETTEXT = 0x000C
WM_KEYDOWN, WM_KEYUP = 0x0100, 0x0101
VK_RETURN = 0x0D


def set_dialog_dir(dlg, target_dir):
    """把「另存文件」对话框的当前目录切到 target_dir。

    CAXA 的另存对话框会记住上次用过的目录，与新文件所在目录无关；只填文件名会存到旧目录去。
    这里在「保存在」下拉框里直接写入目录再回车，让它跳过去。
    """
    combos = [k for k in children(dlg) if k[1] == "ComboBox"]
    if not combos:
        print("  WARN: 找不到「保存在」下拉框，沿用对话框默认目录")
        return False
    combo = combos[0][0]
    inner = [h for h, cls, _ in children(combo) if cls == "Edit"]
    edit = inner[0] if inner else combo
    user32.SendMessageW(edit, WM_SETTEXT, 0, ctypes.c_wchar_p(target_dir))
    time.sleep(0.4)
    user32.PostMessageW(edit, WM_KEYDOWN, VK_RETURN, 0)
    user32.PostMessageW(edit, WM_KEYUP, VK_RETURN, 0)
    time.sleep(1.8)
    print("  dir ->", target_dir)
    return True


def find_windows(kw, cls=None, pid=None):
    out = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, _):
        c = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(h, c, 256)
        n = user32.GetWindowTextLengthW(h)
        b = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(h, b, n + 1)
        p = wt.DWORD()
        user32.GetWindowThreadProcessId(h, ctypes.byref(p))
        if not user32.IsWindowVisible(h):
            return True
        if kw and kw.lower() not in b.value.lower():
            return True
        if cls and c.value != cls:
            return True
        if pid and p.value != pid:
            return True
        out.append((h, c.value, b.value, p.value))
        return True

    user32.EnumWindows(cb, 0)
    return out


def children(hwnd):
    out = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, _):
        c = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(h, c, 256)
        n = user32.GetWindowTextLengthW(h)
        b = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(h, b, n + 1)
        out.append((h, c.value, b.value))
        return True

    user32.EnumChildWindows(hwnd, cb, 0)
    return out


def send_combo(keys):
    for k in keys:
        user32.keybd_event(VK[k], 0, 0, 0)
    for k in reversed(keys):
        user32.keybd_event(VK[k], 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.05)


def click_canvas(hwnd):
    """先真实点一下绘图区再发快捷键。

    实测：CAXA 启动后焦点可能落在特性栏/工具栏上，此时 Ctrl+Shift+S 完全无效
    （表现为 NO SAVE DIALOG）。点一下画布把焦点交回绘图区即可。
    """
    r = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    x = r.left + (r.right - r.left) // 2
    y = r.top + (r.bottom - r.top) // 3
    user32.SetCursorPos(x, y)
    time.sleep(0.15)
    user32.mouse_event(0x0002, 0, 0, 0, 0)      # LEFTDOWN
    time.sleep(0.08)
    user32.mouse_event(0x0004, 0, 0, 0, 0)      # LEFTUP
    time.sleep(0.6)


def main(target, kw):
    wins = find_windows(kw)
    if not wins:
        print("NO CAXA WINDOW")
        return 1
    hwnd, _, title, pid = wins[0]
    print("window:", title)
    # Windows 限制非前台进程调用 SetForegroundWindow：用 AttachThreadInput 强行接管前台
    fg = user32.GetForegroundWindow()
    fg_tid = user32.GetWindowThreadProcessId(fg, None)
    my_tid = ctypes.windll.kernel32.GetCurrentThreadId()
    tgt_tid = user32.GetWindowThreadProcessId(hwnd, None)
    user32.AttachThreadInput(my_tid, fg_tid, True)
    user32.AttachThreadInput(my_tid, tgt_tid, True)
    user32.ShowWindow(hwnd, 9)
    user32.BringWindowToTop(hwnd)
    ok = user32.SetForegroundWindow(hwnd)
    user32.AttachThreadInput(my_tid, fg_tid, False)
    user32.AttachThreadInput(my_tid, tgt_tid, False)
    time.sleep(0.7)
    fg = user32.GetForegroundWindow()
    print("foreground match:", fg == hwnd, "setfg_ok:", ok)

    # 复用已打开的「另存文件」对话框，否则用 Ctrl+Shift+S 打开
    dlg = None
    for h, cls, t, p in find_windows("另存", cls="#32770", pid=pid):
        dlg = (h, t)
        break
    if dlg:
        print("reuse dialog:", dlg)
    else:
        click_canvas(hwnd)
        user32.keybd_event(0x11, 0, 0, 0)
        user32.keybd_event(0x10, 0, 0, 0)
        user32.keybd_event(0x53, 0, 0, 0)
        time.sleep(0.05)
        user32.keybd_event(0x53, 0, KEYEVENTF_KEYUP, 0)
        user32.keybd_event(0x10, 0, KEYEVENTF_KEYUP, 0)
        user32.keybd_event(0x11, 0, KEYEVENTF_KEYUP, 0)
        for _ in range(14):
            time.sleep(0.5)
            for h, cls, t, p in find_windows("另存", cls="#32770", pid=pid):
                dlg = (h, t)
                break
            if dlg:
                break
    if not dlg:
        print("NO SAVE DIALOG")
        return 2
    print("dialog:", dlg)

    import os as _os
    kids = children(dlg[0])
    combos = [k for k in kids if k[1] in ("ComboBox", "ComboBoxEx32")]
    print("combos:", [(k[2]) for k in combos][:6])
    edits = [k for k in kids if k[1] == "Edit"]
    print("edits:", edits[:5])
    if not edits:
        print("NO EDIT CONTROL")
        return 3
    # 文件名输入框通常是最下面的 Edit。**直接填绝对路径**：实测 CAXA 2025 接受，
    # 且能避免对话框「记住上次目录」把文件存到别处（切「保存在」下拉框无效）。
    edit = edits[-1][0]
    user32.SendMessageW(edit, WM_SETTEXT, 0,
                        ctypes.c_wchar_p(_os.path.abspath(target)))
    time.sleep(0.5)

    btns = [k for k in kids if k[1] == "Button" and k[2].strip().startswith("保存")]
    print("buttons:", [k[2] for k in kids if k[1] == "Button"])
    if not btns:
        print("NO SAVE BUTTON")
        return 4
    user32.PostMessageW(btns[0][0], BM_CLICK, 0, 0)
    time.sleep(2.0)

    # 覆盖确认
    for _ in range(8):
        conf = find_windows("", cls="#32770", pid=pid)
        if conf:
            ck = children(conf[0][0])
            names = [k[2] for k in ck if k[1] == "Button"]
            print("confirm dialog buttons:", names)
            yes = [k for k in ck if k[1] == "Button" and k[2].strip() in ("是(Y)", "是", "Yes", "&Yes")]
            if yes:
                user32.PostMessageW(yes[0][0], BM_CLICK, 0, 0)
                time.sleep(1.5)
            break
        time.sleep(0.5)
    print("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "CAXA CAD"))
