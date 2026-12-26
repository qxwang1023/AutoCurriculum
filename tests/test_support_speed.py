"""One pass over completed episodes must preserve both computation and sampling."""
import copy
from pathlib import Path
from random import Random
import unittest

from autocurriculum.codec import read_json
from autocurriculum.feedback.rule_duration import Rule as General
from autocurriculum.feedback.rule_shortest import Row, Rule as OnePass
from autocurriculum.support.speed import SPEED, analyze, contrast, roster, verified
from autocurriculum.support.workflow import envelope


ROOT = Path(__file__).resolve().parents[1]


def config():
    rule = read_json(ROOT/"configs/support/1127.json")["rule"]
    return dict(rule, fuel={"kind": "bands", "cuts": [1, 2, 3, 6, 9]})


def trials(a, b):
    return [["duration", a, a*2], ["shortest", b, b*2], ["shortest", b, b*2], ["duration", a, a*2]]


class TeacherTests(unittest.TestCase):
    def test_only_selected_spec(self):
        spec = dict(config(), kind="shortest")
        for field, invalid in (("gain", 2), ("until", 4000), ("early_candidates", 8), ("gamma", .99),
                               ("scope", "coast"), ("probability", .45), ("kind", "duration")):
            with self.assertRaises(ValueError):
                OnePass([40]*5, dict(spec, **{field: invalid}))
        with self.assertRaises(ValueError):
            OnePass([23]*5, spec)

    def test_cached_price_falls_and_rises(self):
        row = Row(4)
        row.update(0, -1., 0)
        self.assertEqual((row.coasts, row.cost, row.cue), (1, 4, "residual"))
        row.update(2, 1., 2)
        self.assertEqual(row.cue, "residual")
        row.update(0, .1, 1)
        self.assertEqual((row.cost, row.cue), (2, "duration"))
        row.update(2, 1., 1)
        self.assertEqual((row.cost, row.cue), (8, "residual"))
        row.update(0, 1., 4)
        self.assertEqual(row.lengths, [1, 25, 1])

    def test_tie_break_and_menu_randomness(self):
        args = config()
        left = General([24]*5, args)
        right = OnePass([24]*5, dict(args, kind="shortest"))
        a, b = Random(93), Random(93)
        for j in range(500):
            now = 20*j
            self.assertEqual(left.suggest(0, now, 40000, a), right.suggest(0, now, 40000, b))
            self.assertEqual(a.getstate(), b.getstate())
            # Different fuel quantities may use the same row. Include self-loops,
            # one-action rows and flights beginning just before the switch.
            origin, moves, won = [((1, -2, 2), "2", True), ((1, -1, 0), "0", False),
                                  ((2, 0, 6), "1100", False), ((2, 0, 7), "101", True),
                                  ((3, -1, 9), "111", True)][j % 5]
            for teacher in (left, right):
                teacher.observe(0, j % 24, origin, moves, 0, won, now, 40000)
        self.assertFalse(right.edges)
        self.assertEqual(set(right.rows), set(left.values))
        for key, row in right.rows.items():
            self.assertEqual(row.values, left.values[key])
            self.assertEqual(row.coasts, left.visits[key][0])
            self.assertEqual(row.lengths, left.fast.get(key, [25]*len(row.values)))
            self.assertEqual(row.credited, key in left.backed)
            self.assertEqual(row.cue == "duration", left.conflict(key))

    def test_first_late_cost_for_a_self_loop(self):
        r = OnePass([24]*5, dict(config(), kind="shortest"))
        r.observe(0, 0, (2, 0, 8), "1101", 0, True, 7999, 40000)
        self.assertEqual(r.origin[0][0].lengths[1], 3)
        self.assertEqual(r.origin[0][0].coasts, 1)
        self.assertTrue(r.edges)
        r.observe(0, 0, (2, 0, 8), "1101", 0, True, 8003, 40000)
        self.assertFalse(r.edges)


class TimingTests(unittest.TestCase):
    def test_counterbalanced(self):
        plan = read_json(ROOT/SPEED)
        cfg = dict(panel="SH", splits={f"SH{i:02d}": list(range(20)) for i in range(1, 37)},
                   arms={m: dict(fuel={}, rule={"kind": "duration", "fuel": {}}) for m in ("live", "joint")})
        jobs = roster(cfg, plan)
        self.assertEqual(len(jobs), 72)
        self.assertNotEqual(jobs["SH01-live"]["order"], jobs["SH01-joint"]["order"])
        self.assertEqual(jobs["SH01-live"]["order"], jobs["SH02-joint"]["order"])
        with self.assertRaises(ValueError):
            roster(cfg, dict(plan, need_faster=31))
        records = {k: dict(samples=trials(2., 1.), draws=100, peak=22, seconds=12.) for k in jobs}
        files = dict.fromkeys(jobs, "hash")
        meta = dict(jobs=jobs, plan=plan, digest="id")
        self.assertTrue(analyze(meta, records, files)["optional"])
        for k in list(jobs)[::2][:5]:
            records[k]["samples"] = trials(1., 2.)
        self.assertFalse(analyze(meta, records, files)["optional"])
        with self.assertRaises(ValueError):
            analyze(meta, records, {})

    def test_per_student_mean_before_reduction(self):
        examples = [dict(samples=trials(2., 2.)), dict(samples=trials(4., 1.))]
        stats = contrast(examples, 1)
        self.assertEqual(stats["faster"], 1)
        self.assertEqual(stats["median_saving"], .375)
        self.assertEqual(stats["total_saving"], .5)
        examples[0]["samples"][-1][1] = 6.
        self.assertEqual(contrast(examples, 1)["faster"], 2)

    def test_metadata_and_time_consistency(self):
        samples = trials(2., 1.)
        name = "SH01-live"
        manifest = dict(digest="reference", jobs={name: dict(order=[v[0] for v in samples])})
        row = dict(draws=[[1], [2]], digest="training")
        data = dict(name=name, identity="reference", sha="training", draws=3, samples=samples,
                    history="a"*64, choices="b"*64, seconds=13., peak=30000)
        verified(envelope(data), name, manifest, row)
        for key, bad in (("seconds", 10.), ("identity", ""), ("draws", 0), ("peak", 1_000_000_000)):
            with self.assertRaises(ValueError):
                verified(envelope(dict(data, **{key: bad})), name, manifest, row)
        different = copy.deepcopy(data)
        different["samples"][1][0] = "duration"
        with self.assertRaises(ValueError):
            verified(envelope(different), name, manifest, row)


if __name__ == "__main__":
    unittest.main()
