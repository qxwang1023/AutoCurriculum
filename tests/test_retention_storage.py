"""Interrupted write, incomplete panels and exact split seals on a small fixture."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from autocurriculum.codec import canonical
from autocurriculum.orders.inputs import Unknown
from autocurriculum.retention.protocol import Budget, LIMIT
from autocurriculum.retention.receipt import Record
from autocurriculum.retention.storage import SPLITS, Store, max_bytes, run


def fake_record(split):
    if split.startswith("SC"):
        return Record(split, b"a"*32, ((0,)*12,)*21)
    return Record(split, b"b"*32, (((0,)*10,)*5,)*21, (((0,)*4,)*5,)*3, ((((0,)*2,)*5,)*2,)*2)


@contextmanager
def fixture():
    with TemporaryDirectory() as home, patch("autocurriculum.retention.storage.binding",
                                            side_effect=lambda *_: {"test": True}):
        base = Path(home)
        (base / "runs").mkdir()
        timer = Budget(2, root=base)
        timer.begin()
        archive = SimpleNamespace(timer=timer)
        with timer.batch():
            store = Store(archive, create=True)
        yield archive, store


class StorageTests(TestCase):
    def test_partial_data_cannot_be_summarized(self):
        with fixture() as (archive, store), archive.timer.batch():
            store.write(fake_record("SH01"))
            with self.assertRaises(Unknown):
                store.all()
            with self.assertRaises(Unknown):
                store.close()
            self.assertFalse(store.index.exists())
            with self.assertRaises(Unknown):
                store.read("SH02")
            self.assertLess(max_bytes(), LIMIT)

    def test_resume_after_interruption_and_sealed_readback(self):
        def interrupt(*_):
            raise KeyboardInterrupt

        with fixture() as (archive, store), patch("autocurriculum.retention.storage.compute",
                                                 side_effect=lambda _, key, __: fake_record(key)):
            with self.assertRaises(KeyboardInterrupt):
                run(archive, store, {"SH": None}, after_write=interrupt)
            checkpoint = store.files["SH01"]
            before = checkpoint.read_bytes(), checkpoint.stat().st_mtime_ns
            with archive.timer.batch():
                reopened = Store(archive)
            with patch("builtins.print"):
                run(archive, reopened, {"SH": None}, limit=1, resume=True)
            self.assertTrue(reopened.files["SH02"].exists())
            with archive.timer.batch():
                for split in SPLITS[2:]:
                    reopened.write(fake_record(split))
                partial = reopened.folder / ".index.json.tmp"
                partial.write_bytes(canonical(reopened.summary()) + b"\n")
                seal = reopened.close()
                self.assertFalse(partial.exists())
                self.assertEqual(len(reopened.all()), 52)
                self.assertEqual(seal["parts"], 52)
                self.assertEqual(Store(archive).summary(), seal)
                self.assertEqual(before, (checkpoint.read_bytes(), checkpoint.stat().st_mtime_ns))
                self.assertLess(archive.timer.new_bytes, LIMIT)
                checkpoint.write_bytes(b"damaged")
                with self.assertRaises(Unknown):
                    Store(archive)

    def test_partial_and_corrupt_metadata(self):
        with fixture() as (archive, store), archive.timer.batch():
            record = fake_record("SH01")
            blob = record.encode(store.identity)
            tmp = store.folder / ".SH01.bin.tmp"
            tmp.write_bytes(blob)
            Store(archive).write(record)
            self.assertFalse(tmp.exists())
            self.assertEqual(store.read("SH01"), record)
            (store.folder / "manifest.json").write_bytes(b"{}")
            with self.assertRaisesRegex(Unknown, "binding"):
                Store(archive)

    def test_reject_stray_evidence(self):
        with fixture() as (archive, store), archive.timer.batch():
            unexpected = store.folder / "SH37.bin"
            unexpected.write_bytes(b"unlisted")
            with self.assertRaisesRegex(Unknown, "unexpected"):
                Store(archive)
            self.assertEqual(unexpected.read_bytes(), b"unlisted")
