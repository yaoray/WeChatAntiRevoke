#!/bin/bash
set -euo pipefail

project_root=$(cd "$(dirname "$0")/.." && pwd)
test_app="$project_root/artifacts/WeChatAntiRevokeTest.app"

pkill -TERM -f "^$test_app/" 2>/dev/null || true
echo "anti-recall test WeChat stopped"
