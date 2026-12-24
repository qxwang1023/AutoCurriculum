"""No historical data changes and no test-pool inputs in the new training pipeline."""
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from autocurriculum.adapt.design import configure, stage
from autocurriculum.adapt.registration import roster, load_pool, BLOCKS, settings
from autocurriculum.adapt.resources import SeriesBudget, RAW_LIMIT, SINCE_013
from autocurriculum.adapt.selection import compare, rank, fuel
from autocurriculum.adapt.transcript import accumulate
from autocurriculum.codec import ROOT, canonical, read_json
from autocurriculum.feedback.files import store
from autocurriculum.runtime import Pause, LIMIT_BYTES


class DesignTests(TestCase):
    def test_roster_and_disjoint_generation(self):
        plan = read_json(ROOT / "configs/adapt.json")
        registered = list(roster(plan))
        self.assertEqual(len(registered), 58)
        self.assertEqual([registered[i][0] for i in (0, 5, 6, 14, 22, 57)],
                         ["LD01", "LD06", "LF01", "LT01", "LH01", "LH36"])
        self.assertEqual(sum(len(g) for _, _, g in registered), 1328)
        all_ids = [i for _, seed, group in registered for i in [seed, *group]]
        self.assertEqual(len(set(all_ids)), 1386)
        self.assertTrue(all(3100000000 <= i < 4100000000 for i in all_ids))
        changed = dict(plan, blocks=dict(BLOCKS, LT=[8, 7]))
        with self.assertRaises(ValueError):
            list(roster(changed))
        self.assertEqual(36 * 32 * len(plan["methods"]) * plan["budget"], 322560000)
        self.assertEqual(len(plan["primary"]), 12)
        self.assertEqual(plan["analysis"]["positive_splits"], 27)
        self.assertEqual(plan["analysis"]["intervals"][1], [100, 47900])

    def test_frozen_reference(self):
        if not (ROOT/"runs/123/config.json").exists():
            self.skipTest("requires shared historical records")
        plan, data = settings(ROOT)
        self.assertEqual(data["binding"]["fuel"]["id"], "089")
        self.assertEqual(data["binding"]["rule"]["id"], "106")
        self.assertEqual(stage("1001", plan), ("LD", "baseline"))
        self.assertEqual(stage("1040", plan), ("LF", "fuel"))
        self.assertEqual(stage("1041", plan), ("LT", "teacher"))
        self.assertEqual(stage("1042", plan), ("LH", "confirmation"))
        for n in ("1000", "103", "../9", "1043", "１０２０", "foo"):
            with self.assertRaises(ValueError):
                stage(n, plan)

    def test_forbidden_pools(self):
        data = dict(splits={s+"01": {} for s in BLOCKS})
        for block in ("LD", "LF", "LT"):
            for kind in ("sealed", "shift"):
                with self.assertRaisesRegex(ValueError, "role"):
                    load_pool(ROOT, data, block+"01", kind)
        with self.assertRaisesRegex(ValueError, "role"):
            load_pool(ROOT, data, "LH01", "dev")
        with self.assertRaisesRegex(ValueError, "unknown"):
            load_pool(ROOT, data, "../private", "train")

    def test_known_schedule_and_disjoint_students(self):
        if not (ROOT/"runs/1000/manifest.json").exists():
            self.skipTest("register first")
        cfg, _, _ = configure(ROOT, "1001")
        self.assertEqual(cfg["order"], ["clock", "bridge", "donor"])
        self.assertEqual(cfg["arms"]["donor"]["donor"], "bridge")
        self.assertEqual({canonical(r["fuel"]) for r in cfg["arms"].values()},
                         {canonical(cfg["arms"]["clock"]["fuel"])})
        self.assertTrue(all(s.startswith("LD") for s in cfg["splits"]))
        self.assertEqual(len(cfg["profile"][0]), 5)

    def test_no_solver_or_eval_import_in_training(self):
        import ast
        base = ROOT / "autocurriculum/adapt"
        for path in [base/"transcript.py", base/"batches.py", *base.glob("audit_*.py")]:
            tree = ast.parse(path.read_text(encoding="utf8"))
            names = {x.id for x in ast.walk(tree) if isinstance(x, ast.Name)}
            self.assertFalse(names & {"minimum_fuel", "diagnose_path", "evaluate", "load_pool"})
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    self.assertNotIn(node.module, ("pools", "evaluation", "registration"))


class RankingTests(TestCase):
    def test_exact_and_worst_two(self):
        rows = {s: dict(auc=Fraction(1, 10), end=Fraction(x, 10))
                for s, x in zip("abcdef", (1, 2, 4, 5, 6, 9))}
        other = {s: dict(auc=Fraction(1, 10), end=Fraction(1, 10)) for s in rows}
        result = compare(rows, other)
        self.assertEqual(Fraction(result["score"]), Fraction(43, 200))
        self.assertAlmostEqual(result["worst_two"], .05)
        with self.assertRaises(ValueError):
            compare(rows, dict(list(other.items())[1:]))

    def test_order_and_ties(self):
        entries = [dict(id=n, score=s, matched=m) for n, s, m in (
            ("1003", "1/3", True), ("1001", "8/9", False), ("1002", "1/3", True),
            ("1004", "3333333333333333334/10000000000000000000", True))]
        self.assertEqual([v["id"] for v in rank(entries)], ["1004", "1002", "1003", "1001"])
        with self.assertRaises(ValueError):
            rank(entries+entries)
        with self.assertRaises(ValueError):
            rank([])

    def test_fuel_formula(self):
        record = dict(panel="LF", fractions=dict(cut=dict(
            a=dict(auc="4/5", end="3/4", strict="1/10"),
            b=dict(auc="1", end="3/4", strict="1/5"))))
        self.assertEqual(Fraction(fuel(record)["score"]), Fraction(33, 40))
        with self.assertRaisesRegex(ValueError, "fuel"):
            fuel(dict(record, panel="LH"))

    def test_completed_flight_counts(self):
        counts = {}
        trace = [(10, -2, 6, 2, False), (9, -1, 4, 1, True), (8, -1, 3, 0, False)]
        accumulate(counts, trace, 1)
        self.assertEqual(counts[10, -2, 6][8:], [1, 1, 0, 0])
        self.assertEqual(counts[9, -1, 4][4:8], [1, 1, 1, 1])
        self.assertNotIn((8, -1, 3), counts)
        accumulate(counts, [trace[0]], 0)
        self.assertEqual(counts[10, -2, 6][8:], [2, 1, 1, 0])


class BudgetTests(TestCase):
    def setUp(self):
        (ROOT/".work").mkdir(exist_ok=True)
        tmp = TemporaryDirectory(dir=ROOT/".work")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_scope_stop_and_no_overflow(self):
        self.assertLess(SINCE_013+RAW_LIMIT, LIMIT_BYTES)
        for f in ("123", "1000/LD01", "1017"):
            folder = self.root/"runs"/f
            folder.mkdir(parents=True)
            (folder/"file").write_bytes(b"abc")
        timer = SeriesBudget(1, self.root)
        timer.between()
        self.assertEqual(timer.used_bytes, 6)
        file = folder/".part.tmp"
        timer.used_bytes = RAW_LIMIT-1
        with self.assertRaisesRegex(Pause, "storage"):
            store(file, b"large", timer)
        self.assertFalse(file.exists())
        timer.used_bytes = RAW_LIMIT-2
        store(file, b"ab", timer)
        self.assertEqual(file.read_bytes(), b"ab")
        with self.assertRaises(Pause):
            timer.between()
        stop = self.root/"STOP_REQUESTED"
        stop.touch()
        with self.assertRaisesRegex(Pause, "STOP_REQUESTED"):
            SeriesBudget(1, self.root).between()
        self.assertTrue(stop.is_file())

    def test_bad_tree_is_not_assumed_empty(self):
        (self.root/"runs/1000").mkdir(parents=True)
        timer = SeriesBudget(1, self.root)
        with patch("autocurriculum.adapt.resources.tree_size", side_effect=OSError("inaccessible")):
            with self.assertRaises(OSError):
                timer.between()
        self.assertIsNone(timer.used_bytes)
