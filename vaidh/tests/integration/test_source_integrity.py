import hashlib
import json
import unittest
from pathlib import Path


class SourceIntegrityTests(unittest.TestCase):
    def test_pack_manifest_hashes_remain_unchanged(self):
        pack = Path(__file__).resolve().parents[3] / "student_pack" / "Applied_AI_Student_Pack"
        manifest_path = pack / "file_manifest.json"
        if not manifest_path.is_file():
            self.skipTest("Supplied source pack is not present in this workspace.")
        entries = json.loads(manifest_path.read_text(encoding="utf-8"))["files"]
        for entry in entries:
            source = pack / entry["path"]
            self.assertTrue(source.is_file(), entry["path"])
            self.assertEqual(source.stat().st_size, entry["bytes"], entry["path"])
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), entry["sha256"], entry["path"])


if __name__ == "__main__":
    unittest.main()
