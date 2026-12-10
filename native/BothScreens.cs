// OmniDL "Both Screens" native-messaging helper (Chrome, Edge, Brave). One message per run:
//   {"cmd":"both","span":"all"|"pair"}  stretch the browser's fullscreen window over every screen (or this one + its neighbour)
//   {"cmd":"one"}                        back to the screen under the mouse
//   {"cmd":"ping"}                       how many screens, total size
// Plain window moves only: it never reads, changes or saves what a page shows. C# 5, builds with the csc.exe in Windows.
using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;

static class BothScreens
{
    [StructLayout(LayoutKind.Sequential)] struct RECT { public int L, T, R, B; }
    [StructLayout(LayoutKind.Sequential)] struct POINT { public int X, Y; }
    [StructLayout(LayoutKind.Sequential)] struct MONITORINFO { public int Size; public RECT Mon, Work; public uint Flags; }
    [StructLayout(LayoutKind.Sequential)] struct PBI { public IntPtr A, Peb, B, C, Pid, Parent; }
    delegate bool EnumProc(IntPtr h, IntPtr l);
    delegate bool MonProc(IntPtr m, IntPtr dc, ref RECT r, IntPtr l);

    [DllImport("user32")] static extern bool SetProcessDpiAwarenessContext(IntPtr v);
    [DllImport("user32")] static extern bool SetProcessDPIAware();
    [DllImport("user32")] static extern int GetSystemMetrics(int i);
    [DllImport("user32")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32")] static extern bool EnumWindows(EnumProc p, IntPtr l);
    [DllImport("user32")] static extern bool EnumDisplayMonitors(IntPtr dc, IntPtr clip, MonProc p, IntPtr l);
    [DllImport("user32")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32")] static extern bool IsIconic(IntPtr h);
    [DllImport("user32")] static extern int GetWindowLong(IntPtr h, int i);
    [DllImport("user32")] static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32")] static extern uint GetWindowThreadProcessId(IntPtr h, out int pid);
    [DllImport("user32", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
    [DllImport("user32")] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int w, int hh, uint f);
    [DllImport("user32")] static extern bool GetCursorPos(out POINT p);
    [DllImport("user32")] static extern IntPtr MonitorFromPoint(POINT p, uint f);
    [DllImport("user32")] static extern IntPtr MonitorFromWindow(IntPtr h, uint f);
    [DllImport("user32")] static extern bool GetMonitorInfo(IntPtr m, ref MONITORINFO i);
    [DllImport("ntdll")] static extern int NtQueryInformationProcess(IntPtr p, int c, ref PBI i, int n, out int got);

    static int browser;      // the browser process that started us
    static EnumProc keep;    // keeps the callback alive during EnumWindows

    static int ParentOf(Process p)
    {
        PBI i = new PBI(); int got;
        return NtQueryInformationProcess(p.Handle, 0, ref i, Marshal.SizeOf(typeof(PBI)), out got) == 0 ? (int)i.Parent.ToInt64() : 0;
    }

    static int BrowserPid()
    {
        int pid = ParentOf(Process.GetCurrentProcess());
        try { Process p = Process.GetProcessById(pid); if (p.ProcessName.Equals("cmd", StringComparison.OrdinalIgnoreCase)) pid = ParentOf(p); }
        catch (Exception) { }
        return pid;
    }

    static RECT All()
    {
        RECT r; r.L = GetSystemMetrics(76); r.T = GetSystemMetrics(77);
        r.R = r.L + GetSystemMetrics(78); r.B = r.T + GetSystemMetrics(79);
        return r;
    }

    static System.Collections.Generic.List<RECT> mons = new System.Collections.Generic.List<RECT>();

    // This screen plus the screen right beside it (left if there is none on the right).
    static RECT Pair(IntPtr h)
    {
        RECT me = Monitor(MonitorFromWindow(h, 2)), best = me; int gap = int.MaxValue;
        foreach (RECT m in mons)
        {
            if (Same(m, me) || m.T >= me.B || m.B <= me.T) continue;
            int d = m.L >= me.R ? m.L - me.R : (m.R <= me.L ? me.L - m.R + 1 : int.MaxValue);
            if (d < gap) { gap = d; best = m; }
        }
        RECT u; u.L = Math.Min(me.L, best.L); u.T = Math.Min(me.T, best.T); u.R = Math.Max(me.R, best.R); u.B = Math.Max(me.B, best.B);
        return u;
    }

    // Where one screen ends and the next begins, counted from the left edge of the window (for bezel correction).
    static string Cuts(RECT to)
    {
        StringBuilder s = new StringBuilder();
        foreach (RECT m in mons)
            if (m.L > to.L && m.L < to.R) s.Append(s.Length > 0 ? "," : "").Append(m.L - to.L);
        return "[" + s + "]";
    }

    static RECT Monitor(IntPtr m)
    {
        MONITORINFO i = new MONITORINFO(); i.Size = Marshal.SizeOf(typeof(MONITORINFO));
        GetMonitorInfo(m, ref i);
        return i.Mon;
    }

    static bool Same(RECT a, RECT b) { return a.L == b.L && a.T == b.T && a.R == b.R && a.B == b.B; }

    static bool IsFullscreen(IntPtr h)
    {
        if (h == IntPtr.Zero || !IsWindowVisible(h) || IsIconic(h)) return false;
        int pid; GetWindowThreadProcessId(h, out pid);
        if (pid != browser || (GetWindowLong(h, -16) & 0x00C00000) == 0x00C00000) return false;
        StringBuilder c = new StringBuilder(64); GetClassName(h, c, 64);
        if (c.ToString() != "Chrome_WidgetWin_1") return false;
        RECT r; GetWindowRect(h, out r);
        RECT m = Monitor(MonitorFromWindow(h, 2));
        return r.L <= m.L && r.T <= m.T && r.R >= m.R && r.B >= m.B - 2;   // whole monitor (Chrome trims 1 px in the background)
    }

    static IntPtr Find()
    {
        IntPtr f = GetForegroundWindow();
        if (IsFullscreen(f)) return f;
        IntPtr found = IntPtr.Zero;
        keep = delegate(IntPtr h, IntPtr l) { if (!IsFullscreen(h)) return true; found = h; return false; };
        EnumWindows(keep, IntPtr.Zero);
        return found;
    }

    static string Move(bool both, bool pair, Stopwatch t, int screens)
    {
        IntPtr h = Find();
        while (h == IntPtr.Zero && t.ElapsedMilliseconds < 4000) { Thread.Sleep(15); h = Find(); }
        if (h == IntPtr.Zero) return "{\"ok\":false,\"error\":\"no-fullscreen-window\"}";
        RECT to;
        if (both) to = pair && screens > 2 ? Pair(h) : All();
        else { POINT p; GetCursorPos(out p); to = Monitor(MonitorFromPoint(p, 2)); }
        int sets = 0;
        for (int i = 0; i < 10; i++)          // Chrome may still be finishing its own fullscreen move
        {
            RECT r; GetWindowRect(h, out r);
            if (!Same(r, to))
            {
                if (!IsFullscreen(h) || sets++ >= 5) break;
                SetWindowPos(h, IntPtr.Zero, to.L, to.T, to.R - to.L, to.B - to.T, 0x4 | 0x10 | 0x400 | 0x20);
            }
            if (i == 2) Reply(String.Format("{{\"ok\":true,\"x\":{0},\"y\":{1},\"w\":{2},\"h\":{3},\"screens\":{4},\"ms\":{5},\"cuts\":{6}}}",
                to.L, to.T, to.R - to.L, to.B - to.T, screens, t.ElapsedMilliseconds, Cuts(to)));   // answer early, keep watching
            Thread.Sleep(40);
        }
        return replied ? null : "{\"ok\":false,\"error\":\"left-fullscreen\"}";
    }

    static bool replied;

    static string Field(string json, string name)   // the messages are flat {"name":"word"} objects
    {
        Match m = Regex.Match(json, "\"" + name + "\"\\s*:\\s*\"([a-z]+)\"");
        return m.Success ? m.Groups[1].Value : "";
    }

    static void Reply(string json)
    {
        if (json == null || replied) return;
        replied = true;
        byte[] b = Encoding.UTF8.GetBytes(json);
        Stream o = Console.OpenStandardOutput();
        o.Write(BitConverter.GetBytes(b.Length), 0, 4); o.Write(b, 0, b.Length); o.Flush();
    }

    static byte[] Read(Stream s, int n)
    {
        byte[] b = new byte[n]; int at = 0;
        while (at < n) { int got = s.Read(b, at, n - at); if (got <= 0) return null; at += got; }
        return b;
    }

    static int Main()
    {
        Stopwatch t = Stopwatch.StartNew();
        try { if (!SetProcessDpiAwarenessContext(new IntPtr(-4))) SetProcessDPIAware(); }
        catch (EntryPointNotFoundException) { SetProcessDPIAware(); }
        Stream si = Console.OpenStandardInput();
        byte[] len = Read(si, 4);
        if (len == null) return 1;
        int n = BitConverter.ToInt32(len, 0);
        if (n <= 0 || n > 65536) return 1;
        byte[] body = Read(si, n);
        if (body == null) return 1;
        string msg = Encoding.UTF8.GetString(body);
        int screens = 0;
        MonProc mp = delegate(IntPtr m, IntPtr dc, ref RECT r, IntPtr l) { screens++; mons.Add(Monitor(m)); return true; };
        EnumDisplayMonitors(IntPtr.Zero, IntPtr.Zero, mp, IntPtr.Zero);
        GC.KeepAlive(mp);
        browser = BrowserPid();
        string cmd = Field(msg, "cmd");
        if (cmd == "both") Reply(Move(true, Field(msg, "span") == "pair", t, screens));
        else if (cmd == "one") Reply(Move(false, false, t, screens));
        else { RECT a = All(); Reply(String.Format("{{\"ok\":true,\"screens\":{0},\"w\":{1},\"h\":{2},\"cuts\":{3}}}", screens, a.R - a.L, a.B - a.T, Cuts(a))); }
        return 0;
    }
}
