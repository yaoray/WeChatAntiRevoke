#!/bin/bash
set -euo pipefail

fixture_root=$(mktemp -d)
trap 'rm -rf "$fixture_root"' EXIT
test_app="$fixture_root/Test Copy.app"
child_app="$test_app/Contents/PlugIns/Child Extension.appex"
mkdir -p "$test_app/Contents/MacOS" "$child_app/Contents/MacOS"
/usr/bin/clang tests/fixtures/app_main.c -o "$test_app/Contents/MacOS/TestCopy"
/usr/bin/clang tests/fixtures/app_main.c -o "$child_app/Contents/MacOS/ChildExtension"
mkdir -p "$test_app/Contents/Frameworks"
/usr/bin/clang -dynamiclib tests/fixtures/app_main.c \
  -o "$test_app/Contents/Frameworks/libfixture.dylib"
chmod 0644 "$test_app/Contents/Frameworks/libfixture.dylib"
/usr/bin/python3 - "$test_app" "$child_app" <<'PY'
import plistlib
import sys
from pathlib import Path

for path, executable, identifier, package_type in (
    (Path(sys.argv[1]), "TestCopy", "test.copy", "APPL"),
    (Path(sys.argv[2]), "ChildExtension", "test.copy.child", "XPC!"),
):
    with (path / "Contents/Info.plist").open("wb") as handle:
        plistlib.dump(
            {
                "CFBundleExecutable": executable,
                "CFBundleIdentifier": identifier,
                "CFBundlePackageType": package_type,
            },
            handle,
        )
PY
printf '{}\n' > "$test_app.provenance.json"

scripts/sign_test_copy.sh "$test_app"
/usr/bin/codesign --verify --deep --strict --verbose=2 "$test_app"
