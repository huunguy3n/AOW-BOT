// AOW-BOT.exe: mo boot.pyc bang Python di kem trong runtime\. Bien dich bang csc.exe cua .NET Framework
// (co san tren Windows) - xem tools/build_release.py.
using System;
using System.Diagnostics;
using System.IO;
using System.Text;

internal static class Launcher
{
    private static string Quote(string a)
    {
        if (a.Length > 0 && a.IndexOfAny(new[] { ' ', '\t', '"' }) < 0) return a;
        var sb = new StringBuilder("\"");
        int slashes = 0;
        foreach (char c in a)
        {
            if (c == '\\') { slashes++; continue; }
            sb.Append('\\', c == '"' ? slashes * 2 + 1 : slashes);
            slashes = 0;
            sb.Append(c);
        }
        sb.Append('\\', slashes * 2);
        return sb.Append('"').ToString();
    }

    private static int Main(string[] args)
    {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        var cmd = new StringBuilder("-I -u " + Quote(Path.Combine(root, "boot.pyc")));
        foreach (var a in args) cmd.Append(' ').Append(Quote(a));
        var info = new ProcessStartInfo(Path.Combine(root, "runtime", "python.exe"), cmd.ToString())
        {
            UseShellExecute = false,
            WorkingDirectory = root
        };
        int code;
        Console.CancelKeyPress += (s, e) => { e.Cancel = true; };   // Ctrl+C: cho Python tu thoat
        try
        {
            using (var p = Process.Start(info))
            {
                p.WaitForExit();
                code = p.ExitCode;
            }
        }
        catch (Exception ex)
        {
            Console.WriteLine("Khong chay duoc runtime\\python.exe: " + ex.Message);
            code = 1;
        }
        if (code != 0 && !Console.IsInputRedirected)
        {
            Console.WriteLine();
            Console.WriteLine("Chuong trinh dung voi ma loi " + code + ". Xem thu muc logs\\. Bam Enter de dong.");
            Console.ReadLine();
        }
        return code;
    }
}
