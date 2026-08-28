import plistlib
import tempfile
import unittest
from pathlib import Path

from wechat_probe.isolate import isolate_app, sandbox_profile


class IsolateAppTest(unittest.TestCase):
    def test_replaces_equal_length_identifier_in_plist_and_binary(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp) / "Test.app"
            contents = app / "Contents"
            resources = contents / "Resources"
            resources.mkdir(parents=True)
            with (contents / "Info.plist").open("wb") as handle:
                plistlib.dump(
                    {
                        "CFBundleIdentifier": "com.tencent.xinWeChat",
                        "CFBundleShortVersionString": "4.1.13",
                        "CFBundleVersion": "269579",
                    },
                    handle,
                )
            binary = resources / "fixture.bin"
            binary.write_bytes(b"prefix com.tencent.xinWeChat suffix")
            Path(str(app) + ".provenance.json").write_text("{}\n")

            result = isolate_app(app)

            self.assertEqual(result["old_id"], "com.tencent.xinWeChat")
            self.assertEqual(result["new_id"], "com.tencent.xinWXTest")
            self.assertEqual(result["replacement_count"], 2)
            self.assertNotIn(b"com.tencent.xinWeChat", binary.read_bytes())
            self.assertIn(b"com.tencent.xinWXTest", binary.read_bytes())
            with (contents / "Info.plist").open("rb") as handle:
                info = plistlib.load(handle)
            self.assertEqual(info["CFBundleIdentifier"], "com.tencent.xinWXTest")

    def test_refuses_applications_directory(self):
        with self.assertRaisesRegex(ValueError, "refusing /Applications"):
            isolate_app(Path("/Applications/WeChat.app"))

    def test_sandbox_profile_denies_original_container(self):
        original = Path("/Users/example/Library/Containers/com.tencent.xinWeChat")
        profile = sandbox_profile(original)
        self.assertIn("(allow default)", profile)
        self.assertIn("(deny file-read* file-write*", profile)
        self.assertIn(str(original), profile)
