#!/bin/bash
set -euo pipefail

if [ "$#" -ne 2 ]; then
  echo "usage: $0 SOURCE_APP DESTINATION_APP" >&2
  exit 64
fi

source_app=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
destination_app=$(cd "$(dirname "$2")" && pwd)/$(basename "$2")

if [ ! -d "$source_app/Contents" ]; then
  echo "source is not an app bundle: $source_app" >&2
  exit 66
fi
if [ "$source_app" = "/Applications/WeChat.app" ] && pgrep -x WeChat >/dev/null 2>&1; then
  echo "quit WeChat before copying" >&2
  exit 69
fi
if [ -e "$destination_app" ]; then
  echo "destination already exists: $destination_app" >&2
  exit 73
fi

main_before=$(shasum -a 256 "$source_app/Contents/MacOS/WeChat" | awk '{print $1}')
core_before=$(shasum -a 256 "$source_app/Contents/Resources/wechat.dylib" | awk '{print $1}')
/usr/bin/ditto "$source_app" "$destination_app"
main_after=$(shasum -a 256 "$source_app/Contents/MacOS/WeChat" | awk '{print $1}')
core_after=$(shasum -a 256 "$source_app/Contents/Resources/wechat.dylib" | awk '{print $1}')

if [ "$main_before" != "$main_after" ] || [ "$core_before" != "$core_after" ]; then
  echo "source changed during copy; stop" >&2
  exit 74
fi

/usr/bin/python3 - "$source_app" "$destination_app" "$main_before" "$core_before" <<'PY'
import json
import sys
from pathlib import Path

source, destination, main_hash, core_hash = sys.argv[1:]
record = {
    "source": source,
    "destination": destination,
    "source_sha256": {
        "Contents/MacOS/WeChat": main_hash,
        "Contents/Resources/wechat.dylib": core_hash,
    },
}
Path(destination + ".provenance.json").write_text(
    json.dumps(record, indent=2) + "\n", encoding="utf-8"
)
PY
