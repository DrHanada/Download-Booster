$ErrorActionPreference = 'Stop'

$hostDirectory = Split-Path -Parent $MyInvocation.MyCommand.Path
$pythonScript = Join-Path $hostDirectory 'download_booster.py'
$launcherPath = Join-Path $hostDirectory 'download_booster_host.exe'
$manifestName = 'download_booster'
$extensionId = 'download-booster@local'

$pythonCommand = Get-Command python.exe -ErrorAction SilentlyContinue
if (-not $pythonCommand) {
  Write-Error 'Python 3 was not found on PATH. Install Python 3, ensure python.exe is on PATH, then run this installer again.'
  exit 1
}
$pythonPath = (Resolve-Path $pythonCommand.Source).Path
if (-not (Test-Path -LiteralPath $pythonScript -PathType Leaf)) {
  Write-Error "Native host script not found: $pythonScript"
  exit 1
}

function ConvertTo-CSharpLiteral([string]$value) {
  return '"' + $value.Replace('\', '\\').Replace('"', '\"') + '"'
}

$logPath = Join-Path $env:LOCALAPPDATA 'Download-Booster\logs\launcher.log'
$source = @'
using System;
using System.Diagnostics;
using System.IO;
using System.Threading.Tasks;

public static class DownloadBoosterHost
{
    private const string PythonPath = __PYTHON_PATH__;
    private const string ScriptPath = __SCRIPT_PATH__;
    private const string LogPath = __LOG_PATH__;

    private static void Log(string text)
    {
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(LogPath));
            File.AppendAllText(LogPath, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss.fff") + " " + text + Environment.NewLine);
        }
        catch { }
    }

    private static string QuoteArgument(string value)
    {
        return "\"" + value.Replace("\"", "\\\"") + "\"";
    }

    public static int Main()
    {
        Log("Launcher started; starting Python host.");
        var start = new ProcessStartInfo();
        start.FileName = PythonPath;
        start.Arguments = QuoteArgument(ScriptPath);
        start.UseShellExecute = false;
        start.CreateNoWindow = true;
        start.RedirectStandardInput = true;
        start.RedirectStandardOutput = true;
        start.RedirectStandardError = true;
        using (var process = new Process())
        {
            process.StartInfo = start;
            try
            {
                if (!process.Start()) { Log("Python process did not start."); return 1; }
                Log("Python process started; pid=" + process.Id);
                Task input = Task.Run(() => {
                    byte[] buffer = new byte[4096];
                    try
                    {
                        Stream source = Console.OpenStandardInput();
                        while (true)
                        {
                            int count = source.Read(buffer, 0, buffer.Length);
                            if (count == 0) break;
                            process.StandardInput.BaseStream.Write(buffer, 0, count);
                            process.StandardInput.BaseStream.Flush();
                            Log("Forwarded " + count + " request bytes to Python.");
                        }
                    }
                    catch (Exception ex) { Log("Input relay error: " + ex); }
                    finally { try { process.StandardInput.Close(); } catch { } }
                });
                Task output = Task.Run(() => {
                    byte[] buffer = new byte[4096];
                    try
                    {
                        Stream source = process.StandardOutput.BaseStream;
                        Stream destination = Console.OpenStandardOutput();
                        while (true)
                        {
                            int count = source.Read(buffer, 0, buffer.Length);
                            if (count == 0) break;
                            destination.Write(buffer, 0, count);
                            destination.Flush();
                            Log("Forwarded " + count + " response bytes to Firefox.");
                        }
                    }
                    catch (Exception ex) { Log("Output relay error: " + ex); }
                });
                Task errors = Task.Run(() => {
                    try
                    {
                        string line;
                        while ((line = process.StandardError.ReadLine()) != null) Log("Python stderr: " + line);
                    }
                    catch (Exception ex) { Log("Stderr relay error: " + ex); }
                });
                process.WaitForExit();
                Task.WaitAll(input, output, errors);
                Log("Python host exited with code " + process.ExitCode + ".");
                return process.ExitCode;
            }
            catch (Exception ex)
            {
                Log("Launcher failure: " + ex);
                return 1;
            }
        }
    }
}
'@
$source = $source.Replace('__PYTHON_PATH__', (ConvertTo-CSharpLiteral $pythonPath))
$source = $source.Replace('__SCRIPT_PATH__', (ConvertTo-CSharpLiteral $pythonScript))
$source = $source.Replace('__LOG_PATH__', (ConvertTo-CSharpLiteral $logPath))

try {
  Add-Type -TypeDefinition $source -OutputAssembly $launcherPath -OutputType ConsoleApplication -ErrorAction Stop
} catch {
  Write-Error "Could not build the Native Messaging launcher: $($_.Exception.Message)"
  Write-Error 'Run this installer from Windows PowerShell 5.1.'
  exit 1
}

$manifestDirectory = Join-Path $env:LOCALAPPDATA 'Mozilla\NativeMessagingHosts'
New-Item -ItemType Directory -Force -Path $manifestDirectory | Out-Null
$manifestPath = Join-Path $manifestDirectory "$manifestName.json"
$manifest = [ordered]@{
  name = $manifestName
  description = 'Download Booster Native Messaging Host'
  path = $launcherPath
  type = 'stdio'
  allowed_extensions = @($extensionId)
}
$json = $manifest | ConvertTo-Json -Depth 4
[System.IO.File]::WriteAllText($manifestPath, $json + "`n", (New-Object System.Text.UTF8Encoding($false)))

$registryPath = "Software\Mozilla\NativeMessagingHosts\$manifestName"
$views = @([Microsoft.Win32.RegistryView]::Default)
if ([Environment]::Is64BitOperatingSystem) {
  $views = @([Microsoft.Win32.RegistryView]::Registry32, [Microsoft.Win32.RegistryView]::Registry64)
}
foreach ($view in $views) {
  $baseKey = [Microsoft.Win32.RegistryKey]::OpenBaseKey([Microsoft.Win32.RegistryHive]::CurrentUser, $view)
  try {
    $key = $baseKey.CreateSubKey($registryPath)
    try { $key.SetValue('', $manifestPath, [Microsoft.Win32.RegistryValueKind]::String) }
    finally { $key.Dispose() }
  } finally { $baseKey.Dispose() }
}
Write-Host 'Download Booster Native Messaging host installed.'
Write-Host "Manifest: $manifestPath"
Write-Host "Launcher: $launcherPath"
Write-Host "Python:   $pythonPath"
Write-Host "Launcher diagnostics: $logPath"
Write-Host 'Fully quit and restart Firefox before testing.'
