"""Binary evidence, temporal identities, corrupt inputs and resource boundaries."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from autocurriculum.orders.inputs import Unknown
from autocurriculum.retention.protocol import Budget, LIMIT, SC, SH
from autocurriculum.retention.receipt import LENGTH, Record, decode
from autocurriculum.retention.stream import lane_counts
from autocurriculum.runtime import Pause

KEY = b"k" * 32


def ordinary(hit=1, split="SH01"):
    row = (hit,) * 10
    events = (((hit, 0, 0, 0),) * 5,) * 3
    scopes = ((((hit, hit),) * 5,) * 2,) * 2
    return Record(split, b"s" * 32, ((row,) * 5,) * 21, events, scopes)


def pressure(hit=0, split="SC01"):
    return Record(split, b"p" * 32, ((hit,) * 12,) * 21)


class CountFiles(unittest.TestCase):
    def test_sizes_and_round_trip(self):
        self.assertEqual(LENGTH, {"SH": 2404, "SC": 356})
        size = 0
        for key in SC + SH:
            record = pressure(6, key) if key in SC else ordinary(700, key)
            data = record.encode(KEY)
            self.assertEqual(len(data), LENGTH[key[:2]])
            self.assertEqual(decode(data, key, KEY), record)
            self.assertEqual(record.encode(KEY), data)
            size += len(data)
        self.assertEqual(size, 92240)
        self.assertGreaterEqual(LIMIT - size, 16760)

    def test_changed_bytes_binding_and_truncation(self):
        for item in (ordinary(), pressure()):
            raw = item.encode(KEY)
            for broken in (raw[:10], raw[:-1], raw+b"x", raw[:100]+b"Y"+raw[101:]):
                with self.assertRaises(Unknown):
                    decode(broken, item.split, KEY)
            with self.assertRaises(Unknown):
                decode(raw, item.split, b"K" * 32)
            with self.assertRaises(Unknown):
                decode(raw, item.split[:2] + "02", KEY)

    def test_invalid_even_with_new_checksum(self):
        raw = bytearray(ordinary().encode(KEY)[:-32])
        raw[72:74] = (2).to_bytes(2, "big")
        with self.assertRaisesRegex(Unknown, "initial"):
            decode(raw + sha256(raw).digest(), "SH01", KEY)
        for bad in (pressure(7), ordinary(701)):
            with self.assertRaisesRegex(Unknown, "out of range"):
                bad.encode(KEY)
        ref = ordinary()
        invalid = ((0,) * 10,) * 5
        with self.assertRaises(Unknown):
            Record("SH01", ref.proof, (ref.frames[0], invalid, *ref.frames[2:]),
                   ref.events, ref.mechanisms).encode(KEY)

    def test_lanes_are_carry_free(self):
        words = [((i * 1217) ^ 0b1011011010101010) & 65535 for i in range(107)]
        self.assertEqual(lane_counts(words),
                         tuple(sum((w >> j) & 1 for w in words) for j in range(16)))
        self.assertEqual(lane_counts([65535] * 107), (107,) * 16)

    def test_single_study_cap_and_preserved_stop(self):
        with TemporaryDirectory() as home:
            base = Path(home)
            (base / "runs/1149").mkdir(parents=True)
            timer = Budget(1, root=base)
            timer.begin()
            with timer.batch():
                with self.assertRaises(Pause):
                    timer.reserve(LIMIT+1)
                self.assertEqual(timer.new_bytes, 0)
                with self.assertRaises(ValueError):
                    timer.reserve(-1)
                with self.assertRaises(ValueError):
                    timer.write_once("../bad", b"bad")
            (base/"STOP_REQUESTED").touch()
            with self.assertRaises(Pause):
                with timer.batch():
                    self.fail("entered a stopped batch")
            self.assertTrue((base/"STOP_REQUESTED").is_file())

    def test_stale_or_partial_data_are_not_replaced(self):
        with TemporaryDirectory() as home:
            base = Path(home)
            folder = base / "runs/1149"
            folder.mkdir(parents=True)
            partial = folder / ".x.tmp"
            partial.write_bytes(b"partial")
            timer = Budget(1, root=base)
            timer.begin()
            with timer.batch():
                with self.assertRaises(Pause):
                    timer.write_once("x", b"different")
                self.assertEqual(partial.read_bytes(), b"partial")
                timer.write_once("y", b"first")
                with self.assertRaises(ValueError):
                    timer.write_once("y", b"other")
                self.assertEqual((folder / "y").read_bytes(), b"first")


if __name__ == "__main__":
    unittest.main()
