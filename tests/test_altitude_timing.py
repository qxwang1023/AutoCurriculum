"""Avoid conflating loss per position, loss per flight and earliest failure of a position."""

from dataclasses import replace
from itertools import product
from types import SimpleNamespace
import unittest

from autocurriculum.altitude.loss import Loss
from autocurriculum.altitude.mass import Accounts
from autocurriculum.altitude.timing import COMMON, Timing, classify

EVENT = Loss(1, (24, -4, 10), 6, 2, 2, (21, -3, 8), "", "exact", 10, 9)


def make(times, command=2):
    outcomes = tuple(replace(EVENT, tick=t) if t else None for t in times)
    mark = sum(1 << i for i, t in enumerate(times) if not t)
    trips = tuple(SimpleNamespace(actions=bytes([command])*24, landed=not t,
                                  outcome="crash" if t else "soft") for t in times)
    return mark, outcomes, trips


def add(timing, ledger, bucket, first, second):
    marks, events, flights = zip(first, second)
    ledger.add(bucket, marks, ("exact", "exact"), events, flights)
    timing.add(bucket, marks, events, flights)


class PositionLoss(unittest.TestCase):
    def test_all_mixed_schedules_and_boundary_ticks(self):
        for events in product((0, 1, 2, 24), repeat=6):
            mark, losses, _ = make(events)
            tick, tied, category = classify(mark, losses)
            self.assertEqual(tick, min(filter(bool, events), default=0))
            self.assertEqual(tied, tuple(i for i, t in enumerate(events) if t and t == tick))
            self.assertEqual(category in ("first_and_later", "all_failures_first"), 1 in events)
        for invalid in (-1, 25):
            mark, losses, _ = make([0]*5+[invalid])
            with self.assertRaises(ValueError):
                classify(mark, losses)

    def test_each_joint_category_credited_once(self):
        bins = [1]*5
        timing, ledger = Timing(bins), Accounts(bins)
        x = make((1, 0, 3, 0, 0, 0))
        for j, y in enumerate((make((0, 3, 0, 0, 0, 0)), make((2, 1, 3, 0, 0, 0)),
                               make((2, 0, 3, 0, 0, 0)), make((1, 0, 0, 0, 0, 0), 1),
                               make((1, 0, 0, 0, 0, 0)))):
            add(timing, ledger, j, x, y)
        result = timing.finish(ledger.finish(1, ledger.hits))
        self.assertEqual(result["neither"], {key: {"positions": 1, "weight": 1} for key in COMMON})
        self.assertEqual(result["arms"]["live"]["ticks"][1], [5, 5])
        self.assertEqual(result["arms"]["peer"]["ticks"][3], [1, 1])

    def test_one_of_six_lost_at_launch_is_one_affected_position(self):
        timing, ledger = Timing([1]*5), Accounts([1]*5)
        ok = make([0]*6)
        for i in range(5):
            add(timing, ledger, i, make([1, 2, 2, 2, 2, 2]), ok)
        accounts = ledger.finish(1, ledger.hits)
        result = timing.finish(accounts)
        self.assertEqual(accounts["by"]["first_or_later"]["first"]["live"]["units"], 50)
        self.assertEqual(result["arms"]["live"]["earliest_units"]["first/tie/exact"], 300)
        self.assertEqual(result["arms"]["peer"]["ticks"][0], [5, 5])
        self.assertEqual(result["joint"], [[1, 0, 5, 5]])

    def test_all_zero_losses_and_corruption(self):
        timing, ledger = Timing([1]*5), Accounts([1]*5)
        for i in range(5):
            add(timing, ledger, i, make([0]*6), make([0]*6))
        data = ledger.finish(1, ledger.hits)
        self.assertEqual(timing.finish(data)["joint"], [[0, 0, 5, 5]])
        timing.paired[1, 1][0] += 1
        with self.assertRaises(ValueError):
            timing.finish(data)


if __name__ == "__main__":
    unittest.main()
