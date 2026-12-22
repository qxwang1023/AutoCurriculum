"""Independent mechanism experiment, using small temporary records only."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from autocurriculum.codec import ROOT, hash_file, read_json, write_json
from autocurriculum.runtime import Pause
from autocurriculum.matched.analysis import balance
from autocurriculum.matched.plan import fit
from autocurriculum.matched.restore import restore
from autocurriculum.matched.workflow import run
from autocurriculum.multi.engine import train
from autocurriculum.multi.policy_profile import Policy
from autocurriculum.multi.seal import once
from autocurriculum.multi.storage import decode, encode
from autocurriculum.training import learning_digest
from autocurriculum.codec import fingerprint
from autocurriculum.pools import build


class Profile(unittest.TestCase):
    def test_fit_is_equally_weighted_by_student_and_half_open(self):
        first = [(0,0,"00",""),(0,0,"00",""),(4,0,"0000","")]
        second = [(1,0,"0000",""),(2,0,"0000","")]
        actual = fit([first,second],8,4)
        self.assertEqual(actual,[[.5,.5,0,0,0],[0,0,.5,0,.5]])
        with self.assertRaisesRegex(ValueError,"incomplete"):
            fit([first[:-1]],8,4)
        with self.assertRaisesRegex(ValueError,"horizon"):
            fit([],8,4)

    def test_independent_of_student_outcomes(self):
        a,b = [.1,.2,.3,.1,.3],[.7,.1,.1,.05,.05]
        teacher = Policy([1]*5,dict(probabilities=[a,b],stride=3))
        for t in range(6):
            teacher.record_lesson(t%5,1,(1,0,0),"0",t%2)
            self.assertEqual(list(teacher.plan(t,6)[0]),a if t<3 else b)
            self.assertIsNone(teacher.revisit(t%5,None))
        with self.assertRaises(ValueError):
            teacher.plan(6,6)
        for bad in ([1],[.3]*5,[float("nan")]*5):
            with self.assertRaises(ValueError):
                Policy([1]*5,dict(probabilities=[bad],stride=1))

    def test_match_requires_both_rules(self):
        plan = dict(max_B5_gap=.02,max_mean_tv=.04)
        row = [.2]*5
        table = {m:dict(share=row,heat=[row,row]) for m in ("adaptive","matched")}
        self.assertTrue(balance(table,table,plan)["adequate"])
        table["matched"]["share"] = [.17,.2,.2,.2,.23]
        self.assertFalse(balance(table,table,plan)["adequate"])
        table["matched"]["share"] = row
        table["matched"]["heat"] = [row,[.3,.1,.2,.2,.2]]
        self.assertFalse(balance(table,table,plan)["adequate"])

    def test_snapshot_decode_and_reject_corrupt_action_or_digest(self):
        cfg = read_json(ROOT/"configs/multisplit.json")
        cfg.update(methods=dict(adaptive=read_json(ROOT/"configs/design/031.json")["recipe"]),
                   steps=800,stride=40)
        pool = build(17879)["train"]
        raw,_ = train(cfg,pool,"adaptive",789)
        stamp = dict(learning=learning_digest(raw),decisions=fingerprint(raw["decisions"]))
        blob = encode(raw,[],keep=False)
        materialized = restore(decode(blob),stamp,cfg,pool,lambda:None)
        self.assertEqual(len(materialized["snapshots"]),21)
        self.assertEqual(fingerprint(raw),fingerprint(materialized))
        damaged = decode(blob)
        damaged["q_hashes"][10] = "x"
        with self.assertRaisesRegex(ValueError,"step 400"):
            restore(damaged,stamp,cfg,pool,lambda:None)
        altered = decode(blob)
        altered["raw"]["records"][0][2] = "9"
        with self.assertRaisesRegex(ValueError,"thrust"):
            restore(altered,stamp,cfg,pool,lambda:None)

    def test_whole_sequence_lock_reuse_and_interruption(self):
        with TemporaryDirectory(dir=ROOT) as tmp, redirect_stdout(StringIO()):
            root = Path(tmp)
            (root/"docs").mkdir()
            protocol = root/"docs/matched-protocol.md"
            protocol.write_text("independent mechanism fixture",encoding="utf-8")
            reg = read_json(ROOT/"configs/multisplit.json")
            cfg = read_json(ROOT/"configs/matched.json")
            cfg.update(steps=400,stride=100,partitions=2,paired_seeds=1)
            cfg["analysis"].update(resamples=80,positive_splits=2,intervals=[[2,78],[1,79]])
            write_json(root/"configs/multisplit.json",reg)
            write_json(root/"configs/matched.json",cfg)
            source = read_json(ROOT/"configs/design/031.json")["recipe"]
            history = (source,[[.2]*5]*4,dict(historical_steps=400))
            folder = root/"runs/042"
            with patch("autocurriculum.matched.plan.history",return_value=history), \
                 patch("autocurriculum.matched.workflow.once",wraps=once) as scoring:
                meta = run("register",root=root)
                self.assertEqual(run("register",root=root),meta)
                self.assertEqual(len(meta["jobs"]),6)
                self.assertEqual(run("train",root=root,limit=1),1)
                key = meta["jobs"][0]
                receipt = folder/"receipts"/(key+".json")
                signature = hash_file(receipt)
                with self.assertRaisesRegex(ValueError,"resume"):
                    run("train",root=root)
                def crash(_):
                    raise RuntimeError("before commit")
                with self.assertRaisesRegex(RuntimeError,"before commit"):
                    run("train",root=root,resume=True,hook=crash)
                with self.assertRaisesRegex(ValueError,"audit"):
                    run("lock",root=root)
                (root/"STOP_REQUESTED").touch()
                with self.assertRaisesRegex(Pause,"STOP_REQUESTED"):
                    run("train",root=root,resume=True)
                (root/"STOP_REQUESTED").unlink()
                self.assertEqual(run("train",root=root,resume=True),6)
                self.assertEqual(signature,hash_file(receipt))
                self.assertIsNone(run("audit",root=root,limit=1))
                audit = run("audit",root=root)
                self.assertEqual(audit["total_steps"],2400)
                self.assertEqual(audit["frames"],30)
                with self.assertRaisesRegex(ValueError,"locked"):
                    run("score",root=root)
                self.assertEqual(scoring.call_count,0)
                lock = run("lock",root=root)
                self.assertEqual(lock,run("lock",root=root))
                self.assertIsNone(run("score",root=root,limit=1))
                self.assertEqual(scoring.call_count,1)
                scores = run("score",root=root)
                self.assertEqual(scores,run("score",root=root))
                self.assertEqual(scoring.call_count,6)
                stats = run("report",root=root)
                self.assertEqual(stats["hashes"]["lock"],lock)
                self.assertEqual(len(stats["exports"]),6)
                self.assertEqual(scoring.call_count,6)
                protocol.write_text("edited",encoding="utf-8")
                with self.assertRaisesRegex(ValueError,"registered input"):
                    run("score",root=root)
                protocol.write_text("independent mechanism fixture",encoding="utf-8")
                path = folder/"sealed"/(key+".json.gz")
                path.write_bytes(b"!")
                with self.assertRaisesRegex(ValueError,"altered score"):
                    run("score",root=root)
                self.assertEqual(scoring.call_count,6)
