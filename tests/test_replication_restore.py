"""Complete source membership, mixed import and corruption controls for the 033 extraction."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from tools import replication_restore as restore


class ExtractionTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name).resolve()
        self.tree = self.root/".work/restore-033"
        self.source = self.root/"versions/033/source.zip"
        self.source.parent.mkdir(parents=True)
        self.files = {"run.py": b"pass\n", "web/replication/page.html": "原件".encode("utf8")}
        self.document = {"version": "033",
                         "sources": {k: sha256(v).hexdigest() for k, v in self.files.items()}}
        for name, data in self.files.items():
            path = self.tree/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        self.bundle(self.files)

    def bundle(self, files):
        with ZipFile(self.source, "w") as archive:
            for name, raw in files.items():
                archive.writestr(name, raw)
        self.document["sha256"] = restore.digest(self.source)

    def scan(self, guard=lambda: None):
        return restore.scan(self.root, self.tree, self.document, guard)

    def test_exact_members_without_earlier_imports(self):
        self.assertEqual(self.scan(), len(self.files))
        with self.assertRaisesRegex(ValueError, "mixed code roots"):
            restore.imported(self.tree)

    def test_no_unknown_or_missing_files(self):
        extra = self.tree/"ancillary.py"
        extra.write_bytes(b"pass")
        with self.assertRaisesRegex(ValueError, "extra"):
            self.scan()
        extra.unlink()
        (self.tree/"run.py").unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            self.scan()

    def test_same_length_corruption_in_either_copy(self):
        path = self.tree/"run.py"
        path.write_bytes(b"xxxx\n")
        with self.assertRaisesRegex(ValueError, "changed archive member"):
            self.scan()
        path.write_bytes(self.files["run.py"])
        self.bundle(dict(self.files, **{"run.py": b"xxxx\n"}))
        with self.assertRaisesRegex(ValueError, "changed archive member"):
            self.scan()

    def test_archive_hash_and_member_list_checked_separately(self):
        self.bundle(dict(self.files, **{"unknown": b""}))
        with self.assertRaisesRegex(ValueError, "list"):
            self.scan()
        self.document["sha256"] = "0"*64
        with self.assertRaisesRegex(ValueError, "archive digest"):
            self.scan()

    def test_stop_signal_checked_before_loading(self):
        def stop():
            raise InterruptedError("stop")
        with self.assertRaises(InterruptedError):
            self.scan(stop)
