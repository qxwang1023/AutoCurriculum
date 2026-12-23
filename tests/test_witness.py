"""Replay tests use tiny generated histories and deliberately altered copies."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from autocurriculum.codec import fingerprint
from autocurriculum.feedback.engine import train
from autocurriculum.feedback.restore import materialize
from autocurriculum.feedback.witness import inspect
from autocurriculum.multi.storage import encode, decode
from autocurriculum.pools import build
from autocurriculum.training import learning_digest
from tests.test_personalized import settings


class Audit(unittest.TestCase):
    def setUp(self):
        self.tasks = build(83238)["train"]
        self.cfg = settings()
        self.cfg["arms"]["live"]["fuel"] = {"kind":"bands","cuts":[1,2,3,6]}
        self.cfg["arms"]["live"]["rule"] = dict(kind="actions",candidates=4,
                                                  probability=.65, intermediate=True)
        self.job = ("tiny",971,"live",616,616)

    def compressed(self, method="live", tape=None):
        self.job = ("tiny",971,method,616,616)
        raw,_ = train(self.cfg,self.tasks,method,971,616,lambda:None,tape=tape)
        info = decode(encode(raw,None,False))
        stamp = dict(learning=learning_digest(raw),decisions=fingerprint(raw["decisions"]),
                     steps=self.cfg["steps"],extra_steps=0,draws=len(raw["records"]),
                     tape=fingerprint(tape) if tape else None)
        return info,stamp

    def test_decode_without_training_or_new_actions(self):
        info, stamp = self.compressed()
        with patch("autocurriculum.world.step",side_effect=AssertionError("decode only")), \
                patch("autocurriculum.training.stream",side_effect=AssertionError("no sampling")):
            recovered = materialize(self.cfg,self.tasks,info,stamp,lambda:None)
        self.assertEqual(learning_digest(recovered), stamp["learning"])

    def test_inspect_arms_and_evidence(self):
        for mode in ("clock","cycle","reference","uniform","live","yoked"):
            with self.subTest(mode=mode):
                tape = [[0,3],[4,9]] if mode=="yoked" else None
                info,stamp = self.compressed(mode,tape)
                result = inspect(self.cfg,self.job,info,stamp,self.tasks,tape,lambda:None)
                self.assertEqual(result["frames"],7)
                self.assertEqual(result["counts"]["draws"],stamp["draws"])
                if mode=="live":
                    self.assertGreater(result["counts"]["actions"],0)
                    self.assertIsNone(result["evidence"][0])

    def test_reject_edited_history_and_decisions(self):
        info, stamp = self.compressed()
        for mutate in ("actions","end","step","table","evidence","seed","index"):
            with self.subTest(mutate=mutate):
                obj = deepcopy(info)
                fields = obj["raw"]
                first = fields["records"][0]
                if mutate == "actions":
                    first[2] = "3" + first[2][1:]
                elif mutate == "end":
                    first[-1] = "soft" if first[-1] != "soft" else "crash"
                elif mutate == "step":
                    fields["snapshots"][0]["step"] = 1
                elif mutate == "table":
                    obj["q_hashes"][-1] = "0000"
                elif mutate == "seed":
                    fields["seed"] = 72
                elif mutate == "index":
                    first[1] += 1
                else:
                    fields["decisions"][1][0] += 1
                with self.assertRaises(ValueError):
                    inspect(self.cfg,self.job,obj,stamp,self.tasks,None,lambda:None)

    def test_reject_wrong_donor(self):
        tape = [[3,25],[1,4]]
        info, stamp = self.compressed("yoked",tape)
        bad = tape[::-1]
        with self.assertRaisesRegex(ValueError,"provenance"):
            inspect(self.cfg,self.job,info,stamp,self.tasks,bad,lambda:None)
        with self.assertRaisesRegex(ValueError,"wrong start"):
            inspect(self.cfg,self.job,info,{**stamp,"tape":fingerprint(bad)},self.tasks,bad,lambda:None)
