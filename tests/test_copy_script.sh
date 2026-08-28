#!/bin/bash
set -euo pipefail

fixture_root=$(mktemp -d)
trap 'rm -rf "$fixture_root"' EXIT
source_app="$fixture_root/Source.app"
copy_app="$fixture_root/Copy.app"
mkdir -p "$source_app/Contents/MacOS" "$source_app/Contents/Resources"
printf 'source-main' > "$source_app/Contents/MacOS/WeChat"
printf 'source-core' > "$source_app/Contents/Resources/wechat.dylib"
before=$(shasum -a 256 "$source_app/Contents/MacOS/WeChat" | awk '{print $1}')

scripts/make_test_copy.sh "$source_app" "$copy_app"

after=$(shasum -a 256 "$source_app/Contents/MacOS/WeChat" | awk '{print $1}')
test "$before" = "$after"
test -f "$copy_app/Contents/MacOS/WeChat"
test -f "$copy_app.provenance.json"
