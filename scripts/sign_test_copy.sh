#!/bin/bash
set -euo pipefail

if [ "$#" -ne 1 ]; then
  echo "usage: $0 TEST_APP" >&2
  exit 64
fi

test_app=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
case "$test_app" in
  /Applications/*)
    echo "refusing to sign an app under /Applications" >&2
    exit 77
    ;;
esac
if [ ! -f "$test_app.provenance.json" ]; then
  echo "missing provenance record: $test_app.provenance.json" >&2
  exit 66
fi

while IFS= read -r -d '' candidate; do
  case "$(/usr/bin/file -b "$candidate")" in
    *Mach-O*)
      if ! /usr/bin/codesign --force --sign - --timestamp=none "$candidate" >/dev/null 2>&1; then
        echo "failed to sign Mach-O: $candidate" >&2
        exit 1
      fi
      ;;
  esac
done < <(find "$test_app/Contents" -type f -print0)

while IFS= read -r -d '' nested; do
  if ! /usr/bin/codesign --force --sign - --timestamp=none "$nested" >/dev/null 2>&1; then
    echo "failed to sign nested bundle: $nested" >&2
    exit 1
  fi
done < <(
  find "$test_app/Contents" -depth -type d \
    \( -name '*.framework' -o -name '*.xpc' -o -name '*.appex' -o -name '*.app' \) \
    -print0
)

if ! /usr/bin/codesign --force --sign - --timestamp=none "$test_app" >/dev/null 2>&1; then
  echo "failed to sign test app: $test_app" >&2
  exit 1
fi
/usr/bin/codesign --verify --deep --strict --verbose=2 "$test_app"
