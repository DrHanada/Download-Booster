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

# Firefox launches a native host executable directly; a Python script plus an
# undocumented manifest "args" field is not a portable native host. Build a
# small managed executable that relays the browser's stdio to Python.
$source = @'
using System;
using System.Diagnostics;
using System.IO;
using System.Threading.Tasks;

public static class DownloadBoosterHost
{
    private const string PythonPath = __PYTHON_PATH__;
    private const string ScriptPath = __SCRIPT_PATH__;

    private static string QuoteArgument(string value)
    {
        return "\"" + value.Replace("\"", "\\\"") + "\"";
    }

    public static int Main()
    {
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
            if (!process.Start()) return 1;

            Task input = Task.Run(() => {
                try { Console.OpenStandardInput().CopyTo(process.StandardInput.BaseStream); }
                finally { process.StandardInput.Close(); }
            });
            Task output = process.StandardOutput.BaseStream.CopyToAsync(Console.OpenStandardOutput());
            Task errors = process.StandardError.BaseStream.CopyToAsync(Stream.Null);

            process.WaitForExit();
            Task.WaitAll(input, output, errors);
            return process.ExitCode;
        }
    }
}
'@
$source = $source.Replace('__PYTHON_PATH__', (ConvertTo-CSharpLiteral $pythonPath))
$source = $source.Replace('__SCRIPT_PATH__', (ConvertTo-CSharpLiteral $pythonScript))

try {
  Add-Type -TypeDefinition $source -OutputAssembly $launcherPath -OutputType ConsoleApplication -ErrorAction Stop
} catch {
  Write-Error "Could not build the Native Messaging launcher: $($_.Exception.Message)"
  Write-Error 'The installer uses the .NET compiler included with Windows PowerShell. Run it from Windows PowerShell 5.1.'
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
Write-Host 'Registry: registered for 32-bit and 64-bit Firefox (current user).'
Write-Host 'Fully quit and restart Firefox before testing.'
