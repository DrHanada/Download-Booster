#!/usr/bin/env python3
import os
import json
import sys

manifest = {
    "name": "download_booster",
    "description": "Download Booster Native Messaging Host",
    "path": os.path.abspath(os.path.join(os.path.dirname(__file__), "download_booster.py")),
    "type": "stdio",
    "allowed_extensions": ["download-booster@local"]
}

base = os.path.expanduser("~/.mozilla/native-messaging-hosts")
os.makedirs(base, exist_ok=True)
path = os.path.join(base, "download_booster.json")
with open(path, "w", encoding="utf-8") as output:
    json.dump(manifest, output, ensure_ascii=False, indent=2)
print(path)
