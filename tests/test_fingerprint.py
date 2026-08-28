import hashlib
import plistlib
import tempfile
import unittest
from pathlib import Path

from wechat_probe.fingerprint import fingerprint_app


class FingerprintTest(unittest.TestCase):
    def test_records_version_build_and_binary_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp) / "WeChat.app"
            (app / "Contents/MacOS").mkdir(parents=True)
            (app / "Contents/Resources").mkdir(parents=True)
            plist = {
                "CFBundleIdentifier": "com.tencent.xinWeChat",
                "CFBundleShortVersionString": "4.1.13",
                "CFBundleVersion": "269579",
            }
            with (app / "Contents/Info.plist").open("wb") as fh:
                plistlib.dump(plist, fh)
            (app / "Contents/MacOS/WeChat").write_bytes(b"stub")
            (app / "Contents/Resources/wechat.dylib").write_bytes(b"core")

            result = fingerprint_app(app, include_codesign=False)

            self.assertEqual(result["bundle_id"], "com.tencent.xinWeChat")
            self.assertEqual(result["version"], "4.1.13")
            self.assertEqual(result["build"], "269579")
            self.assertEqual(
                result["sha256"]["Contents/Resources/wechat.dylib"],
                hashlib.sha256(b"core").hexdigest(),
            )
