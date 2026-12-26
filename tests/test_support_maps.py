"""Check legal moves, exact reserve mappings, and support from actual completed flights."""
from collections import defaultdict
from pathlib import Path
import unittest

from autocurriculum.adapt.decoding import row_function
from autocurriculum.codec import read_json
from autocurriculum.feedback.learner import classifier
from tools.support_evidence import add
from tools.support_maps import borrow, fastest, protect


ROOT = Path(__file__).resolve().parents[1]


class SharingTests(unittest.TestCase):
    def test_crosscheck_every_level(self):
        for path in sorted((ROOT / "configs/support").glob("110?.json")):
            rule = read_json(path)["fuel"]
            fn, check = classifier(rule), row_function(rule)
            for h in range(1, 41):
                for v in range(-32, 32):
                    for f in range(25):
                        got = fn(h, v, f)
                        if got != check(h, v, f) or min(got, 2) != min(f, 2) or not 0 <= got <= 5:
                            self.fail((path.name, h, v, f, got))

    def test_guarded_overrides(self):
        for bad in ([[2, 1, 1, 5]], [[1, 0, 2, 1]], [[1, 0, 2, 5]]*2,
                    [[1, 1, 4, 6]], [[3, 1.5, 4, 4]], [[1, 1, False, 4]]):
            with self.assertRaises(ValueError):
                classifier(dict(kind="neighbor", cuts=[], links=bad))
        with self.assertRaises(ValueError):
            classifier(dict(kind="neighbor", cuts=[[2, 1, 1]], links=[]))

    def test_completed_only_and_unique_students(self):
        stats = defaultdict(lambda: [0]*15)
        tasks = [[[1, 1, 3]]]
        flight = [0, 0, "00", "soft"]
        add(stats, tasks, [flight, flight, [0, 0, "1", ""]])
        self.assertEqual(stats[1, 1, 3][:6], [2, 2, 1, 1, 2, 0])
        self.assertEqual(stats[1, 0, 3][:5], [2, 2, 1, 1, 1])
        add(stats, tasks, [flight])
        self.assertEqual(stats[1, 1, 3][:5], [3, 3, 2, 2, 2])
        self.assertEqual(fastest(stats[1, 1, 3]), 0)
        self.assertIsNone(fastest([0]*15))

    def test_conflicting_history(self):
        row = [10, 1, 9, 1, 4]+[0]*10
        lower = {(3, 1, 2): list(row), (3, 1, 4): list(row)}
        self.assertEqual(borrow({}, lower), {(3, 1, 2): 5})
        lower[3, 1, 4][9] = 4
        self.assertEqual(borrow({}, lower), {})
        lower[3, 1, 4][9] = 2
        self.assertEqual(borrow({}, lower), {})
        self.assertEqual(protect({}, lower), {})


if __name__ == "__main__":
    unittest.main()
