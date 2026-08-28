from __future__ import annotations

import hashlib
import plistlib
import subprocess
from pathlib import Path


TRACKED_BINARIES = (
    "Contents/MacOS/WeChat",
    "Contents/Resources/wechat.dylib",
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _codesign(app: Path) -> str:
    completed = subprocess.run(
        ["/usr/bin/codesign", "-dv", "--verbose=4", str(app)],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    return completed.stdout


def fingerprint_app(app: Path, include_codesign: bool = True) -> dict:
    app = app.resolve()
    info_path = app / "Contents/Info.plist"
    if not info_path.is_file():
        raise ValueError(f"not an app bundle: {app}")
    with info_path.open("rb") as fh:
        info = plistlib.load(fh)
    hashes = {}
    for relative in TRACKED_BINARIES:
        binary = app / relative
        if not binary.is_file():
            raise ValueError(f"missing tracked binary: {relative}")
        hashes[relative] = _sha256(binary)
    result = {
        "app": str(app),
        "bundle_id": info.get("CFBundleIdentifier"),
        "version": info.get("CFBundleShortVersionString"),
        "build": info.get("CFBundleVersion"),
        "sha256": hashes,
    }
    if include_codesign:
        result["codesign"] = _codesign(app)
    return result
