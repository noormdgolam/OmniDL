"""Run a command on an INVISIBLE Windows desktop, so real Chrome can be tested without touching your screens.
python hidden.py <log file> <seconds> <command...>
"""
import ctypes, msvcrt, subprocess, sys
from ctypes import wintypes

u, k = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)


class SI(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("r", wintypes.LPWSTR), ("lpDesktop", wintypes.LPWSTR), ("t", wintypes.LPWSTR)] + \
        [(f"d{i}", wintypes.DWORD) for i in range(7)] + [("flags", wintypes.DWORD), ("w", wintypes.WORD), ("cb2", wintypes.WORD),
         ("p", ctypes.c_void_p), ("hin", wintypes.HANDLE), ("hout", wintypes.HANDLE), ("herr", wintypes.HANDLE)]


class PI(ctypes.Structure):
    _fields_ = [("hp", wintypes.HANDLE), ("ht", wintypes.HANDLE), ("pid", wintypes.DWORD), ("tid", wintypes.DWORD)]


def main():
    log, secs, cmd = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
    u.CreateDesktopW.restype = wintypes.HANDLE
    u.CreateDesktopW.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    assert u.CreateDesktopW("both_screens_test", None, None, 0, 0x10000000, None), ctypes.get_last_error()
    f = open(log, "wb")
    h = msvcrt.get_osfhandle(f.fileno())
    k.SetHandleInformation.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD]
    k.SetHandleInformation(h, 1, 1)
    si, pi = SI(), PI()
    si.cb, si.lpDesktop, si.flags, si.hout, si.herr = ctypes.sizeof(SI), "both_screens_test", 0x100, h, h
    line = ctypes.create_unicode_buffer(subprocess.list2cmdline(cmd))
    assert k.CreateProcessW(None, line, None, None, True, 0x08004000, None, None, ctypes.byref(si), ctypes.byref(pi)), ctypes.get_last_error()
    k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    if k.WaitForSingleObject(pi.hp, secs * 1000):
        subprocess.run(["taskkill", "/PID", str(pi.pid), "/T", "/F"], capture_output=True)
        print("TIMEOUT")
    code = wintypes.DWORD()
    k.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    k.GetExitCodeProcess(pi.hp, ctypes.byref(code))
    f.close()
    sys.stdout.buffer.write(open(log, "rb").read())
    return code.value


if __name__ == "__main__":
    raise SystemExit(main())
