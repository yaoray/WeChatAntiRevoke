#!/bin/bash
set -euo pipefail

test -x scripts/sign_test_copy.sh
if scripts/sign_test_copy.sh /Applications/WeChat.app; then
  echo "script must refuse the original app" >&2
  exit 1
fi
