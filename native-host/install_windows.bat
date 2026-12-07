@echo off
setlocal

REM Prefer the Python launcher; fall back to python on PATH.
py -3 "%~dp0install_windows.py"
if not errorlevel 1 exit /b 0

python "%~dp0install_windows.py"
if not errorlevel 1 exit /b 0

echo ERROR: Python 3 was not found or the native host installation failed.
echo Install Python 3, then run this installer again.
exit /b 1
