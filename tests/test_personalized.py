"""Small independent checks of the student, exposure and registration contracts."""
from fractions import Fraction
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from copy import deepcopy

from autocurriculum.codec import ROOT, read_json
from autocurriculum.feedback.assign import assignments
from autocurriculum.feedback.classroom import Classroom, tape_item
from autocurriculum.feedback.engine import train
from autocurriculum.feedback.files import RAW_LIMIT, StudyBudget, store
from autocurriculum.feedback.learner import Learner, PARTIAL, classifier
from autocurriculum.feedback.measure import evaluate, exact, mistake
from autocurriculum.feedback.metrics import balance, paired_values, peer_match
from autocurriculum.feedback.plan import subjects
from autocurriculum.feedback.select import order
from autocurriculum.multi.engine import train as old_train
from autocurriculum.pools import build
from autocurriculum.runtime import Pause
from autocurriculum.student import encode


def settings():
    source = read_json(ROOT / "configs/multisplit.json")
    recipe = read_json(ROOT / "configs/design/031.json")["recipe"]
    return dict(steps=1200, stride=200, target=source["target"], student=source["student"],
                baselines=source["teacher"], teacher=source["teacher"], reference=recipe,
                random_floor=.1, profile=[[.2]*5, [.1,.1,.2,.2,.4]],
                arms={mode: dict(mode=mode, fuel=PARTIAL) for mode in (
                    "clock","cycle","uniform","live","yoked","fixed","rolling","progress","reference")})


class Mechanics(unittest.TestCase):
    def setUp(self):
        self.cfg = settings()
        self.cfg["arms"]["live"]["rule"] = dict(kind="retry", probability=.55)
        self.pools = build(98569)
        self.tasks = self.pools["train"]

    def train(self, method, seed=31, **kwargs):
        return train(self.cfg, self.tasks, method, seed, 31, lambda: None, **kwargs)[0]

    def test_masks_and_partial_encoding(self):
        group = classifier(PARTIAL)
        for v in range(-8, 7):
            for f in range(25):
                self.assertEqual(group(1, v, f), encode((1,v,f),"partial")[2])
        for cuts in ([2,3], [1,2,4,4], [1,2,26], [1,2,True], [1,2,2]):
            with self.assertRaises(ValueError):
                classifier(dict(kind="bands",cuts=cuts))
        with self.assertRaises(ValueError):
            classifier(dict(kind="../escape"))

    def test_motion_groups_use_only_visible_state(self):
        for spec in (dict(kind="height",scale=2),dict(kind="motion",height=3,speed=1),
                     dict(kind="reserve",cuts=[5]),dict(kind="braking",cut=6,reserve=4)):
            group = classifier(spec)
            for h in (1,6,16,40):
                for v in (-7,-1,0,2):
                    for f in range(25):
                        value = group(h,v,f)
                        self.assertIn(value, [f] if f < 3 else [3,4])

    def test_terminal_and_censored_updates(self):
        p = dict(alpha=.5, gamma=.9)
        learner = Learner(p, PARTIAL)
        learner.q[1,0,1] = [.2, .8, 99.]
        learner.update((2,0,2), 1, 0, (1,0,1), False)
        self.assertAlmostEqual(learner.q[2,0,2][1], .36)
        learner.update((2,0,2), 0, -1, (1,0,1), True)
        self.assertEqual(learner.q[2,0,2][0], -.5)

    def test_old_actions_updates_and_clock(self):
        cfg = self.cfg
        cfg["methods"] = dict(clock=dict(family="profile", stride=600, probabilities=cfg["profile"]),
                              reference=cfg["reference"])
        for mode in ("fixed", "rolling", "progress", "reference", "uniform", "clock"):
            with self.subTest(mode=mode):
                cfg["methods"].setdefault(mode,{})
                old, _ = old_train(cfg, self.tasks, mode, 31)
                new = self.train(mode)
                self.assertEqual(new["records"], old["records"])
                self.assertEqual(new["snapshots"], old["snapshots"])

    def test_peer_recipient_observes_no_feedback(self):
        donor = self.train("live")
        tape = [r[:2] for r in donor["records"]]
        with patch.object(Classroom,"observe",side_effect=AssertionError("outcome leakage")):
            recipient = self.train("yoked", seed=41, tape=tape)
        indices = [r[:2] for r in recipient["records"]]
        check = peer_match(tape, indices)
        self.assertGreater(check["overlap"], .6)
        replay = self.train("yoked", seed=41, schedule=indices)
        for name in ("records", "snapshots"):
            self.assertEqual(recipient[name], replay[name])

    def test_yoked_tail_and_order(self):
        tape = [[0,i] for i in range(270)]
        self.assertEqual(tape_item(tape,270), [0,14])
        self.assertEqual(tape_item(tape,526), [0,14])
        self.assertEqual(peer_match(tape, tape[:130])["unused"], 140)
        self.assertEqual(peer_match(tape, tape+tape[14:16])["padded"], 2)
        with self.assertRaises(ValueError):
            peer_match(tape, list(reversed(tape)))
        with self.assertRaises(ValueError):
            tape_item([], 0)

    def test_no_solver_and_no_probe_in_training(self):
        with patch("autocurriculum.pools.minimum_fuel",side_effect=AssertionError("no oracle")), \
                patch("autocurriculum.evaluation.score",side_effect=AssertionError("no probe")):
            raw = self.train("live")
        alt = build(98570)["dev"]
        evaluate(self.cfg,raw,alt,lambda: None)
        self.assertEqual(raw, self.train("live"))
        self.assertEqual(sum(len(row[2]) for row in raw["records"]),1200)

    def test_cycle_visits_every_task(self):
        self.cfg["profile"] = [[1.,0.,0.,0.,0.]]
        classroom = Classroom(self.cfg, self.cfg["arms"]["cycle"], (4,3,2,1,5), 11)
        for round_id in range(3):
            self.assertEqual({classroom.draw(round_id)[2] for _ in range(4)},set(range(4)))

    def test_fixed_proposal_advances_and_gate(self):
        sizes = list(map(len,self.tasks))
        a = Classroom(self.cfg, self.cfg["arms"]["live"], sizes, 10)
        b = Classroom(self.cfg, self.cfg["arms"]["clock"], sizes, 10)
        for i in range(100):
            decision = a.draw(i*10)
            expected = b.draw(i*10)
            self.assertEqual([decision[1],decision[5][1]],expected[1:3])
            a.observe(decision[1],decision[2],(1,0,1),"1",0,False,i*10)
        self.cfg["arms"]["live"]["rule"]["probability"] = .91
        with self.assertRaises(ValueError):
            Classroom(self.cfg, self.cfg["arms"]["live"], sizes, 12)

    def test_miss_taxonomy_and_denominator(self):
        learner = Learner(self.cfg["student"],PARTIAL)
        start = (1,-2,2)
        for row, expected in ((None,"unvisited"), ([0.,0.,0.],"tie"), ([.5,0.,0.],"strict")):
            if row is not None:
                learner.q[learner.key(start)] = row
            self.assertEqual(mistake(learner, start,"0")["kind"], expected)
        values = exact(dict(curve=[dict(bits=["0"]*5),dict(bits=["01","1","1","1","1"])],
                            errors=[dict(kind="strict",b=0)]))
        self.assertEqual(values["strict"],Fraction(1,10))
        self.assertEqual(values["auc"],Fraction(9,20))

    def test_real_budget_cutoff(self):
        self.cfg.update(steps=1,stride=1)
        self.tasks = [[(16,0,16)] for _ in range(5)]
        with patch.object(Classroom, "observe", side_effect=AssertionError("censored")):
            rec = self.train("live")
        self.assertEqual(rec["records"][0][-1],"")
        self.assertEqual(rec["snapshots"][-1]["step"],1)


class Protocol(unittest.TestCase):
    def test_archived_accounting_only_credits_existing_inventory(self):
        from autocurriculum.runtime import incremental_bytes
        from autocurriculum.codec import write_json, hash_file
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            root = Path(folder)
            item = root / "runs/013/foo"
            item.parent.mkdir(parents=True)
            item.write_bytes(b"1234")
            (item.parent / "new").write_bytes(b"5")
            inventory = root / "versions/013/manifest.json"
            write_json(inventory, {"records":{"runs/013/foo":"a"}})
            self.assertEqual(incremental_bytes(root), 5)
            with patch("autocurriculum.runtime.ARCHIVE_013", hash_file(inventory)), \
                    patch("autocurriculum.runtime.ARCHIVED_BYTES", 3):
                self.assertEqual(incremental_bytes(root), 2)

    def test_042_reader_rejects_changed_scientific_bindings(self):
        from autocurriculum.matched.plan import archived_plan
        folder = ROOT/"runs/042"
        if not (folder/"scores.json").is_file():
            self.skipTest("published 042 runs absent")
        spec = read_json(folder/"manifest.json")
        if archived_plan(folder, spec) is None:
            self.skipTest("reproduced run has its own provenance")
        for k in ("multi","teachers","files"):
            changed = deepcopy(spec)
            changed["source"][k]["extra"] = "test"
            with self.assertRaisesRegex(ValueError, "scientific modules"):
                archived_plan(folder, changed)
        with self.assertRaises(ValueError):
            archived_plan(folder, {**spec, "config":"changed"})

    def test_assignment_roles_and_dyads(self):
        plan = read_json(ROOT/"configs/feedback.json")
        draws = list(assignments(plan))
        self.assertEqual(len(draws),38)
        self.assertEqual(len({i for _,s,ss in draws for i in [s,*ss]}),324)
        cfg = dict(splits={name:ss for name,_,ss in draws if name.startswith("T")}, order=plan["methods"])
        jobs = list(subjects(cfg))
        self.assertEqual(len(jobs),24*8*7)
        self.assertTrue(all((s,p,m,a,t) in jobs for s,t,m,a,p in jobs))
        self.assertEqual(len({a for _,_,_,a,_ in jobs}),96)

    def test_balance_uses_individual_origins_and_both_types_of_exposure(self):
        limits = read_json(ROOT/"configs/feedback.json")["match"]
        sub = [.2]*5
        a = dict(draw_windows=[sub],step_windows=[sub],draw_share=sub,step_share=sub,n=1)
        exact_match = peer_match([[3,1]],[[3,1]])
        self.assertTrue(balance(a,a,limits,[exact_match])["adequate"])
        for field in ("draw_share","step_share","step_windows","draw_windows"):
            other = [0,.4,.2,.2,.2]
            b = {**a,field:other if field.endswith("share") else [other]}
            self.assertFalse(balance(a,b,limits)["adequate"])
        for flag in ({"overlap":.96},{"task_tv":.031}):
            self.assertFalse(balance(a,a,limits,[{**exact_match,**flag}])["adequate"])

    def test_paired_exact_tie_and_precedence(self):
        r = dict(split="E01",seed=1,exact=dict(end=Fraction(1,3)),end=.333)
        self.assertEqual(paired_values([r],[{**r,"end":.34}],"end")[0]["E01"],0)
        with self.assertRaises(ValueError):
            paired_values([r,r],[r],"end")
        choices=[dict(id="062",adequate=True,exact_score="1/3"),
                 dict(id="063",adequate=False,exact_score="1/2"),
                 dict(id="061",adequate=True,exact_score="1/3")]
        self.assertEqual([s["id"] for s in order(choices)],["061","062","063"])

    def test_storage_stop_and_integrity(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            root = Path(folder)
            timer = StudyBudget(1,root)
            timer.between()
            dst = root/"runs/046/result.json"
            store(dst,{"a":1},timer)
            with self.assertRaises(ValueError):
                store(dst,{"a":2},timer)
            with self.assertRaises(Pause):
                timer.reserve(RAW_LIMIT)
            (root/"STOP_REQUESTED").touch()
            with self.assertRaises(Pause):
                timer.between()
            self.assertTrue((root/"STOP_REQUESTED").exists())
