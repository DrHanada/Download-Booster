#!/usr/bin/env python3
"""Register the Download Booster native host for common Linux Firefox installs."""
import json
import os
import shutil
import stat
import sys
from pathlib import Path

HOST_NAME = "download_booster"
EXTENSION_ID = "download-booster@local"


def manifest_directories(home: Path):
    """Return user-level manifest directories used by Firefox distributions."""
    candidates = [
        home / ".mozilla" / "native-messaging-hosts",
        home / "snap" / "firefox" / "common" / ".mozilla" / "native-messaging-hosts",
        home / ".var" / "app" / "org.mozilla.firefox" / ".mozilla" / "native-messaging-hosts",
    ]

    # Respect XDG_CONFIG_HOME for distributions/configurations that place
    # Mozilla configuration outside the default ~/.mozilla directory.
    xdg_config = os.environ.get("XDG_CONFIG_HOME")
    if xdg_config:
        candidates.append(Path(xdg_config) / "mozilla" / "native-messaging-hosts")

    # Install into known locations, plus any Firefox Snap common data directory
    # already present (including non-standard Snap instance names).
    snap_root = home / "snap"
    if snap_root.is_dir():
        for snap_dir in snap_root.iterdir():
            candidates.append(snap_dir / "common" / ".mozilla" / "native-messaging-hosts")

    # Deduplicate while preserving order.
    result = []
    seen = set()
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

    # Native messaging launches the host executable directly, so the script
    # must have its executable bit set. Its shebang selects Python 3.
    host_script.chmod(host_script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    python = shutil.which("python3")
    if not python:
        raise SystemExit("python3 was not found. Install Python 3 and rerun this installer.")

    home = Path.home()
    manifest = {
        "name": HOST_NAME,
        "description": "Download Booster Native Messaging Host",
        "path": str(host_script),
        "type": "stdio",
        "allowed_extensions": [EXTENSION_ID],
    }

    installed = []
    failures = []
    for directory in manifest_directories(home):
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
    print(f"Host executable: {host_script}")
    print(f"Python 3: {python}")
    print("Restart Firefox completely, then retry. If Firefox is a Snap/Flatpak, check that its matching manifest path above exists.")
    if failures:
        print("\nSome optional locations could not be installed:")
        for failure in failures:
            print(f"  {failure}")


if __name__ == "__main__":
    main()
