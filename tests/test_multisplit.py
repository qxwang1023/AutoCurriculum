from copy import deepcopy
import gzip
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import unittest

from autocurriculum.codec import ROOT, canonical, read_json, write_json
from autocurriculum.evaluation import evaluate
from autocurriculum.pools import build
from autocurriculum.runtime import Pause
from autocurriculum.training import train as prior_train
from autocurriculum.multi import storage
from autocurriculum.multi.design import plan
from autocurriculum.multi.engine import train
from autocurriculum.multi.runner import experiment, export_schedule, replay_schedule
from tools.assignments import assignments, freeze


class SimulatedStudy(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory(dir=ROOT)
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        (self.root/"docs").mkdir()
        (self.root/"docs/multisplit-protocol.md").write_text("fixture",encoding="utf-8")
        cfg=read_json(ROOT/"configs/multisplit.json")
        cfg["blocks"]=[{"prefix":"D","name":"development","splits":1,"pairs":2}]
        cfg["pilot"].update(steps=400,stride=100,seeds=[7])
        write_json(self.root/"configs/multisplit.json",cfg)
        from contextlib import redirect_stdout
        from io import StringIO
        with redirect_stdout(StringIO()):
            self.registration=freeze(self.root)

    def launch(self, **kwargs):
        return experiment("014",minutes=1,resume=True,root=self.root,verbose=False,**kwargs)

    def test_input_change_refused(self):
        target=self.root/"runs/013/inputs/D01/train.json"
        target.write_bytes(b"[]")
        with self.assertRaisesRegex(ValueError,"damaged input"):
            self.launch()

    def test_pilot_ignores_sealed_file_and_replays(self):
        (self.root/"runs/013/inputs/D01/sealed.json").write_bytes(b"not a readable pool")
        self.assertEqual(self.launch(),5)
        path=self.root/"sample.json"
        self.assertGreater(export_schedule("014","D01-7-progress",path,root=self.root),0)
        self.assertEqual(len(replay_schedule("014",path,root=self.root)),64)
        corrupted=read_json(path)
        corrupted["lessons"].pop()
        write_json(path,corrupted)
        with self.assertRaisesRegex(ValueError,"altered"):
            replay_schedule("014",path,root=self.root)

    def test_stop_reuse_and_corruption_detection(self):
        stop=self.root/"STOP_REQUESTED"
        with self.assertRaisesRegex(Pause,"STOP_REQUESTED"):
            self.launch(hook=lambda key:stop.touch())
        self.assertTrue(stop.exists())
        folder=self.root/"runs/014"
        first=next((folder/"receipts").glob("*.json"))
        old=first.read_bytes()
        stop.unlink()
        self.assertEqual(self.launch(),5)
        self.assertEqual(old,first.read_bytes())
        next((folder/"batches").glob("*.bin.gz")).write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError,"corrupt"):
            self.launch()

    def test_pilot_matches_prior_students(self):
        cfg=plan("014",self.root)
        pool=build(19)["train"]
        for m in cfg["order"]:
            raw,_=train(cfg,pool,m,11)
            old=deepcopy(cfg)
            old["shock"]={}
            old["student"]["encoding"]="width3" if m=="original" else "partial"
            baseline="uniform" if m=="original" else m
            expected,_=prior_train(old,pool,baseline,11)
            expected["method"]=m
            self.assertEqual(canonical(raw),canonical(expected),m)

    def test_q_checkpoints_equal_and_dev_only_digests(self):
        cfg=plan("014",self.root)
        pool=build(222)
        raw,_=train(cfg,pool["train"],"progress",202)
        dev=evaluate(raw,pool["dev"])
        packed=storage.encode(raw,dev)
        self.assertEqual(packed,storage.encode(raw,dev))
        decoded=storage.decode(packed)
        self.assertEqual(canonical(decoded["raw"]),canonical(raw))
        small=storage.decode(storage.encode(raw,dev,keep=False))
        self.assertNotIn("q",small["raw"]["snapshots"][0])
        self.assertEqual(small["dev"],dev)
        self.assertEqual(small["q_hashes"],decoded["q_hashes"])
        altered=bytearray(gzip.decompress(packed))
        altered[-1]^=1
        with self.assertRaises(ValueError):
            storage.decode(gzip.compress(altered))


class FormatAndPartitions(unittest.TestCase):
    def test_registered_cardinality(self):
        cfg=read_json(ROOT/"configs/multisplit.json")
        splits=list(assignments(cfg))
        self.assertEqual(len(splits),24)
        keys={seed for _,p,ss in splits for seed in [p,*ss]}
        self.assertEqual(len(keys),200)
        self.assertEqual(sum(len(ss) for name,_,ss in splits if name.startswith("S")),128)
        self.assertNotIn(36209,keys)

    def test_lessons_all_lengths_and_paddings(self):
        rng=Random(42)
        for n in range(1,50):
            records=[[i%5,i,"".join(rng.choices("012",k=i%24+1)),storage.LABELS[i%5]] for i in range(n)]
            steps=sum(len(row[2]) for row in records)
            data=storage.pack_lessons(records,steps)
            self.assertEqual(storage.unpack_lessons(data,n,steps),records)
            with self.assertRaises(ValueError):
                storage.unpack_lessons(data[:-1],n,steps)

    def test_allocation_time_and_zero_replacement(self):
        frames=[dict(q=[]),dict(q=[[5,-4,1,1.,-0.,0.]]),
                dict(q=[[1,1,0,0.,0.,0.],[5,-4,1,0.,.1,.2]])]
        encoded=storage.pack_frames(frames)
        decoded=[{}, {}, {}]
        storage.unpack_frames(encoded,decoded)
        self.assertEqual(canonical(decoded),canonical(frames))
        with self.assertRaises(ValueError):
            storage.unpack_frames(encoded+b"x",[{}, {}, {}])
