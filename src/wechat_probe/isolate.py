from __future__ import annotations

import json
import plistlib
from pathlib import Path


OLD_ID = "com.tencent.xinWeChat"
NEW_ID = "com.tencent.xinWXTest"
EXPECTED_VERSION = "4.1.13"
EXPECTED_BUILD = "269579"


def _regular_files(root: Path):
    for path in root.rglob("*"):
        if path.is_symlink():
            continue
        if path.is_file():
            yield path


def isolate_app(app: Path) -> dict:
    app = app.resolve()
    if app == Path("/Applications") or Path("/Applications") in app.parents:
        raise ValueError("refusing /Applications target")
    provenance = Path(str(app) + ".provenance.json")
    if not provenance.is_file():
        raise ValueError(f"missing provenance record: {provenance}")
    info_path = app / "Contents/Info.plist"
    if not info_path.is_file():
        raise ValueError(f"not an app bundle: {app}")
    with info_path.open("rb") as handle:
        info = plistlib.load(handle)
    if info.get("CFBundleShortVersionString") != EXPECTED_VERSION:
        raise ValueError("unexpected WeChat version")
    if info.get("CFBundleVersion") != EXPECTED_BUILD:
        raise ValueError("unexpected WeChat build")

    old = OLD_ID.encode("utf-8")
    new = NEW_ID.encode("utf-8")
    if len(old) != len(new):
        raise RuntimeError("isolation identifiers must have equal byte length")

    changed_files = []
    replacement_count = 0
    for path in _regular_files(app / "Contents"):
        data = path.read_bytes()
        count = data.count(old)
        if not count:
            continue
        path.write_bytes(data.replace(old, new))
        changed_files.append(str(path.relative_to(app)))
        replacement_count += count
    if replacement_count == 0:
        raise ValueError("old identifier was not found")

    residual = []
    for path in _regular_files(app / "Contents"):
        if old in path.read_bytes():
            residual.append(str(path.relative_to(app)))
    if residual:
        raise RuntimeError(f"old identifier remains in: {residual}")

    result = {
        "app": str(app),
        "old_id": OLD_ID,
        "new_id": NEW_ID,
        "replacement_count": replacement_count,
        "changed_files": changed_files,
    }
    Path(str(app) + ".isolation.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return result


def sandbox_profile(original_container: Path) -> str:
    escaped = str(original_container.resolve()).replace("\\", "\\\\").replace(
        '"', '\\"'
    )
    return (
        "(version 1)\n"
        "(allow default)\n"
        f'(deny file-read* file-write* (subpath "{escaped}"))\n'
    )
