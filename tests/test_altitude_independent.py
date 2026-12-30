"""Independent last-frame parser, trajectories and reconstruction from tiny arithmetic cases."""

from base64 import b64encode
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
import zlib

from autocurriculum.altitude import independent as other, scoring, estimation
from autocurriculum.altitude.capacity import HIGH, MATCH, PRIOR, SEQUENCE
from autocurriculum.altitude.evidence import Store, observation_block, old_proof, practice_proof
from autocurriculum.altitude.protocol import Budget, PLAN
from autocurriculum.codec import ROOT, read_json, write_json
from autocurriculum.orders.inputs import Policy, checked_frames
from autocurriculum.practice.decode import fuel_key
from autocurriculum.replication.enrollment import NAMES
from autocurriculum.replication.evidence import T, VERIFY, Y
from tools.altitude_constructed import generated
from tools import altitude_endpoint as arithmetic


def ignore():
    pass


def packed(data):
    return b64encode(zlib.compress(bytes(data))).decode("ascii")


class Flights(unittest.TestCase):
    def test_independent_frame_reading_and_command_traces(self):
        text, _, _ = generated(1, ignore)
        tables = checked_frames(text, ignore)
        mapping = fuel_key(scoring.FUEL)
        for j in (0, 1, 20):
            dense = other.frame(text, j)
            active = Policy(mapping, tables[j])
            self.assertEqual(sum(map(bool, dense)), len(tables[j]))
            for state in product((1, 5, 15, 16, 17, 21, 24, 40), range(-4, 2), (0, 1, 4, 7, 13, 20, 24)):
                self.assertEqual(mapping(*state), other.category(*state))
                trips = scoring.all_orders(active, state)
                for p, raw in zip(other.PRIORITIES, trips, strict=True):
                    checked = other.fly(dense, state, p)
                    self.assertEqual(checked, (raw.masks, raw.actions, raw.finish, raw.outcome))

    def test_reject_malformed_rows_at_any_tick(self):
        good_id = [255, 255, 2]  # h=1, v=-32, class=0
        first = other.frame(packed([*good_id, 9, 0]))
        self.assertEqual(first[other.index(1, -32, 0)], 1)
        for body in ([], [255], [1, 9, 0], [*good_id, 0], [*good_id, 9],
                     [*good_id, 9, 9, 0], [*good_id, 10, 0], [*good_id, 9, 161, 0],
                     [*good_id, 17, 0], [*good_id, 9, 0, 0, 9, 0]):
            with self.assertRaises(ValueError):
                other.frame(packed(body))
        for data in ("", None):
            with self.assertRaises(ValueError):
                other.frame(data)
        for j in (-1, 21, False, 1.2):
            with self.assertRaises(ValueError):
                other.frame(packed([*good_id, 9, 0]), j)

    def test_missing_never_excuses_invalid_command_or_state(self):
        rows = bytearray(other.SIZE)
        rows[other.index(1, 0, 0)] = 2
        order = (0, 1, 2)
        with self.assertRaises(ValueError):
            other.fly(bytes(rows), (1, 0, 0), order)
        for state in ((0, 0, 0), (41, 1, 1), (40, 1, 25), (1, 0, -1), (1, True, 4)):
            with self.assertRaises(ValueError):
                other.fly(bytes(other.SIZE), state, order)
        with self.assertRaises(ValueError):
            other.fly(bytes(other.SIZE), (10, 1, 4), (0, 0, 1))
        with self.assertRaises(ValueError):
            other.fly(b"", (10, 1, 4), order)

    def test_one_literal_wire_example(self):
        # Empty rows select thrust one until the last unit, landing on the final tick.
        flight = other.fly(bytes(other.SIZE), (24, -1, 24), (1, 0, 2))
        self.assertEqual(flight, (bytes(24), b"\1" * 24, (0, -1, 0), "soft"))
        alternative = other.fly(bytes(other.SIZE), (24, 0, 24), (1, 0, 2))
        self.assertEqual(alternative, (bytes(24), b"\1" * 24, (24, 0, 0), "timeout"))
        high = other.fly(bytes(other.SIZE), (40, 0, 2), (2, 1, 0))
        self.assertEqual(high, (b"\0", b"\2", (41, 1, 0), "escape"))


class Endpoint(unittest.TestCase):
    def setUp(self):
        rng = Random(3401)
        self.samples = [tuple(tuple(rng.randrange(w*20+1) for w in arithmetic.WIDTH)
                              for _ in range(2)) for _ in NAMES]

    def test_two_sampling_paths_have_identical_totals_for_every_draw(self):
        spec = read_json(ROOT / PLAN)["primary"]
        result = arithmetic.calculate(self.samples, ignore)
        main = estimation.aggregate(self.samples)
        main.update(estimation.decision([r["delta"] for r in main["rows"]], spec, ignore))
        self.assertEqual(result, main)
        self.assertEqual(result["bootstrap"]["sums"],
                         "572fa700c111a1f609f1c61288bfa7725134aa9293639862102372c22f24039c")

    def test_out_of_range_and_incomplete_counts(self):
        for record in (bytes(111), bytes(113), b"\xff" * 112):
            with self.assertRaises(ValueError):
                arithmetic.unpack(record)
        with self.assertRaises(ValueError):
            arithmetic.calculate(self.samples[1:], ignore)
        with self.assertRaises(ValueError):
            arithmetic.calculate([((0,) * 5, (0,) * 4)] + self.samples[1:], ignore)

    def test_independent_chain_decoder_and_nonrecoverable_conflicts(self):
        with TemporaryDirectory() as area:
            root = Path(area)
            folder = root / "runs/1150"
            folder.mkdir(parents=True)
            data = {}
            for key in (VERIFY, *T.values(), *Y.values()):
                marker = b"V150" if key == VERIFY else bytes([int(key[1:3])])
                data[key] = sha256(key.encode()).digest()
                (folder / key).write_bytes(marker + data[key] + bytes(32))
            timer = Budget(1, root=root)
            timer.begin()
            code = sha256(b"fixture").digest()
            old = SimpleNamespace(data=data)
            store = Store(SimpleNamespace(timer=timer, identity=code, previous=old, unchanged=timer.check))
            for key in SEQUENCE:
                entry = None
                if key == MATCH:
                    entry = practice_proof(old)
                if key in PRIOR:
                    entry = old_proof(old, PRIOR[key])
                if key in HIGH:
                    rows = [SimpleNamespace(name=name, digest=bytes(32), counts=self.samples[NAMES.index(name)])
                            for name in HIGH[key]]
                    entry = observation_block(key, rows)
                with timer.batch():
                    store.append(key, entry)
            closed = estimation.closure(store, "b" * 40)
            write_json(root / estimation.CLOSURE, closed)
            samples, proof = arithmetic.receipts(root, code, ignore)
            self.assertEqual(samples, self.samples)
            self.assertEqual(proof["closure"], closed)
            with self.assertRaises(ValueError):
                arithmetic.receipts(root, bytes(32), ignore)
            (timer.folder / ".H02.bin.prefix.tmp").write_bytes(store.records["H02.bin"][:19])
            self.assertEqual(arithmetic.receipts(root, code, ignore), (samples, proof))
            (timer.folder / ".H02.bin.prefix.tmp").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                arithmetic.receipts(root, code, ignore)
            (timer.folder / ".H02.bin.prefix.tmp").unlink()
            path = folder / Y[NAMES[-1]]
            path.write_bytes(bytes(len(path.read_bytes())))
            with self.assertRaisesRegex(ValueError, "chain"):
                arithmetic.receipts(root, code, ignore)


if __name__ == "__main__":
    unittest.main()
