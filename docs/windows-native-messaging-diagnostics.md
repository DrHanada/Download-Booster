# Windows Native Messaging diagnostics

When the popup reports that the native host did not respond, collect both files:

- `%LOCALAPPDATA%\Download-Booster\logs\launcher.log` — whether the Windows launcher forwarded the request and host response bytes.
- `%LOCALAPPDATA%\Download-Booster\logs\native-host.log` — whether Python received and processed the request, plus any network or filesystem exception.

The host sends a `ready` handshake as soon as its protocol process starts. A `ready` entry with no subsequent request entry points to the Windows stdio relay; a received request followed by an exception points to the URL/network or save path. Re-run `native-host\install_windows.bat` after updating, then fully quit and restart Firefox.

The extension release version remains 0.2.0 as requested.
