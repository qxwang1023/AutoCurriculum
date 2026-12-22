import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from autocurriculum.batches import experiment, load_manifest
from autocurriculum.audit import audit, audit_flight
from autocurriculum.codec import ROOT, read_json, write_json
from autocurriculum.results import rebuild
from autocurriculum.runtime import Budget
from autocurriculum.evaluation import rates
from autocurriculum.sealed import complete_scores, lock_run, read_lock, read_score, score_run
from autocurriculum.world import HORIZON, step
from tests.test_experiment import mini


class LockedScoring(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory(dir=ROOT)
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root/"docs").mkdir()
        shutil.copyfile(ROOT/"docs/protocol.md", self.root/"docs/protocol.md")
        self.folder = self.root/"runs/013"
        self.cfg = mini()
        self.cfg["variants"] = ["base", "shock"]
        # Toy lists only. These tests never load the real held-out pool.
        self.pools = {name: [[(h, 0, i + 3), (h, -1, i + 4)] for i in range(5)]
                      for h, name in enumerate(("train", "dev", "sealed"), 1)}
        for target, value in (("build", self.pools), ("height_shift", [[(17, 0, i + 10)] for i in range(5)])):
            mock = patch("autocurriculum.batches." + target, return_value=value)
            mock.start()
            self.addCleanup(mock.stop)

    def train(self, limit=None):
        experiment("013", self.cfg, minutes=1, resume=True, root=self.root,
                   verbose=False, max_batches=limit)

    def score(self, limit=None):
        return score_run("013", 1, root=self.root, max_batches=limit, verbose=False)

    def test_lock_before_scoring(self):
        self.train(1)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            lock_run("013", 1, root=self.root)
        with self.assertRaises(FileNotFoundError):
            self.score()
        self.train()
        digest = lock_run("013", 1, root=self.root)
        self.assertEqual(lock_run("013", 1, root=self.root), digest)
        (self.root/"docs/protocol.md").write_text("change", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.score()

    def test_audit_uses_action_log_and_clock(self):
        self.train()
        result = audit("013", 1, root=self.root, verbose=False)
        self.assertEqual(result["total_steps"], 2400)
        self.assertEqual(result["paired_hard_seeds"], 1)
        self.assertEqual(result["jobs"]["shock-uniform-9"]["block"],
                         result["jobs"]["shock-progress-9"]["block"])
        for actions, outcome in [("00", "soft"), ("2", "soft"), ("0", "crash")]:
            with self.assertRaises(ValueError):
                audit_flight((1, 0, 0), actions, outcome)

    def test_only_compute_missing_and_record_actions(self):
        self.train()
        lock_run("013", 1, root=self.root)
        self.assertEqual(self.score(1), 1)
        self.assertFalse((self.folder/"scores.json").exists())
        self.assertEqual(self.score(), 3)
        with patch("autocurriculum.sealed.evaluate", side_effect=AssertionError("rescored")):
            self.assertEqual(self.score(), 0)
        meta, _ = load_manifest(self.folder)
        lock = read_lock(self.folder, meta)
        complete_scores(self.folder, meta, lock)
        for key in meta["jobs"]:
            data = read_score(self.folder, key, lock)
            end = data["curve"][-1]
            self.assertEqual(end["step"], 600)
            self.assertEqual(len(rates(end)), 5)
            if key.startswith("shock"):
                self.assertNotIn("traces", end)
                self.assertNotIn("shift", data)
                continue
            self.assertIn("shift", data)
            for b, group in enumerate(self.pools["sealed"]):
                for i, state in enumerate(group):
                    status = ""
                    for j, command in enumerate(end["traces"][b][i]):
                        self.assertFalse(status)
                        state, _, status = step(state, int(command), HORIZON-j)
                    self.assertTrue(status)
                    self.assertEqual(status == "soft", end["bits"][b][i] == "1")
        (self.folder/"sealed/base-uniform-9.json.gz").write_bytes(b"invalid")
        with self.assertRaisesRegex(ValueError, "changed score"):
            self.score()

    def test_report_rejects_replaced_intervention_even_with_updated_receipt(self):
        self.train()
        audit("013", 1, root=self.root, verbose=False)
        lock_run("013", 1, root=self.root)
        self.score()
        path = self.folder/"raw/shock-progress-9.json.gz"
        receipt = self.folder/"receipts/shock-progress-9.json"
        stamp = read_json(receipt)
        record = read_json(path)
        record["decisions"][0] = None
        stamp["raw"] = write_json(path, record)
        write_json(receipt, stamp)
        with self.assertRaisesRegex(ValueError, "frozen study material"):
            rebuild(self.folder, Budget(1, self.root))
