"""Exercise a read-only receipt audit against synthetic 1151 writer output."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from autocurriculum.altitude.capacity import HIGH, MATCH, PRIOR, SEQUENCE, LENGTH, LIMIT
from autocurriculum.altitude.estimation import CLOSURE, closure
from autocurriculum.altitude.evidence import Store
from autocurriculum.codec import write_json
from autocurriculum.runtime import Pause
from tests.test_altitude_evidence import advance, toy_program, value
from tools import altitude_progress as progress


class Prefix(unittest.TestCase):
    def setUp(self):
        area = TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        self.store = Store(toy_program(self.root))
        self.program = self.store.program
        self.expected = [value(self.store, k) for k in (MATCH, *PRIOR)]

    def inspect(self):
        return progress.audit(self.root, self.program.identity, self.expected, self.store.timer.check)

    def test_every_clean_boundary_without_decoding(self):
        self.assertEqual(progress.RESERVED, LIMIT)
        self.assertEqual(progress.LENGTHS, [LENGTH[k] for k in SEQUENCE])
        with patch("tools.altitude_endpoint.unpack", side_effect=AssertionError("should stay blind")):
            for n, key in enumerate(SEQUENCE, 1):
                with self.store.timer.batch():
                    self.store.append(key, value(self.store, key))
                prior = sum(len(batch) for k, batch in PRIOR.items() if k in self.store.records)
                high = sum(len(batch) for k, batch in HIGH.items() if k in self.store.records)
                self.assertEqual(self.inspect(), dict(study="1151", files=n, bytes=self.store.timer.new_bytes,
                                 practice_splits=36 if MATCH in self.store.records else 0, prior_splits=prior,
                                 high_splits=high, index=self.store.next_key is None, closure=False,
                                 next_file=self.store.next_key))
            doc = closure(self.store, "4" * 40)
            write_json(self.root / CLOSURE, doc)
            self.assertTrue(self.inspect()["closure"])
            pointer = self.root / CLOSURE
            pointer.write_bytes(b'{"study":"1151",' + pointer.read_bytes()[1:])
            with self.assertRaisesRegex(ValueError, "duplicate closure key"):
                self.inspect()
            write_json(self.root / CLOSURE, dict(doc, sha256="1" * 64))
            with self.assertRaisesRegex(ValueError, "closure mismatch"):
                self.inspect()
            self.store.unchanged()

    def test_hole_interruption_and_premature_closure(self):
        advance(self.store, "V03.bin")
        path = self.store.folder / "V02.bin"
        extra = self.store.folder / ".V03.bin.tmp"
        extra.write_bytes(b"fragment")
        with self.assertRaisesRegex(ValueError, "prefix"):
            self.inspect()
        self.assertEqual(extra.read_bytes(), b"fragment")
        extra.unlink()
        write_json(self.root / CLOSURE, {})
        with self.assertRaisesRegex(ValueError, "before index"):
            self.inspect()
        (self.root / CLOSURE).unlink()
        (self.store.folder / "V01.bin").unlink()
        with self.assertRaisesRegex(ValueError, "prefix"):
            self.inspect()
        self.assertEqual(path.read_bytes(), self.store.records[path.name])

    def test_all_receipt_types_reject_same_size_changes(self):
        advance(self.store)
        for name, original in self.store.records.items():
            with self.subTest(file=name):
                path = self.store.folder / name
                broken = bytes([original[0] ^ 1]) + original[1:]
                path.write_bytes(broken)
                with self.assertRaises(ValueError):
                    self.inspect()
                self.assertEqual(path.read_bytes(), broken)
                path.write_bytes(original)

    def test_different_prior_inputs_and_stop_are_preserved(self):
        advance(self.store, "H01.bin")
        for i, original in enumerate(self.expected):
            self.expected[i] = bytes(32)
            with self.assertRaisesRegex(ValueError, "receipt mismatch"):
                self.inspect()
            self.expected[i] = original
        stop = self.root / "STOP_REQUESTED"
        stop.write_bytes(b"pause")
        with self.assertRaises(Pause):
            self.inspect()
        self.assertEqual(stop.read_bytes(), b"pause")


if __name__ == "__main__":
    unittest.main()
