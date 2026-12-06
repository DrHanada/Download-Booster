@echo off
setlocal
set "MANIFEST=%LOCALAPPDATA%\Mozilla\NativeMessagingHosts\download_booster.json"
if not exist "%LOCALAPPDATA%\Mozilla\NativeMessagingHosts" mkdir "%LOCALAPPDATA%\Mozilla\NativeMessagingHosts"
copy /Y "%~dp0download_booster.json" "%MANIFEST%" >nul
python --version >nul 2>&1 || (echo Python not found. Install Python and try again.& exit /b 1)
echo Installed manifest: %MANIFEST%
