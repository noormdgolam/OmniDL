"""Helper for e2e.mjs on the invisible desktop: real focus and real keys for the test browser.
    python wake.py click   one click in an empty place of each Chrome window (the browser only allows fullscreen with focus)
    python wake.py esc     the Esc key (CDP key events do not leave fullscreen)
Prints each Chrome window's place and size.
"""
import ctypes, sys, time
from ctypes import wintypes

u, k = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
k.OpenProcess.restype = wintypes.HANDLE


def chrome(h):
    name = ctypes.create_unicode_buffer(64)
    u.GetClassNameW(h, name, 64)
    r = wintypes.RECT(); u.GetWindowRect(h, ctypes.byref(r))
    if name.value != "Chrome_WidgetWin_1" or not u.IsWindowVisible(h) or r.right - r.left < 300:
        return None
    pid = wintypes.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(pid))
    p = k.OpenProcess(0x1000, False, pid.value)
    buf, n = ctypes.create_unicode_buffer(520), wintypes.DWORD(520)
    ok = k.QueryFullProcessImageNameW(p, 0, buf, ctypes.byref(n)); k.CloseHandle(p)
    return r if ok and buf.value.lower().endswith("\chrome.exe") else None


found = []
u.EnumWindows(ENUM(lambda h, _: (found.append((h, chrome(h))) if chrome(h) else None, True)[1]), 0)
for h, r in found:
    if sys.argv[1:] == ["esc"]:
        u.PostMessageW(h, 0x100, 0x1B, 0x00010001); u.PostMessageW(h, 0x101, 0x1B, 0xC0010001)
    elif sys.argv[1:] == ["click"]:
        u.SetForegroundWindow(h)
        lp = (700 << 16) | 1200
        u.PostMessageW(h, 0x200, 0, lp); u.PostMessageW(h, 0x201, 1, lp); u.PostMessageW(h, 0x202, 0, lp)
        time.sleep(0.3)
    print(h, [r.left, r.top, r.right - r.left, r.bottom - r.top])
