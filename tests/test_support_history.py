"""Only completed training data can enter a menu repriced for another student."""
from collections import Counter
from types import SimpleNamespace
import unittest

from autocurriculum.support.history import classify, pick, prices, synchronous


def memory(keys):
    return SimpleNamespace(by_origin=[{i: i for i in keys} for _ in range(5)], coasts=Counter(),
                           credit=set(), paths={}, fits={}, timings={})


def sample(first, reduced):
    return [[i, 1 if i == first else 3, "duration", 1 if i == reduced else 3] for i in range(24)]


class Timeline:
    def __init__(self, steps):
        self.steps = steps
        self.next_time = 0
        self.through = 0
        self.decisions = []

    def complete(self, paid):
        if paid == self.next_time:
            self.through = paid

    def choose(self, paid, partner):
        if paid == self.next_time:
            self.decisions.append((paid, partner.through))
            self.next_time = min(40000, paid+self.steps)

    def evidence(self):
        return self.decisions


class HistoryTests(unittest.TestCase):
    def test_simultaneous_completions_precede_both_choices(self):
        fast, slow = synchronous([Timeline(4), Timeline(6)], lambda: None)
        self.assertEqual(fast[:5], [(0, 0), (4, 0), (8, 6), (12, 12), (16, 12)])
        self.assertEqual(slow[:4], [(0, 0), (6, 4), (12, 12), (18, 16)])

    def test_cue_uses_menu_phase_and_available_history_only(self):
        seen = memory([0, 1])
        seen.credit.add(1)
        seen.paths[0] = {1}
        seen.coasts[0] = 2
        seen.coasts[1] = 1
        seen.fits = {0: [0., .1, 0.], 1: [1., 1., 0.]}
        seen.timings = {0: {0: 4}, 1: {1: 8, 0: 6}}
        early = prices(seen, 4, [1, 0, 2], True)
        self.assertEqual(early, [[1, 1, "counts", 1], [0, -2, "link", -2], [2, -1, "unseen", -1]])
        self.assertEqual(pick(early), 0)
        late = prices(seen, 4, [1, 0, 2], False)
        self.assertEqual(late, [[1, 4, "coast", 1], [0, 2, "duration", 2], [2, -1, "unseen", -1]])
        self.assertEqual(pick(late[:2]), 0)
        self.assertEqual(pick(late[:2], 3), 1)
        self.assertEqual(pick(late), 2)

    def test_same_menu_and_known_choices(self):
        tally = Counter()
        left, right = memory([0, 1, 2]), memory([0, 1])
        self.assertEqual(classify(sample(0, 0), sample(1, 0), tally, (left, right), 4), 1)
        self.assertEqual(tally["introduced"], 1)
        self.assertEqual(tally["both_known"], 1)
        classify(sample(1, 1), sample(2, 2), tally, (left, right), 3)
        self.assertEqual(tally["both_known"], 1)
        classify(sample(0, 0), sample(0, 1), tally, (left, right), 4)
        self.assertEqual(tally["removed"], 1)
        self.assertEqual((tally["menus"], tally["different"], tally["b5_different"]), (3, 2, 1))
        with self.assertRaises(ValueError):
            classify(sample(0, 0), sample(0, 0)[::-1], tally, (left, right), 4)

    def test_first_minimum_in_the_order_actually_drawn(self):
        v = prices(memory([]), 3, [4, 3, 2, 1], True)
        self.assertEqual((pick(v), pick(v, 3)), (4, 4))


if __name__ == "__main__":
    unittest.main()
