"""Structural tests use synthetic bytes in an isolated empty project root."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from autocurriculum.codec import ROOT, read_json
from autocurriculum.replication.enrollment import Invalid, NAMES, PLAN as DESIGN, WIDTHS
from autocurriculum.replication.evidence import (
    CHECK, CLOCK, F, FIXED, INDEX, LENGTH, MATCH, PLAN, RESULT, SEQUENCE, Store,
    T, TOTAL, TRAIN, VERIFY, Y, frame_counts, layout, practice_bytes,
)
from autocurriculum.replication.practice import Gate
from autocurriculum.replication.protocol import Budget
from autocurriculum.replication.statistics import primary
from autocurriculum.runtime import Pause, exclusive


GATE = Gate(0.01, 0.0025, 0.01, 0.001, 0.99, 0.01)


def setup(root):
    timer = Budget(2, root=root)
    timer.begin()
    study = SimpleNamespace(identity=b"H"*32, plan=read_json(ROOT / DESIGN), timer=timer)
    with timer.batch():
        return Store(study)


def practice(store):
    store.append(PLAN, store.study.identity)
    for j, key in enumerate(T.values()):
        store.append(key, practice_bytes(bytes([j])*32, GATE))
    store.append(TRAIN, store.root_for(TRAIN))


def complete(store):
    practice(store)
    store.append(VERIFY, store.replayed_digest() + MATCH.pack(*GATE.values()))
    for j, key in enumerate(Y.values()):
        store.append(key, bytes([j+100])*32 + bytes(200))
    store.append(INDEX, store.root_for(INDEX))


def fixed(store):
    for j, key in enumerate(F):
        store.append(key, b"".join(bytes([j*6+i])*32 for i in range(6)))
    store.append(FIXED, store.root_for(FIXED))
    store.append(CHECK, store.replayed_digest(clock=True) + CLOCK.pack(*GATE.values()[:4]))
    store.append(RESULT, bytes(32) + TOTAL.pack(*[720*w for w in WIDTHS]))


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory(dir=ROOT)
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        (self.root / "runs").mkdir()
        self.store = setup(self.root)
        self.timer = self.store.timer

    def test_real_size_both_controls_and_global_limits(self):
        self.assertEqual(layout(), (13928, 1606, 265))
        with self.timer.batch():
            complete(self.store)
            self.assertEqual(self.timer.new_bytes, 13928)
            self.assertEqual(self.store.gate(), GATE)
            fixed(self.store)
            self.store.unchanged()
            self.assertEqual(tuple(self.store.data), SEQUENCE)
            self.assertEqual(self.store.gate(clock=True).values(), GATE.values()[:4])
            self.assertEqual(self.store.clock_training(NAMES[-1]), bytes([35])*32)
        size = sum(p.stat().st_size for p in self.timer.folder.iterdir())
        self.assertEqual(size, 15534)
        resumed = setup(self.root)
        self.assertEqual((resumed.timer.new_bytes, resumed.timer.used_bytes, resumed.timer.since),
                         (size, size, size))
        with resumed.timer.batch():
            resumed.timer.reserve(265)
            with self.assertRaises(Pause):
                resumed.timer.reserve(202)

    def test_cross_stage_writes_and_partial_inference_refused(self):
        with self.timer.batch():
            with self.assertRaises(Invalid):
                self.store.append(T["NH01"], practice_bytes(bytes(32), GATE))
            practice(self.store)
            with self.assertRaises(Invalid):
                self.store.append(TRAIN, self.store.root_for(TRAIN))
            with self.assertRaises(Invalid):
                self.store.append(VERIFY, bytes(32) + MATCH.pack(*GATE.values()))
            with self.assertRaises(Invalid):
                self.store.gate()
            self.store.append(VERIFY, self.store.replayed_digest() + MATCH.pack(*GATE.values()))
            with self.assertRaises(Invalid):
                self.store.outcome("NH01")
            with self.assertRaises(Invalid):
                self.store.append(Y["NH01"], bytes(32) + b"\xff" + bytes(199))
            self.store.append(Y["NH01"], bytes(232))
        with self.assertRaisesRegex(Invalid, "incomplete panel"):
            primary(self.store)

    def test_all_zero_is_complete_evidence(self):
        with self.timer.batch():
            complete(self.store)
        data = primary(self.store)
        self.assertEqual(data["delta"], 0)
        self.assertEqual(data["signs"], [0, 36, 0])
        self.assertEqual(data["student_signs"], [0, 720, 0])
        self.assertEqual(data["matched_splits"], 36)
        self.assertEqual(data["bootstrap"]["interval"], [0, 0])
        self.assertEqual(data["reason"], "inconclusive")

    def test_flip_cut_swap_and_missing_are_distinct_from_zero(self):
        with self.timer.batch():
            complete(self.store)
        path = self.timer.folder / Y["NH02"]
        valid = path.read_bytes()
        for damage in (valid[2:], valid[:-1]+bytes([valid[-1]^1]),
                       (path.parent / Y["NH03"]).read_bytes(), b""):
            path.write_bytes(damage)
            with self.assertRaises(Invalid):
                setup(self.root)
        path.unlink()
        with self.assertRaisesRegex(Invalid, "hole"):
            setup(self.root)
        path.write_bytes(valid)
        with self.timer.batch():
            self.store.unchanged()
            self.store.study.identity = b"D"*32
            with self.assertRaises(Invalid):
                self.store.unchanged()

    def test_damaged_optional_result_does_not_rewrite_primary(self):
        with self.timer.batch():
            complete(self.store)
            fixed(self.store)
            (self.timer.folder / RESULT).write_bytes(b"broken")
            with self.assertRaises(Invalid):
                self.store.unchanged()
            clean = Store(self.store.study, primary_only=True)
            self.assertEqual(clean.tags[INDEX], self.store.tags[INDEX])
            self.assertNotIn(RESULT, clean.tags)

    def test_exact_temp_recovery_and_conflicting_file_preservation(self):
        with self.timer.batch():
            self.store.append(PLAN, self.store.study.identity)
        target = self.timer.folder / PLAN
        temp = target.with_name("." + PLAN + ".tmp")
        original = target.read_bytes()
        target.rename(temp)
        stamp = temp.stat().st_mtime_ns
        loaded = setup(self.root)
        with loaded.timer.batch():
            loaded.append(PLAN, loaded.study.identity)
        self.assertEqual(target.stat().st_mtime_ns, stamp)
        self.assertEqual(target.read_bytes(), original)
        self.assertEqual(loaded.timer.new_bytes, LENGTH[PLAN])
        target.rename(temp)
        temp.write_bytes(b"interrupted")
        loaded = setup(self.root)
        with loaded.timer.batch(), self.assertRaises(Pause):
            loaded.append(PLAN, loaded.study.identity)
        self.assertFalse(target.exists())
        self.assertEqual(temp.read_bytes(), b"interrupted")

    def test_stop_kernel_lock_and_time_guard(self):
        with exclusive(self.root), self.assertRaises(Pause):
            with exclusive(self.root):
                self.fail("lock should be exclusive")
        with self.timer.batch():
            self.store.append(PLAN, self.store.study.identity)
        switch = self.root / "STOP_REQUESTED"
        switch.touch()
        with self.assertRaisesRegex(Pause, "STOP_REQUESTED"):
            self.timer.check()
        with self.assertRaisesRegex(Pause, "STOP_REQUESTED"):
            setup(self.root)
        self.assertTrue(switch.is_file())
        self.assertTrue((self.timer.folder / PLAN).is_file())
        self.assertRaises(ValueError, Budget, float("nan"), root=self.root)

    def test_ranges_lengths_and_ambiguous_entries(self):
        counts = bytes([n for n in WIDTHS for _ in range(2)]*20)
        self.assertEqual(frame_counts(counts)[-1][-1], (35, 35))
        for data in (counts[:-1], counts+b"\0", counts[:-1]+b"\x24", [0]*200):
            with self.assertRaises(Invalid):
                frame_counts(data)
        with self.timer.batch():
            self.store.append(PLAN, self.store.study.identity)
            (self.timer.folder / ".manifest.bin.tmp").write_bytes(b"ambiguous")
            with self.assertRaises(Invalid):
                self.store.unchanged()


if __name__ == "__main__":
    unittest.main()
