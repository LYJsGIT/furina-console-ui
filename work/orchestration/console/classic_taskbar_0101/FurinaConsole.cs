// Small GUI host for the existing CPython 3.10 + PySide6 environment.
// The GUI lives here, not in a pythonw child. No packages are copied or installed.
using System;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;

[assembly: AssemblyTitle("芙宁娜桌宠控制台")]
[assembly: AssemblyDescription("芙宁娜桌宠控制台")]
[assembly: AssemblyProduct("芙宁娜桌宠控制台")]
[assembly: AssemblyVersion("3.15.0.0")]
[assembly: AssemblyFileVersion("3.15.0.0")]

internal static class FurinaConsole
{
    private const string AppId = "Furina.DesktopPet.Console";
    private const uint SearchDllLoadDir = 0x100;
    private const uint SearchSystem32 = 0x800;

    [DllImport("shell32.dll", CharSet = CharSet.Unicode, ExactSpelling = true)]
    private static extern int SetCurrentProcessExplicitAppUserModelID(string appID);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true, ExactSpelling = true)]
    private static extern IntPtr LoadLibraryExW(string path, IntPtr file, uint flags);
    [DllImport("user32.dll", CharSet = CharSet.Unicode, ExactSpelling = true)]
    private static extern int MessageBoxW(IntPtr hwnd, string text, string title, uint flags);
    [DllImport("python310.dll", CallingConvention = CallingConvention.Cdecl, ExactSpelling = true)]
    private static extern int Py_Main(int argc, IntPtr argv);

    private static void LoadRuntime(string home, string name)
    {
        string path = Path.Combine(home, name);
        if (!File.Exists(path) || LoadLibraryExW(path, IntPtr.Zero, SearchDllLoadDir | SearchSystem32) == IntPtr.Zero)
            throw new InvalidOperationException("runtime");
    }

    private static int RunPython(string[] args)
    {
        IntPtr[] strings = new IntPtr[args.Length + 1];
        IntPtr argv = Marshal.AllocHGlobal(strings.Length * IntPtr.Size);
        try
        {
            for (int i=0; i<args.Length; i++)
                strings[i] = Marshal.StringToHGlobalUni(args[i]);
            Marshal.Copy(strings, 0, argv, strings.Length);
            return Py_Main(args.Length, argv);
        }
        finally
        {
            foreach (IntPtr item in strings)
                if (item != IntPtr.Zero) Marshal.FreeHGlobal(item);
            Marshal.FreeHGlobal(argv);
        }
    }

    [STAThread]
    private static int Main(string[] options)
    {
        bool probe = options.Length == 1 && options[0] == "--check-host";
        if (options.Length > 1 || (options.Length == 1 && !probe &&
            options[0] != "--qq-settings" && options[0] != "--start-pet")) return 2;
        string phase = "设置任务栏标识";
        try
        {
            Marshal.ThrowExceptionForHR(SetCurrentProcessExplicitAppUserModelID(AppId));
            string dir = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
            Directory.SetCurrentDirectory(dir);
            phase = "定位桌宠运行环境";
            string env = Path.GetFullPath(Path.Combine(dir, @"..\..\..\shell\poc\.venv"));
            string interpreter = Path.Combine(env, @"Scripts\pythonw.exe");
            string script = Path.Combine(dir, probe ? "check_host.py" : "entry.pyw");
            string home = null;
            foreach (string line in File.ReadAllLines(Path.Combine(env, "pyvenv.cfg"), Encoding.UTF8))
            {
                int eq = line.IndexOf('=');
                if (eq > 0 && String.Equals(line.Substring(0,eq).Trim(), "home", StringComparison.OrdinalIgnoreCase))
                    home = line.Substring(eq+1).Trim();
            }
            if (String.IsNullOrEmpty(home) || !Path.IsPathRooted(home) ||
                !File.Exists(interpreter) || !File.Exists(script)) throw new FileNotFoundException();
            phase = "载入本机 Python 3.10";
            LoadRuntime(home, "python310.dll");
            LoadRuntime(home, "python3.dll");
            // Mirror the CPython venv redirector only for this process. Python
            // still uses the existing environment for site-packages and helpers.
            Environment.SetEnvironmentVariable("__PYVENV_LAUNCHER__", interpreter);
            phase = "启动控制台";
            string[] args = { interpreter, "-I", "-B", "-X", "utf8", script };
            if (!probe && options.Length == 1)
            {
                Array.Resize(ref args, args.Length + 1);
                args[args.Length-1] = options[0];
            }
            return RunPython(args);
        }
        catch (Exception ex)
        {
            if (!probe)
                MessageBoxW(IntPtr.Zero, phase + "失败。请检查桌宠运行环境，或使用上一版入口。", "芙宁娜桌宠控制台", 0x10);
            return ex is FileNotFoundException ? 11 : 12;
        }
    }
}
