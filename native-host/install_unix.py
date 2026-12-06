#!/usr/bin/env python3
"""Install the Download Booster native host for Firefox on Linux/macOS."""
import json
import os
import shlex
import shutil
import stat
import sys
from pathlib import Path

HOST_NAME = "download_booster"
EXTENSION_ID = "download-booster@local"


def manifest_directories(home: Path):
    candidates = [
        home / ".mozilla" / "native-messaging-hosts",
        home / "snap" / "firefox" / "common" / ".mozilla" / "native-messaging-hosts",
        home / ".var" / "app" / "org.mozilla.firefox" / ".mozilla" / "native-messaging-hosts",
    ]
    xdg_config = os.environ.get("XDG_CONFIG_HOME")
    if xdg_config:
        candidates.append(Path(xdg_config) / "mozilla" / "native-messaging-hosts")

    snap_root = home / "snap"
    if snap_root.is_dir():
        for snap_dir in snap_root.iterdir():
            candidates.append(snap_dir / "common" / ".mozilla" / "native-messaging-hosts")

    result, seen = [], set()
    for path in candidates:
        normalized = path.resolve(strict=False)
        if normalized not in seen:
            seen.add(normalized)
            result.append(normalized)
    return result


def main():
    host_script = Path(__file__).resolve().with_name("download_booster.py")
    if not host_script.is_file():
        raise SystemExit(f"Native host script not found: {host_script}")

    # Use the exact interpreter that ran this installer. Native hosts are
    # launched with a restricted environment, where /usr/bin/env may not find
    # the same Python executable that an interactive shell finds.
    python = Path(sys.executable).resolve()
    if not python.is_file():
        raise SystemExit(f"Python executable not found: {python}")

    launcher = host_script.with_name("download_booster_host")
    launcher.write_text(
        "#!/bin/sh\n"
        f"exec {shlex.quote(str(python))} {shlex.quote(str(host_script)}\n",
        encoding="utf-8",
    )
    launcher.chmod(launcher.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    host_script.chmod(host_script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    manifest = {
        "name": HOST_NAME,
        "description": "Download Booster Native Messaging Host",
        "path": str(launcher),
        "type": "stdio",
        "allowed_extensions": [EXTENSION_ID],
    }

    installed, failures = [], []
    for directory in manifest_directories(Path.home()):
        try:
            directory.mkdir(parents=True, exist_ok=True)
            manifest_path = directory / f"{HOST_NAME}.json"
            manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            installed.append(manifest_path)
        except OSError as error:
            failures.append(f"{directory}: {error}")

    if not installed:
        raise SystemExit("Could not install a Native Messaging manifest.\n" + "\n".join(failures))

    print("Download Booster native host installed:")
    for path in installed:
        print(f"  {path}")
    print(f"Launcher: {launcher}")
    print(f"Python:   {python}")
    print("Fully quit and restart Firefox before testing.")
    if failures:
        print("Some optional locations could not be installed:")
        for failure in failures:
            print(f"  {failure}")


if __name__ == "__main__":
    main()
