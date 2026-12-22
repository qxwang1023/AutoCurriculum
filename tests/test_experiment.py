from copy import deepcopy
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from autocurriculum import batches
from autocurriculum.codec import ROOT, read_json, write_json
from autocurriculum.evaluation import evaluate
from autocurriculum.pools import build
from autocurriculum.runtime import Budget, Pause
from autocurriculum.snapshots import read_raw
from autocurriculum.student import Student
from autocurriculum.training import epsilon, train, learning_digest
from autocurriculum.world import step, HORIZON


def mini():
    c = read_json(ROOT/"configs/pilot.json")
    c.update(steps=600, stride=100, seeds=[9], methods=["uniform", "progress"])
    c["shock"].update(at=300, episodes=4, until=100, stride=50)
    return c


class Learning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pools = build()

    def test_step_annealing(self):
        params = mini()["student"]
        self.assertAlmostEqual(epsilon(0, 100, params), 0.8)
        self.assertAlmostEqual(epsilon(99, 100, params), 0.05)
        self.assertAlmostEqual(epsilon(101, 100, params), 0.05)
        self.assertAlmostEqual(epsilon(50, 100, dict(params, anneal_fraction=0.5)), 0.05)

    def test_all_teachers_steps_and_action_log(self):
        cfg = mini()
        for method in batches.REGISTRY:
            raw, _ = train(cfg, self.pools["train"], method, 9)
            self.assertEqual(sum(len(r[2]) for r in raw["records"]), cfg["steps"])
            self.assertEqual([f["step"] for f in raw["snapshots"]], list(range(0, 601, 100)))
            self.assertFalse(raw["snapshots"][0]["q"])
            for b, ix, text, result in raw["records"]:
                state = self.pools["train"][b][ix]
                done = ""
                for i, action in enumerate(text):
                    self.assertFalse(done)
                    state, _, done = step(state, int(action), HORIZON - i)
                self.assertEqual(done, result)

    def test_blind_to_probes_and_checkpoint_interval(self):
        cfg = mini()
        for method in ("progress", "rolling"):
            a, _ = train(cfg, self.pools["train"], method, 9)
            evaluate(a, self.pools["dev"])
            changed = deepcopy(self.pools)
            changed["dev"], changed["sealed"] = changed["sealed"], changed["dev"]
            b, _ = train(cfg, changed["train"], method, 9)
            self.assertEqual(a, b)
            c, _ = train(dict(cfg, stride=200), self.pools["train"], method, 9)
            self.assertEqual(c["records"], a["records"])
            self.assertEqual(c["snapshots"], a["snapshots"][::2])
            self.assertEqual(c["decisions"], a["decisions"][::2])

    def test_restoring_does_not_mutate_snapshot(self):
        q = [[1, -2, 0, 0.0, -1.0, 1.0]]
        s = Student.restore(q)
        self.assertEqual(s.greedy((1, -2, 2)), 2)
        s.update((1, -2, 2), 2, -1, (0, -1, 0), True)
        self.assertEqual(q[0][-1], 1.0)

    def test_controlled_block_same_order_all_teachers(self):
        cfg = mini()
        forced_lists = []
        for method in cfg["methods"]:
            raw, _ = train(cfg, self.pools["train"], method, 9, "shock")
            frames = raw["snapshots"]
            self.assertEqual(frames[0]["step"], 300)
            self.assertEqual([r["label"] for r in frames], ["pre", "post", "recovery", "recovery", "end"])
            self.assertEqual(frames[2]["step"] - frames[1]["step"], 50)
            baseline, _ = train(cfg, self.pools["train"], method, 9)
            self.assertEqual(frames[0]["q"], baseline["snapshots"][3]["q"])
            offset, forced = 0, []
            for b, i, seq, _ in raw["records"]:
                if 300 <= offset < raw["released"]:
                    forced.append((b, i))
                offset += len(seq)
            self.assertEqual(offset, cfg["steps"])
            self.assertEqual(len(forced), 4)
            self.assertEqual({b for b, _ in forced}, {4})
            forced_lists.append(forced)
            replay, _ = train(cfg, self.pools["train"], method, 9, "shock",
                              schedule=[r[:2] for r in raw["records"]])
            self.assertEqual(learning_digest(raw), learning_digest(replay))
        self.assertEqual(forced_lists[0], forced_lists[1])


class BatchSafety(unittest.TestCase):
    def setUp(self):
        # All scratch data remains in this checkout.
        self.temp = TemporaryDirectory(dir=ROOT)
        self.folder = Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)
        self.config = mini()

    def launch(self, **opts):
        return batches.experiment("010", self.config, minutes=1, resume=True, root=self.folder,
                                  verbose=False, **opts)

    def test_actual_interruption_atomic_redo(self):
        def interrupt(key):
            if "progress" in key:
                raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.launch(hook=interrupt)
        folder = self.folder/"runs/010"
        r1 = folder/"receipts/base-uniform-9.json"
        r2 = folder/"receipts/base-progress-9.json"
        before = r1.read_bytes()
        self.assertFalse(r2.exists())
        self.assertTrue((folder/"raw/base-progress-9.json.gz").exists())
        self.assertEqual(self.launch(), 2)
        self.assertEqual(r1.read_bytes(), before)
        batches.experiment("011", self.config, minutes=1, root=self.folder, resume=False, verbose=False)
        for part in ("raw", "dev"):
            for path in (folder/part).glob("*.json.gz"):
                self.assertEqual(path.read_bytes(), (folder.parent/"011"/part/path.name).read_bytes())

    def test_safe_pause_and_replay(self):
        flag = self.folder/"STOP_REQUESTED"
        with self.assertRaisesRegex(Pause, "STOP_REQUESTED"):
            self.launch(hook=lambda key: flag.touch())
        self.assertTrue(flag.exists())
        folder = self.folder/"runs/010"
        self.assertEqual(len(list((folder/"receipts").glob("*"))), 1)
        flag.unlink()
        self.assertEqual(self.launch(), 2)
        schedule = self.folder/"schedule.json"
        batches.export_schedule(folder, "base-progress-9", schedule)
        certificate = batches.replay_schedule(folder, schedule, Budget(1, self.folder))
        self.assertEqual(len(certificate), 64)
        rows = read_json(schedule)
        rows["lessons"][0] = [0, 99999]
        write_json(schedule, rows)
        with self.assertRaises(ValueError):
            batches.replay_schedule(folder, schedule, Budget(1, self.folder))

    def test_expired_active_round_and_closed_round(self):
        past = datetime.now().astimezone() - timedelta(days=1)
        state = {"deadline": past.isoformat(), "status": "active"}
        write_json(self.folder/"STATE.json", state)
        with self.assertRaises(Pause):
            self.launch()
        state["status"] = "closed"
        write_json(self.folder/"STATE.json", state)
        self.assertEqual(self.launch(max_batches=1), 1)
        with self.assertRaises(Pause):
            Budget(1e-9, self.folder).check()

    def test_acceptance_reserve(self):
        now = datetime.now().astimezone()
        state = dict(deadline=(now + timedelta(minutes=25)).isoformat(),
                     acceptance_at=(now - timedelta(minutes=5)).isoformat(), status="active")
        write_json(self.folder/"STATE.json", state)
        with self.assertRaises(Pause):
            Budget(60, self.folder).check()
        Budget(60, self.folder, allow_acceptance=True).check()

    def test_configuration_and_integrity(self):
        self.launch()
        self.config["seeds"] = [3]
        with self.assertRaisesRegex(ValueError, "configuration"):
            self.launch()
        self.config = mini()
        d = self.folder/"runs/010"
        (d/"raw/base-uniform-9.json.gz").write_bytes(b"broken")
        with self.assertRaisesRegex(ValueError, "damaged"):
            self.launch()

    def test_teacher_choices_identical_if_heldout_files_exchanged(self):
        self.launch(max_batches=1)
        d = self.folder/"runs/010"
        sealed = d/"inputs/sealed.json"
        sealed.write_bytes(b"deliberately inaccessible data")
        self.launch()
        other, _ = train(self.config, build()["train"], "progress", 9)
        raw = read_raw(d/"raw/base-progress-9.json.gz")
        self.assertEqual(other["records"], raw["records"])
        self.assertEqual(learning_digest(other), learning_digest(raw))
        with self.assertRaisesRegex(ValueError, "checksum"):
            batches.load_pool(d, batches.load_manifest(d)[0], "sealed")
