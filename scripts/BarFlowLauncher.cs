using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("BarFlow")]
[assembly: AssemblyProduct("BarFlow")]
[assembly: AssemblyDescription("Inicializador do BarFlow")]

internal static class BarFlowLauncher
{
    [STAThread]
    private static int Main()
    {
        string folder = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(folder, ".venv", "Scripts", "pythonw.exe");
        if (!File.Exists(python))
            return ShowError("Extraia o pacote completo e execute Instalar.bat antes de abrir o BarFlow.");

        try
        {
            var options = new ProcessStartInfo
            {
                FileName = python,
                Arguments = "-m scripts.desktop open",
                WorkingDirectory = folder,
                UseShellExecute = false,
                CreateNoWindow = true
            };
            using (Process launcher = Process.Start(options))
            {
                launcher.WaitForExit();
                return launcher.ExitCode;
            }
        }
        catch (Win32Exception error)
        {
            return ShowError("Falha ao abrir o BarFlow. " + error.Message);
        }
    }

    private static int ShowError(string message)
    {
        MessageBox.Show(message, "BarFlow", MessageBoxButtons.OK, MessageBoxIcon.Error);
        return 1;
    }
}
