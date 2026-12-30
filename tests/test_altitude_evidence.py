"""Non-scientific fixtures for 1151. None of these records are written under runs/."""

from hashlib import sha256
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from autocurriculum.altitude.capacity import (COMPLETE, HEADER, HIGH, INDEX, LENGTH, LIMIT,
                                              MATCH, PEOPLE, PRIOR, SEQUENCE, WIDTHS)
from autocurriculum.altitude.evidence import (Store, decode_counts, encode_counts, observation_block,
                                              old_proof, practice_proof)
from autocurriculum.altitude.protocol import Budget, Reader
from autocurriculum.replication.enrollment import NAMES
from autocurriculum.replication.evidence import T, VERIFY, Y
from autocurriculum.runtime import Pause

MAXIMA = tuple(PEOPLE * x for x in WIDTHS)
ZERO = (0,) * len(WIDTHS)
FIRST = next(iter(HIGH))


def toy_program(root):
    (root / "runs").mkdir(exist_ok=True)
    timer = Budget(3, root=root)
    timer.begin()
    fake = {name: sha256(name.encode()).digest() for name in (VERIFY, *T.values(), *Y.values())}
    return SimpleNamespace(identity=b"f" * 32, timer=timer, previous=SimpleNamespace(data=fake),
                           unchanged=timer.check)


def rows(names):
    return [SimpleNamespace(name=name, digest=sha256(name.encode()).digest(),
                            counts=((NAMES.index(name),) * 5, MAXIMA)) for name in names]


def value(store, key):
    old = store.program.previous
    if key == MATCH:
        return practice_proof(old)
    if key in PRIOR:
        return old_proof(old, PRIOR[key])
    if key in HIGH:
        return observation_block(key, rows(HIGH[key]))
    return None


def advance(store, until=None):
    while store.next_key != until:
        with store.timer.batch():
            key = store.next_key
            store.append(key, value(store, key))


class Files(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        self.store = self.resume()
        self.base = self.store.folder

    def resume(self):
        return Store(toy_program(self.root))

    def make_temp(self, key, data):
        self.base.mkdir(exist_ok=True)
        path = self.base / ("." + key + ".tmp")
        path.write_bytes(data)
        return path

    def test_clean_reopen_each_boundary_and_no_partial_inference(self):
        for name in SEQUENCE:
            with self.assertRaises(ValueError):
                self.store.counts()
            self.assertEqual(self.store.next_key, name)
            self.assertEqual(self.store.ready, name in HIGH or name == INDEX)
            with self.store.timer.batch():
                self.store.append(name, value(self.store, name))
            self.store = self.resume()
        self.assertIsNone(self.store.next_key)
        self.assertEqual(self.store.timer.new_bytes, COMPLETE)
        self.assertEqual(self.store.counts(), tuple(r.counts for r in rows(NAMES)))
        self.assertEqual(self.store.timer.new_bytes, self.store.timer.used_bytes)
        self.assertEqual(self.store.timer.new_bytes, self.store.timer.since)
        with self.assertRaises(ValueError), self.store.timer.batch():
            self.store.append(INDEX)

    def test_old_inputs_read_only(self):
        reader = Reader(self.store.timer)
        self.assertEqual(reader.folder, self.root / "runs" / "1150")
        self.assertFalse(hasattr(reader, "write_once"))
        self.assertFalse(hasattr(reader, "reserve"))
        advance(self.store, FIRST)
        self.store.program.previous.data[T[NAMES[0]]] = bytes(32)
        with self.assertRaises(ValueError):
            self.store.unchanged()

    def test_prerequisites_and_wrong_prior_proof(self):
        with self.assertRaises(ValueError):
            self.store.append(HEADER)
        with self.assertRaises(ValueError), self.store.timer.batch():
            self.store.append(FIRST, value(self.store, FIRST))
        advance(self.store, MATCH)
        with self.assertRaises(ValueError), self.store.timer.batch():
            self.store.append(MATCH, bytes(32))
        advance(self.store, next(iter(PRIOR)))
        with self.assertRaises(ValueError), self.store.timer.batch():
            self.store.append(self.store.next_key, bytes(32))
        self.assertEqual(len(self.store.records), 2)

    def test_every_byte_rejects_a_change(self):
        # Work in memory, flipping a bit at each possible byte offset, then restoring it.
        advance(self.store)
        prior = self.store.records
        self.store.records = {}
        for key in SEQUENCE:
            for i in range(LENGTH[key]):
                altered = bytearray(prior[key])
                altered[i] ^= 1
                with self.assertRaises(ValueError):
                    self.store._accept(key, bytes(altered))
            self.store._accept(key, prior[key])
        self.assertEqual(prior, self.store.records)

    def test_missing_block_and_invalid_final_index(self):
        advance(self.store)
        record = self.base / FIRST
        blob = record.read_bytes()
        record.unlink()
        with self.assertRaisesRegex(ValueError, "hole"):
            self.resume()
        record.write_bytes(blob)
        (self.base / INDEX).write_bytes(bytes(LENGTH[INDEX]))
        with self.assertRaises(ValueError):
            self.resume()
        with self.assertRaises(ValueError):
            self.store.counts()

    def test_tampering_with_program_or_evidence_during_a_block(self):
        advance(self.store, FIRST)
        program = toy_program(self.root)
        program.identity = bytes(32)
        with self.assertRaises(ValueError):
            Store(program)
        self.store.program.unchanged = lambda: (_ for _ in ()).throw(ValueError("test change"))
        with self.assertRaisesRegex(ValueError, "test change"), self.store.timer.batch():
            self.store.append(FIRST, value(self.store, FIRST))
        self.assertFalse((self.base / FIRST).exists())
        self.store = self.resume()
        (self.root / "runs" / "unrelated").write_bytes(b"1")
        with self.assertRaisesRegex(ValueError, "other run"), self.store.timer.batch():
            self.store.append(FIRST, value(self.store, FIRST))

    def test_complete_temporary_reused_at_no_extra_cost(self):
        advance(self.store, FIRST)
        blob = self.store._make(FIRST, value(self.store, FIRST))
        temp = self.make_temp(FIRST, blob)
        store = self.resume()
        credit = store.timer.new_bytes
        with store.timer.batch():
            store.append(FIRST, value(store, FIRST))
        self.assertEqual(credit, store.timer.new_bytes)
        self.assertFalse(temp.exists())
        self.assertEqual((self.base / FIRST).read_bytes(), blob)
        self.assertIsNone(store.fragment)
        self.assertEqual(store.records, self.resume().records)

    def test_matching_short_write_preserved_while_retry_succeeds(self):
        advance(self.store, FIRST)
        blob = self.store._make(FIRST, value(self.store, FIRST))
        temp = self.make_temp(FIRST, blob[:-1])
        store = self.resume()
        advance(store)
        self.assertFalse(temp.exists())
        self.assertEqual(self.resume().fragment, (FIRST, blob[:-1]))
        self.assertEqual(store.timer.new_bytes, COMPLETE + len(blob) - 1)
        self.assertLess(store.timer.new_bytes, LIMIT)
        self.assertEqual(self.resume().counts(), tuple(r.counts for r in rows(NAMES)))

    def test_second_interruption_or_conflict_preserves_both_files(self):
        advance(self.store, FIRST)
        blob = self.store._make(FIRST, value(self.store, FIRST))
        interrupted = self.make_temp(FIRST, blob[:20])
        store = self.resume()
        with store.timer.batch():
            store._partial(FIRST, blob)
        self.assertFalse(interrupted.exists())
        self.make_temp(FIRST, blob[:19])
        attempt = self.resume()
        with self.assertRaises(Pause), attempt.timer.batch():
            attempt.append(FIRST, value(attempt, FIRST))
        self.assertEqual(attempt.fragment, (FIRST, blob[:20]))
        self.assertEqual(attempt.pending, (FIRST, blob[:19]))
        self.assertEqual(interrupted.read_bytes(), blob[:19])
        self.assertFalse((self.base / FIRST).exists())

    def test_conflicting_pending_is_never_replaced(self):
        path = self.make_temp(HEADER, b"diff")
        store = self.resume()
        with self.assertRaises(Pause), store.timer.batch():
            store.append(HEADER)
        self.assertEqual(path.read_bytes(), b"diff")
        self.assertFalse((self.base / HEADER).exists())

    def test_invalid_names_sizes_and_links(self):
        for name, size in ((HEADER, 0), ("alien.bin", 0), ("." + MATCH + ".tmp", 0),
                           ("." + HEADER + ".tmp", 37), ("." + HEADER + ".prefix.tmp", 36)):
            self.base.mkdir(exist_ok=True)
            path = self.base / name
            path.write_bytes(bytes(size))
            with self.assertRaises(ValueError):
                self.resume()
            path.unlink()
        advance(self.store, MATCH)
        try:
            (self.root / "other").hardlink_to(self.base / HEADER)
        except OSError:
            return  # Some removable filesystems cannot store hard links.
        with self.assertRaises(ValueError):
            self.resume()

    def test_stop_during_write_and_unexpected_writer(self):
        guard = self.root / "STOP_REQUESTED"
        with self.assertRaises(Pause), self.store.timer.batch():
            guard.write_bytes(b"keep")
            self.store.append(HEADER)
        self.assertEqual(guard.read_bytes(), b"keep")
        self.assertFalse(self.base.exists())
        guard.unlink()
        with self.assertRaises(ValueError), self.store.timer.batch():
            self.store.timer.write_once("../1150/plan.bin", bytes(36))
        with self.assertRaises(ValueError), self.store.timer.batch():
            self.store.timer.write_once(HEADER, b"short")
        self.assertFalse(self.base.exists())


class Counts(unittest.TestCase):
    def test_arms_then_buckets(self):
        for arms in ((ZERO, MAXIMA), (MAXIMA, ZERO), (MAXIMA, MAXIMA)):
            data = encode_counts(arms)
            self.assertEqual(data, b"".join(n.to_bytes(2, "big") for row in arms for n in row))
            self.assertEqual(decode_counts(data), arms)

    def test_no_bool_partial_or_too_large_even_within_uint16(self):
        for item in (False, True, -1, 0.2, MAXIMA[0] + 1):
            with self.assertRaises(ValueError):
                encode_counts(((item, *ZERO[1:]), ZERO))
        for arms in ((), (ZERO,), (ZERO, ()), (ZERO, ZERO, ZERO)):
            with self.assertRaises(ValueError):
                encode_counts(arms)
        for data in (b"", bytes(19), b"\xff" * 20, bytes(21)):
            with self.assertRaises(ValueError):
                decode_counts(data)

    def test_wrong_high_split_order_and_incomplete_digest(self):
        batch = rows(HIGH[FIRST])
        for items in (batch[:-1], batch[::-1], [batch[0]] * 4):
            with self.assertRaises(ValueError):
                observation_block(FIRST, items)
        batch[1].digest = b""
        with self.assertRaises(ValueError):
            observation_block(FIRST, batch)


if __name__ == "__main__":
    unittest.main()
