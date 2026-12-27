"""Small synthetic extraction. No changes to a real archive."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from tools.orders_restore import ROOT,verify_tree


class RestoreCheck(unittest.TestCase):
    def setUp(self):
        path = ROOT/".work"
        path.mkdir(exist_ok=True)
        work = TemporaryDirectory(dir=path)
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()
        self.code = self.root/".work/restore-031"
        self.version = self.root/"versions/031"
        self.version.mkdir(parents=True)
        self.files = {"run.py":b"# toy\n","docs/test.md":b"test\n"}
        for name,data in self.files.items():
            for folder in (self.root,self.code):
                file = folder/name
                file.parent.mkdir(parents=True,exist_ok=True)
                file.write_bytes(data)
        archive = self.version/"source.zip"
        with ZipFile(archive,"w") as z:
            for name,data in self.files.items():
                z.writestr(name,data)
        spec = dict(version="031",sha256=sha256(archive.read_bytes()).hexdigest(),
                    sources={k:sha256(v).hexdigest() for k,v in self.files.items()})
        (self.version/"manifest.json").write_text(json.dumps(spec),encoding="utf8")

    def check(self):
        return verify_tree(self.root,"031",lambda:None)

    def test_members_and_checkpoint(self):
        self.assertEqual(self.check(),(self.code,2))
        def stop():
            raise RuntimeError("stop")
        with self.assertRaisesRegex(RuntimeError,"stop"):
            verify_tree(self.root,"031",stop)

    def test_rejects_editor_changes_in_both_locations(self):
        for path in (self.root/"run.py",self.code/"run.py"):
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                self.check()
            path.write_bytes(self.files["run.py"])

    def test_missing_and_extra_members(self):
        path = self.code/"docs/no.pyc"
        path.write_bytes(b"unlisted")
        with self.assertRaises(ValueError):
            self.check()
        path.unlink()
        (self.code/"docs/test.md").unlink()
        with self.assertRaises(ValueError):
            self.check()

    def test_archive_change(self):
        (self.version/"source.zip").write_bytes(b"truncated")
        with self.assertRaises(ValueError):
            self.check()
