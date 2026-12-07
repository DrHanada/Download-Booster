#!/usr/bin/env python3
"""Register the Download Booster native host for Firefox on Windows."""
import json
import os
import sys
from pathlib import Path
import winreg

HOST_NAME = "download_booster"
EXTENSION_ID = "download-booster@local"
REGISTRY_KEY = rf"Software\Mozilla\NativeMessagingHosts\{HOST_NAME}"


def main():
    if os.name != "nt":
        raise SystemExit("This installer is for Windows only.")

    script = Path(__file__).resolve().with_name("download_booster.py")
    python = Path(sys.executable).resolve()
    if not script.is_file():
        raise SystemExit(f"Native host script not found: {script}")
    if not python.is_file():
        raise SystemExit(f"Python executable not found: {python}")

    manifest_dir = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Mozilla" / "NativeMessagingHosts"
    manifest_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = manifest_dir / f"{HOST_NAME}.json"
    manifest = {
        "name": HOST_NAME,
        "description": "Download Booster Native Messaging Host",
        "path": str(python),
        "args": [str(script)],
        "type": "stdio",
        "allowed_extensions": [EXTENSION_ID],
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    # Firefox on Windows discovers native hosts through this per-user registry key.
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, REGISTRY_KEY, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, str(manifest_path))

    print("Download Booster native host registered for the current Windows user.")
    print(f"Manifest: {manifest_path}")
    print(f"Python:   {python}")
    print(f"Script:   {script}")
    print("Fully quit and restart Firefox before testing.")


if __name__ == "__main__":
    main()
