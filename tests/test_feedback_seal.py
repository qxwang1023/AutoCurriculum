"""Exercise the confirmation gate on a separate two-student fixture."""
from contextlib import redirect_stdout
from fractions import Fraction
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from autocurriculum.codec import ROOT, fingerprint, hash_file, read_json, write_json
from autocurriculum.feedback import seal
from autocurriculum.feedback.files import StudyBudget
from autocurriculum.feedback.inference import decision, interval, resampling
from autocurriculum.feedback.learner import PARTIAL
from autocurriculum.feedback.plan import subjects
from autocurriculum.feedback.runner import perform
from autocurriculum.multi.design import batch_key
from autocurriculum.pools import build, height_shift
from tests.test_personalized import settings


class Miniature(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(dir=ROOT)
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.folder = root/"runs/081"
        self.timer = StudyBudget(2, root)
        self.timer.between()
        cfg = settings()
        arms = cfg["arms"]
        arms["legacy"] = dict(mode="clock",fuel=PARTIAL)
        arms["yoked"]["donor"] = "live"
        arms["live"]["rule"] = dict(kind="support",probability=.55,candidates=8,intermediate=True)
        methods = read_json(ROOT/"configs/feedback.json")["methods"]
        for method in ("clock","live","yoked","uniform","cycle"):
            arms[method]["fuel"] = dict(kind="bands",cuts=[1,2,3,6])
        cfg.update(order=methods,splits={"T01":[890,891]},steps=400,stride=100)
        cfg["arms"] = {k:arms[k] for k in methods}
        self.cfg = cfg
        self.meta = {"identity":fingerprint(cfg),"jobs":[batch_key(*j[:3]) for j in subjects(cfg)]}
        self.tasks = build(997)["train"]
        self.hold = [x[:5] for x in build(997)["sealed"]]
        self.high = [x[:4] for x in height_shift()]
        for name, obj in (("config",cfg),("manifest",self.meta),("preflight",{}),("decision",{})):
            write_json(self.folder/(name+".json"),obj)
        self.asked = []
        def lookup(root, data, split, role):
            self.asked.append(role)
            return {"train":self.tasks,"sealed":self.hold,"shift":self.high}[role]
        for p in (patch.object(seal,"pool",lookup),patch.object(seal,"verify_preflight"),
                  redirect_stdout(StringIO())):
            p.__enter__()
            self.addCleanup(p.__exit__,None,None,None)
        self.args = (self.folder,cfg,self.meta,{},self.timer)
        self.key = self.meta["jobs"][0]

    def train(self):
        for job in subjects(self.cfg):
            perform(self.folder,self.cfg,self.meta,job,self.tasks,None,self.timer)

    def lock(self):
        return seal.lock(self.folder,self.cfg,self.meta,self.timer,create=True)

    def test_no_scores_before_audit_and_lock(self):
        with self.assertRaisesRegex(ValueError,"receipts"):
            seal.audit(*self.args)
        self.train()
        with self.assertRaisesRegex(ValueError,"need a lock"):
            seal.score(*self.args)
        self.assertIsNone(seal.audit(*self.args,limit=1))
        self.assertNotIn("sealed",self.asked)
        proof = seal.proof_path(self.folder,self.key)
        before = hash_file(proof),proof.stat().st_mtime_ns
        result = seal.audit(*self.args)
        self.assertEqual((hash_file(proof),proof.stat().st_mtime_ns), before)
        self.assertEqual(result["steps"],14*400)
        self.assertEqual(result["frames"],14*5)
        with self.assertRaisesRegex(ValueError,"need a lock"):
            seal.score(*self.args)
        self.assertEqual(self.lock(),self.lock())
        self.assertNotIn("sealed",self.asked)
        self.assertIsNone(seal.score(*self.args,limit=2))
        result = seal.scored_path(self.folder,self.key)
        before = hash_file(result),result.stat().st_mtime_ns
        self.assertEqual(len(seal.score(*self.args)["files"]),14)
        self.assertEqual((hash_file(result),result.stat().st_mtime_ns),before)
        with patch.object(seal,"evaluate",side_effect=AssertionError("no second scoring")):
            seal.score(*self.args)
        blob = result.read_bytes()
        result.write_bytes(blob[:-1])
        with self.assertRaisesRegex(ValueError,"score hash"):
            seal.score(*self.args)

    def test_reject_modified_proof(self):
        self.train()
        seal.audit(*self.args)
        self.lock()
        proof = seal.proof_path(self.folder,self.key)
        rec = read_json(proof)
        rec["proof"]["steps"] -= 1
        write_json(proof,rec)
        with self.assertRaises(ValueError):
            seal.score(*self.args)
        self.assertNotIn("sealed",self.asked)

    def test_reject_missing_archived_result(self):
        self.train()
        seal.audit(*self.args)
        self.lock()
        seal.score(*self.args)
        result = seal.scored_path(self.folder,self.key)
        self.assertTrue(result.resolve().is_relative_to(self.folder.resolve()))
        result.unlink()
        with self.assertRaisesRegex(ValueError,"missing committed"):
            seal.score(*self.args)


class Inference(unittest.TestCase):
    def test_registered_symmetric_interval_and_strict_sign(self):
        settings = read_json(ROOT/"configs/feedback.json")["analysis"]
        draws = resampling(24,settings)
        values = {i:Fraction(1,35) if i<18 else Fraction(0) for i in range(24)}
        good = interval(values,draws,settings,True)
        self.assertEqual(good["verdict"],"gain")
        self.assertEqual(good["ties"],6)
        self.assertEqual(interval({k:-v for k,v in values.items()},draws,settings,True)["verdict"],"loss")
        values[17] = Fraction(0)
        borderline = interval(values,draws,settings,True)
        self.assertGreater(borderline["adjusted_low"],0)
        self.assertEqual(borderline["verdict"],"unresolved")

    def test_gate_can_block_a_positive_interval(self):
        def outcome():
            return {k:dict(verdict="gain") for k in ("end","auc","strict")}
        groups = {k:outcome() for k in ("live-yoked","live-clock","clock-legacy","legacy-clock")}
        checks = {k:dict(adequate=True) for k in ("yoked","clock")}
        self.assertEqual(decision(groups,checks)["feedback"],"gain")
        groups["live-yoked"]["end"]["verdict"]="unresolved"
        self.assertEqual(decision(groups,checks)["feedback"],"unresolved")
        checks["clock"]["adequate"]=False
        self.assertEqual(decision(groups,checks)["feedback"],"unmatched")
        self.assertEqual(decision(groups,checks)["clock-legacy"],"gain")
