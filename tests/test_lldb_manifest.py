import json
import tempfile
import unittest
from pathlib import Path

from wechat_probe.macho import load_candidate_manifest


class LldbManifestTest(unittest.TestCase):
    def test_rejects_manifest_without_revoke_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "candidates.json"
            path.write_text(json.dumps({"matches": []}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "no revoke candidates"):
                load_candidate_manifest(path)
