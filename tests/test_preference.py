"""Equivalence and timing checks for the 1023 specialization."""
import random
import unittest

from autocurriculum.adapt.cost import describe, paired_order, summarize, validate
from autocurriculum.codec import ROOT, fingerprint, read_json
from autocurriculum.feedback.rule_preference import Rule
from autocurriculum.feedback.rule_residual import Rule as General
from autocurriculum.world import legal, step


def spec(mapping, kind="preference"):
    fuel = read_json(ROOT/mapping)["fuel"]
    return dict(read_json(ROOT/"configs/adapt/1023.json")["rule"], fuel=fuel, kind=kind)


class Specialization(unittest.TestCase):
    def test_narrow_interface(self):
        s = spec("configs/practice/089.json")
        for kw in [dict(gain=1), dict(condition="increase"), dict(kind="residual"),
                   dict(limit=5), dict(probability=1), dict(until=7999)]:
            with self.subTest(kw), self.assertRaises(ValueError):
                Rule((8,)*5, dict(s, **kw))
        with self.assertRaises(ValueError):
            Rule((7,)*5, s)

    def test_credit_and_switch(self):
        rule = Rule((8,)*5, spec("configs/practice/089.json"))
        # The coast at 2,0,2 led to 1,-1,2. On another flight a burn saves it.
        rule.observe(0, 2, (2, 0, 2), "00", 0, False, 7980, 40000)
        rule.observe(0, 3, (1, -1, 2), "1", 0, True, 7982, 40000)
        rng = random.Random(234)
        self.assertEqual(rule.suggest(0, 7999, 40000, rng), (2, "bridge", [8, -2]))
        for i in [0, 1, 4, 5, 6, 7]:
            rule.observe(0, i, (1, 0, i), "0", 0, True, 7983+i, 40000)
        # The preceding crash already contributed a coast at this intermediate state.
        self.assertEqual(rule.suggest(0, 8000, 40000, rng), (3, "residual", [8, 1]))
        rule.observe(0, 3, (1, -1, 2), "0", 0, False, 8000, 40000)
        self.assertFalse(rule.edges)
        self.assertEqual(rule.origin[0][3].coasts, 2)
        order = random.Random()
        order.setstate(rng.getstate())
        # IDs 0, 1, 2 and 3 now all cost two. The first sampled one must win.
        picked = next(i for i in order.sample(range(8), 8) if i < 4)
        reason = "residual" if picked == 3 else "coast"
        self.assertEqual(rule.suggest(0, 8001, 40000, rng), (picked, reason, [8, 2]))

    def test_random_complete_logs(self):
        for name in ("configs/practice/089.json", "configs/adapt/1011.json"):
            direct = General((28,)*5, spec(name, "residual"))
            fast = Rule((28,)*5, spec(name))
            rng = random.Random(90134)
            original, alternative = random.Random(61), random.Random(61)
            pools = [[(rng.randrange(1, 17), rng.randrange(-4, 2), rng.randrange(25))
                      for _ in range(28)] for _ in range(5)]
            spent = 0
            while spent < 14500:
                b = rng.randrange(5)
                pick = direct.suggest(b, spent, 40000, original)
                self.assertEqual(pick, fast.suggest(b, spent, 40000, alternative))
                i = pick[0] if rng.random() < .55 else rng.randrange(28)
                state = pools[b][i]
                text = ""
                for left in range(24, 0, -1):
                    a = rng.choice(legal(state[2]))
                    state, _, end = step(state, a, left)
                    text += str(a)
                    if end:
                        break
                for rule in (direct, fast):
                    rule.observe(b, i, pools[b][i], text, 0, end == "soft", spent, 40000)
                spent += len(text)
            self.assertEqual(original.getstate(), alternative.getstate())
            self.assertEqual(set(fast.rows), set(direct.values))
            for key, row in fast.rows.items():
                self.assertEqual(row.values, direct.values[key])
                self.assertEqual(row.best, max(direct.values[key]))
                self.assertEqual(row.coasts, direct.visits[key][0])
                self.assertEqual(row.credited, key in direct.backed)


class Timing(unittest.TestCase):
    def setUp(self):
        self.plan = read_json(ROOT/"configs/adapt-cost.json")
        self.jobs = {method+str(i): dict(method=method, order=paired_order(self.plan, i, j))
                     for j, method in enumerate(self.plan["methods"]) for i in range(36)}
        self.manifest = dict(identity="test", jobs=self.jobs, plan=self.plan)
        self.student = {"draws": [[40]*5]*20}
        self.items = {}
        self.files = {}
        for k, job in self.jobs.items():
            samples = [dict(implementation=x, teacher_s=1 if x == "residual" else .5,
                            training_s=2 if x == "residual" else 1.5) for x in job["order"]]
            row = dict(measurements=samples, seconds=8, draws=4000, peak_bytes=10000,
                       identity="test", student=fingerprint(self.student), history="b"*64,
                       decisions="a"*64, key=k)
            row["digest"] = fingerprint(row)
            self.items[k] = row
            self.files[k] = fingerprint(row)

    def test_orders_and_unit_of_analysis(self):
        self.assertEqual(self.jobs["live0"]["order"], self.jobs["joint1"]["order"])
        self.assertNotEqual(self.jobs["live0"]["order"], self.jobs["joint0"]["order"])
        meta = summarize(self.manifest, self.items, self.files)
        self.assertEqual((meta["units"], meta["replays"]), (72, 288))
        self.assertTrue(meta["optional"])
        for k in self.items:
            validate(self.items[k], k, self.manifest, self.student)
        costs = describe(list(self.items.values()), "teacher_s")
        self.assertEqual((costs["median_saving"], costs["faster"]), (.5, 72))

    def test_rejects_incomplete_or_edited_observations(self):
        self.items["live0"]["measurements"][0]["teacher_s"] = 1.1
        with self.assertRaises(ValueError):
            validate(self.items["live0"], "live0", self.manifest, self.student)
        self.items.pop("joint1")
        with self.assertRaises(ValueError):
            summarize(self.manifest, self.items, self.files)

    def test_training_slowdown_on_one_map_fails_gate(self):
        for k, row in self.items.items():
            if k.startswith("joint"):
                for sample in row["measurements"]:
                    if sample["implementation"] == "preference":
                        sample["training_s"] = 2.1
        self.assertFalse(summarize(self.manifest, self.items, self.files)["optional"])
