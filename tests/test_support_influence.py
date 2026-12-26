"""Hand counted launch deletions under equal bucket weights."""
from fractions import Fraction
from types import SimpleNamespace
import unittest

from autocurriculum.support.influence import Removal, contributions, divided, influence


def result(win, mask):
    return dict(curve=[dict(bits=["00"]*5)]*20+[dict(bits=["00"]*4+[str(win)+"0"])],
                flights=[[str(mask), "4"]],
                errors=[dict(b=4, i=1, kind="strict")],
                missing={} if mask == 1 else {(4, 0): mask})


class RemovalTests(unittest.TestCase):
    def test_trace_and_weight(self):
        b, i, cell = list(contributions(result(1, 1)))[-2]
        self.assertEqual((b, i, cell), (4, 0, (1, 1, 0, 1, 1)))
        self.assertEqual(list(contributions(result(1, 0)))[-2][-1], (1, 0, 0, 0, 1))
        self.assertEqual(list(contributions(result(1, 3)))[-1][-1], (0, 0, 1, 0, 0))
        self.assertEqual(divided(-1, 1, 1, 2, "end"), Fraction(-1, 10))
        with self.assertRaises(ValueError):
            divided(1, 1, 1, 1, "auc")
        with self.assertRaises(ValueError):
            influence(Fraction(0), {})

    def test_simultaneous_deletion(self):
        timer = SimpleNamespace(between=lambda: None)
        cfg = {"splits": {"S1": [1], "S2": [2]}}
        report = dict(panel="SH", effects={"a-b": {}}, tests=[])
        for metric, base in [("end", "1/10"), ("path", "1/2"), ("firm", "1/10"),
                             ("strict", "0"), ("auc", "1/400")]:
            report["tests"].append(["a", "b", metric])
            report["effects"]["a-b"][metric] = dict(exact_mean=base)
        calc = Removal(["a", "b"])
        for n, name in enumerate(cfg["splits"]):
            pool = [[[b+1, 0, 1], [b+1, 0, 2]] for b in range(4)]
            pool.append([[14, -4, 8], [12+n, -4, 6]])
            calc.add(name, "a", pool, result(1, 1))
            calc.add(name, "b", pool, result(0, 1))
        effects = calc.remove(timer, report, cfg)["a-b"]
        self.assertEqual(effects["path"]["n"], 3)
        self.assertEqual(effects["firm"]["n"], 11)
        self.assertEqual(effects["end"]["focus"], [dict(launch=[14, -4, 8], splits=2, remaining=0)])
        self.assertEqual(effects["path"]["low"]["remaining"], 0.)
        self.assertEqual(effects["path"]["high"]["remaining"], .75)
        self.assertAlmostEqual(effects["auc"]["high"]["remaining"], 3/800)
        self.assertEqual(effects["strict"]["tied"], 11)
        report["effects"]["a-b"]["firm"]["exact_mean"] = "1/20"
        with self.assertRaises(ValueError):
            calc.remove(timer, report, cfg)


if __name__ == "__main__":
    unittest.main()
