import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from scripts.release import verify


class ArchiveValidation(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="missingpiece-release-", dir=Path(__file__).parent)
        self.addCleanup(self.temp.cleanup)
        self.archive = Path(self.temp.name) / "test.zip"

    def make(self, entries):
        with zipfile.ZipFile(self.archive, "w") as z:
            for name, value in entries.items():
                z.writestr(name, value)

    def test_rejects_path_traversal(self):
        self.make({"../outside.txt": "bad"})
        with self.assertRaisesRegex(ValueError, "Unsafe ZIP path"):
            verify(self.archive)
        self.assertFalse((self.archive.parent.parent / "outside.txt").exists())

    def test_rejects_inventory_mismatch(self):
        manifest = dict(version="0.1.0", files={"missing.txt": "hash"})
        self.make({"MissingPiece-0.1.0/release-manifest.json": json.dumps(manifest)})
        with self.assertRaisesRegex(ValueError, "Inventory mismatch"):
            verify(self.archive)

    def test_rejects_corrupt_file(self):
        manifest = dict(version="0.1.0", files={"README.md": hashlib.sha256(b"expected").hexdigest()})
        self.make({"MissingPiece-0.1.0/release-manifest.json": json.dumps(manifest), "MissingPiece-0.1.0/README.md": "changed"})
        with self.assertRaisesRegex(ValueError, "Hash mismatch"):
            verify(self.archive)

    def test_rejects_missing_runtime_files(self):
        self.make({"MissingPiece-0.1.0/release-manifest.json": json.dumps(dict(version="0.1.0", files={}))})
        with self.assertRaisesRegex(ValueError, "Required package files missing"):
            verify(self.archive)
