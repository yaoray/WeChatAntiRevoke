#!/bin/bash
set -euo pipefail

upstream_url='https://github.com/fzlzjerry/wechat-antirecall.git'
upstream_commit='c663f6f5c402ac92c0f24baaff95c59022a21669'
expected_version='4.1.13'
expected_build='269579'
test_bundle_id='com.tencent.xinWXTest'

project_root=$(cd "$(dirname "$0")/.." && pwd)
source_app='/Applications/WeChat.app'
phrase='对方撤回了一条消息（已拦截）'
check_only=false

usage() {
  echo "usage: $0 [--app /Applications/WeChat.app] [--phrase TEXT] [--check]"
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --app)
      source_app=${2:?missing value for --app}
      shift 2
      ;;
    --phrase)
      phrase=${2:?missing value for --phrase}
      shift 2
      ;;
    --check)
      check_only=true
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "unknown argument: $1" >&2
      usage >&2
      exit 64
      ;;
  esac
done

require_command() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "missing required command: $1" >&2
    exit 69
  fi
}

for command_name in git swift clang codesign python3; do
  require_command "$command_name"
done

if [ "$(uname -m)" != 'arm64' ]; then
  echo 'only Apple Silicon arm64 is supported' >&2
  exit 69
fi
if [ ! -d "$source_app/Contents" ]; then
  echo "WeChat app not found: $source_app" >&2
  exit 66
fi

version=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' "$source_app/Contents/Info.plist")
build=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleVersion' "$source_app/Contents/Info.plist")
if [ "$version" != "$expected_version" ] || [ "$build" != "$expected_build" ]; then
  echo "unsupported WeChat: version=$version build=$build" >&2
  echo "required: version=$expected_version build=$expected_build" >&2
  exit 65
fi

echo "environment ok: WeChat $version ($build), $(uname -m)"
if $check_only; then
  exit 0
fi

if pgrep -f "^$source_app/Contents/MacOS/WeChat$" >/dev/null 2>&1; then
  echo 'quit the official WeChat before setup' >&2
  exit 69
fi

artifacts_dir="$project_root/artifacts"
test_app="$artifacts_dir/WeChatAntiRevokeTest.app"
upstream_dir="$project_root/work/wechat-antirecall"
module_cache="$project_root/work/swift-module-cache"

mkdir -p "$artifacts_dir" "$project_root/work" "$module_cache"
if [ -e "$test_app" ]; then
  echo "test app already exists: $test_app" >&2
  echo 'move it aside before running setup again' >&2
  exit 73
fi

if [ ! -d "$upstream_dir/.git" ]; then
  git clone --depth=1 "$upstream_url" "$upstream_dir"
fi

current_commit=$(git -C "$upstream_dir" rev-parse HEAD)
if [ "$current_commit" != "$upstream_commit" ]; then
  if ! git -C "$upstream_dir" diff --quiet || ! git -C "$upstream_dir" diff --cached --quiet; then
    echo "upstream worktree is dirty: $upstream_dir" >&2
    exit 65
  fi
  git -C "$upstream_dir" fetch --depth=1 origin "$upstream_commit"
  git -C "$upstream_dir" checkout --detach "$upstream_commit"
fi

echo 'building pinned upstream runtime...'
(
  cd "$upstream_dir"
  SWIFTPM_MODULECACHE_OVERRIDE="$module_cache" \
    CLANG_MODULE_CACHE_PATH="$module_cache" \
    swift build -c release --product wechat-antirecall
  SWIFTPM_MODULECACHE_OVERRIDE="$module_cache" \
    CLANG_MODULE_CACHE_PATH="$module_cache" \
    swift build -c release --product WeChatAntiRecallRuntime
)

"$project_root/scripts/make_test_copy.sh" "$source_app" "$test_app"

upstream_cli="$upstream_dir/.build/release/wechat-antirecall"
upstream_runtime="$upstream_dir/.build/release/libWeChatAntiRecallRuntime.dylib"
"$upstream_cli" install \
  --runtime-tip \
  --skip-resign \
  --app "$test_app" \
  --config "$upstream_dir/patches.json" \
  --runtime-dylib "$upstream_runtime"

"$project_root/bin/wechat-probe" isolate "$test_app" \
  --output "$artifacts_dir/isolation-result.json"
"$project_root/scripts/sign_test_copy.sh" "$test_app"

original_container=$(/usr/bin/python3 -c 'from pathlib import Path; print(Path.home() / "Library/Containers/com.tencent.xinWeChat")')
"$project_root/bin/wechat-probe" sandbox-profile "$original_container" \
  --output "$artifacts_dir/deny-original-container.sb"

/usr/bin/defaults write "$test_bundle_id" WeChatAntiRecall_RevokeTipPhrase -string "$phrase"
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister \
  -f "$test_app"

/usr/bin/codesign --verify --deep --strict --verbose=2 "$test_app"
if ! /usr/bin/otool -L "$test_app/Contents/Resources/wechat.dylib" \
  | grep -q '@loader_path/libWeChatAntiRecallRuntime.dylib'; then
  echo 'runtime load command verification failed' >&2
  exit 65
fi

echo ''
echo 'setup complete'
echo "test app: $test_app"
echo "bundle id: $test_bundle_id"
echo "tip phrase: $phrase"
echo 'launch with: ./scripts/launch_anti_revoke.sh'
