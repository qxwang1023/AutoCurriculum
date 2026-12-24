"""Discordant B5 flights must share every state before the first different move."""
from unittest import TestCase

from autocurriculum.adapt.divergence import first_difference, recorded, export
from tools.verify_atlas import verify_difference


class SameStateTests(TestCase):
    origin = [2, 0, 2]
    error = dict(first=2, path="00", state=[1, -1, 2], action=0, mask=1, possible=[1, 2])

    def test_decode_support(self):
        self.assertEqual(recorded("1101"), (True, "01", [1, 2]))
        self.assertEqual(recorded("0101/6"), (True, "01", [0, 6]))
        self.assertEqual(recorded("3000/0"), (False, "00", [3, 0]))
        for token in ("210", "1101/11", "1101/", "0101/1", "1x01"):
            with self.subTest(token=token), self.assertRaises(ValueError):
                recorded(token)

    def test_later_decision_and_immediate_error(self):
        row = first_difference(self.origin, "1101", "1000", self.error)
        self.assertEqual(row, dict(first=2, state=[1, -1, 2], won=True,
                                   left=[1, 2], right=[0, 1], error=2))
        reverse = first_difference(self.origin, "1000", "1101", self.error)
        self.assertEqual(reverse, dict(row, won=False, left=row["right"], right=row["left"]))

    def test_disagreement_does_not_imply_immediate_failure(self):
        error = dict(self.error, path="100", first=3)
        row = first_difference([2, 0, 3], "0101", "20100", error)
        self.assertEqual(row, dict(first=1, state=[2, 0, 3], won=True,
                                   left=[0, 0], right=[1, 2], error=3))
        view = {"config": {"splits": {"P": [123, 456]}}, "flights": {"differences":
                {"cut-clock": [dict(row, split="P", slot=1, task=8)]}}}
        obs, = export(view)
        self.assertEqual((obs["b5_number"], obs["seed"], obs["winner"]), (9, 456, "cut"))
        self.assertEqual((obs["immediate"], obs["left_support"]), (0, "unvisited"))

    def test_inconsistent_trajectories(self):
        for shift in [dict(first=1), dict(possible=[0, 1, 2]), dict(mask=3), dict(action=1),
                      dict(state=[2, -1, 2]), dict(path="10"), dict(possible=[])]:
            with self.subTest(shift), self.assertRaises(ValueError):
                first_difference(self.origin, "1101", "1000", dict(self.error, **shift))
        with self.assertRaisesRegex(ValueError, "unaffordable"):
            first_difference([2, 0, 0], "1101", "1000", self.error)
        with self.assertRaisesRegex(ValueError, "already ended"):
            first_difference(self.origin, "1100", "1000", self.error)
        with self.assertRaisesRegex(ValueError, "without an action difference"):
            first_difference(self.origin, "110", "1000", self.error)

    def test_independent_action_set_verification(self):
        def record(bit, path):
            return dict(b5=[[path]], curve=[dict(bits=[""]*4+[bit])], errors=[dict(self.error, b=4, i=0)])
        ok, miss = record("1", "01"), record("0", "00")
        row = first_difference(self.origin, "1101", "1000", self.error)
        args = (self.origin, ok, miss, lambda *_: 2, lambda *_: 1)
        verify_difference(*args, row, 0)
        for bad in (dict(won=False), dict(state=self.origin), dict(left=[1, 6]), dict(first=1)):
            with self.subTest(bad), self.assertRaises(ValueError):
                verify_difference(*args, dict(row, **bad), 0)
