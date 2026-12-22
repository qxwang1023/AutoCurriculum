"""End-to-end lock, audit and interruption tests on independent tiny fixtures."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from autocurriculum.codec import ROOT, hash_file, read_json, write_json
from autocurriculum.multi import seal
from autocurriculum.multi.audit import audit, inspect
from autocurriculum.multi.design import batch_key, jobs, load_pool, load_run, study
from autocurriculum.multi.development import summarize
from autocurriculum.multi.runner import experiment, load_batch
from autocurriculum.multi.selection import decide
from autocurriculum.multi.inference import analyze
from autocurriculum.multi.tables import collect, verify_trace
from autocurriculum.multi.report import build as rebuild
from autocurriculum.runtime import Budget
from tools.assignments import freeze


class ClosedStudy(unittest.TestCase):
    def test_roundtrip_lock_and_restart(self):
        with TemporaryDirectory(dir=ROOT) as tmp, redirect_stdout(StringIO()):
            root = Path(tmp)
            (root/"docs").mkdir()
            (root/"docs/multisplit-protocol.md").write_text("test fixture",encoding="utf-8")
            cfg = read_json(ROOT/"configs/multisplit.json")
            cfg.update(generator=13904255,steps=160,stride=80)
            for g in cfg["blocks"]:
                g.update(splits=2 if g["prefix"]=="S" else 1,pairs=1)
            cfg["candidates"]["shortlist"] = 1
            cfg["confirmation"].update(resamples=80,intervals=[[2,78],[0,79]],positive_splits=2)
            write_json(root/"configs/multisplit.json",cfg)
            write_json(root/"configs/design/016.json",read_json(ROOT/"configs/design/016.json"))
            freeze(root)
            for number in ("015","016","040"):
                if number=="040":
                    decide("shortlist",root=root)
                experiment(number,root=root,resume=True)
                summarize(number,root=root)
            with self.assertRaisesRegex(ValueError,"no new design"):
                experiment("017",root=root)
            decide("choose",root=root)
            folder,run,meta = load_run("041",root)
            self.assertFalse((folder/"batches").exists())
            preflight = folder/"preflight.json"
            saved = preflight.read_bytes()
            preflight.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError,"plan changed"):
                experiment("041",root=root,resume=True)
            preflight.write_bytes(saved)
            self.assertEqual(experiment("041",root=root,resume=True),14)
            with self.assertRaisesRegex(ValueError,"closed"):
                summarize("041",root=root)
            with self.assertRaisesRegex(ValueError,"locked"):
                seal.score("041",root=root)
            with self.assertRaisesRegex(ValueError,"only the registered"):
                seal.lock("040",root=root)
            self.assertIsNone(audit("041",root=root,max_batches=1))
            self.assertFalse((folder/"audit.json").exists())
            self.assertFalse((folder/"sealed").exists())
            checked = audit("041",root=root)
            self.assertEqual(checked["total_steps"],14*160)
            first = next(jobs(run))
            key = batch_key(*first)
            _,assignment = study(root)
            info,_ = load_batch(folder,meta,key,restore=True)
            pool = load_pool(root,assignment,first[0],"train")
            info["raw"]["records"][0][1] = -1
            with self.assertRaisesRegex(ValueError,"within-bucket"):
                inspect(info,run,first,pool,lambda:None)
            proof = folder/"checks"/(key+".json")
            prior = proof.read_bytes()
            proof.write_bytes(prior+b" ")
            with self.assertRaisesRegex(ValueError,"receipt or proof"):
                seal.lock("041",root=root)
            proof.write_bytes(prior)
            digest = seal.lock("041",root=root)
            self.assertEqual(digest,hash_file(folder/"lock.json"))
            self.assertEqual(seal.lock("041",root=root),digest)
            with patch.object(seal,"once",wraps=seal.once) as calls:
                self.assertIsNone(seal.score("041",root=root,max_batches=2))
                self.assertEqual(calls.call_count,2)
                entries = seal.score("041",root=root)
                self.assertEqual(calls.call_count,14)
                self.assertEqual(seal.score("041",root=root),entries)
                self.assertEqual(calls.call_count,14)
                row = seal.saved(folder,key,digest,entries["files"][key])
                self.assertEqual(len(row["curve"]),3)
                self.assertEqual(len(row["examples"][0]),8)
                self.assertEqual(len(row["shift"]["bits"]),5)
                timer = Budget(1,root)
                students,failures,replay,proof = collect(root,folder,run,meta,assignment,digest,timer)
                self.assertEqual(proof["held_end"],14*355)
                self.assertEqual(proof["shift_end"],14*415)
                self.assertEqual(proof["replay_paths"],14*3*8)
                self.assertEqual(len(replay["S01"]["starts"]),8)
                self.assertEqual(len(students["adaptive"]),2)
                self.assertEqual(set(failures),set(run["order"]))
                data = analyze(students,run,cfg["confirmation"],timer.between)
                self.assertEqual(data["table"]["adaptive"]["n"],2)
                self.assertEqual(data["comparisons"]["adaptive-uniform"]["end"]["n"],2)
                b5 = data["bucket_effects"]["adaptive-uniform"]["end"][4]
                self.assertEqual(b5["splits"],data["comparisons"]["adaptive-uniform"]["b5"]["splits"])
                self.assertAlmostEqual(b5["mean"],data["comparisons"]["adaptive-uniform"]["b5"]["mean"])
                self.assertEqual(set(data["comparisons"]),set(data["bucket_effects"]))
                payload = rebuild("041",root=root)
                self.assertEqual(payload["comparisons"],data["comparisons"])
                self.assertEqual(payload["hashes"]["lock"],digest)
                self.assertEqual(len(payload["exports"]),8)
                self.assertIn("split_origins.csv", payload["exports"])
                self.assertEqual(len(payload["origins"]["cells"]), 1782)
                self.assertEqual(sum(i*n for i, n in enumerate(payload["origins"]["appearances"])), 710)
                self.assertEqual(payload["origins"]["denominator"], 4)
                self.assertEqual(len(payload["misses"]),sum(failures[m]["count"] for m in payload["initial_q"]))
                for group in payload["interaction_shares"].values():
                    self.assertAlmostEqual(sum(group["share"]),1)
                    self.assertEqual(len(group["heat"]),2)
                html=(root/"report/multisplit.html").read_text(encoding="utf-8")
                self.assertIn('type="application/json"',html)
                self.assertNotIn("@@",html)
                self.assertNotIn('src="http',html)
                self.assertIn('id="A-shell"',html)
                self.assertIn('id="B-shell"',html)
                for filename,h in payload["exports"].items():
                    self.assertEqual(hash_file(root/"report"/filename),h)
                self.assertEqual(calls.call_count,14)
                seal.result_file(folder,key).unlink()
                with self.assertRaisesRegex(ValueError,"missing or altered"):
                    seal.score("041",root=root)
                self.assertEqual(calls.call_count,14)

    def test_trace_fuel_and_first_touch(self):
        self.assertEqual(verify_trace((1,0,0),"0","1"),"soft")
        self.assertEqual(verify_trace((1,-1,0),"0","0"),"crash")
        with self.assertRaisesRegex(ValueError,"overdrawn"):
            verify_trace((1,-2,0),"2","1")
        with self.assertRaisesRegex(ValueError,"extra flight"):
            verify_trace((1,0,0),"00","1")
        with self.assertRaisesRegex(ValueError,"disagrees"):
            verify_trace((1,0,0),"0","0")

    def test_preselected_replay_indices(self):
        ranks = seal.replay_ranks((107,89,71,53,35))
        self.assertEqual(ranks[:2],[(0,53),(2,35)])
        self.assertEqual([i for b,i in ranks if b==4],[0,6,13,20,27,34])
