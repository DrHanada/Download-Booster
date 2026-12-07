#!/usr/bin/env python3
"""Compatibility entry point; use install_windows.bat for Windows setup."""
import os
import subprocess
import sys
from pathlib import Path

if os.name != "nt":
    raise SystemExit("This installer is for Windows only.")

installer = Path(__file__).resolve().with_name("install_windows.ps1")
result = subprocess.run([
    "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
    "-File", str(installer),
])
raise SystemExit(result.returncode)
