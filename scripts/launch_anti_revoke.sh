#!/bin/bash
set -euo pipefail

project_root=$(cd "$(dirname "$0")/.." && pwd)
test_app="$project_root/artifacts/WeChatAntiRevokeTest.app"
profile="$project_root/artifacts/deny-original-container.sb"
runtime="$test_app/Contents/Resources/libWeChatAntiRecallRuntime.dylib"
wechat_core="$test_app/Contents/Resources/wechat.dylib"

if [ ! -d "$test_app" ]; then
  echo "missing test app: $test_app" >&2
  exit 66
fi

bundle_id=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$test_app/Contents/Info.plist")
if [ "$bundle_id" != "com.tencent.xinWXTest" ]; then
  echo "unexpected test bundle identifier: $bundle_id" >&2
  exit 65
fi

if [ ! -f "$runtime" ]; then
  echo "missing anti-recall runtime: $runtime" >&2
  exit 66
fi
if ! /usr/bin/otool -L "$wechat_core" | grep -q '@loader_path/libWeChatAntiRecallRuntime.dylib'; then
  echo "wechat.dylib does not load the anti-recall runtime" >&2
  exit 65
fi
/usr/bin/codesign --verify --deep --strict "$test_app"

if [ ! -f "$profile" ]; then
  original_container=$(/usr/bin/python3 -c 'from pathlib import Path; print(Path.home() / "Library/Containers/com.tencent.xinWeChat")')
  "$project_root/bin/wechat-probe" sandbox-profile "$original_container" --output "$profile"
fi

if pgrep -f "^$test_app/Contents/MacOS/WeChat$" >/dev/null 2>&1; then
  echo "anti-recall test WeChat is already running"
  exit 0
fi

exec /usr/bin/sandbox-exec -f "$profile" "$test_app/Contents/MacOS/WeChat"
