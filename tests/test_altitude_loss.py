"""First-loss counterexamples and exhaustive accounting over all 64 × 64 outcome masks."""

from dataclasses import replace
from itertools import product
from types import SimpleNamespace
import unittest

from autocurriculum.altitude.loss import Inspector, Loss
from autocurriculum.altitude.mass import Accounts, PARTITIONS, allocate
from autocurriculum.altitude.scoring import FUEL, ORDERS, all_orders
from autocurriculum.orders.inputs import Policy
from autocurriculum.pools import INF, minimum_fuel
from autocurriculum.practice.decode import fuel_key
from autocurriculum.replication.visited import Visits

KEY = fuel_key(FUEL)
START = (24, -4, 10)
GOOD = (START, (20, -4, 9), (15, -5, 9), (10, -5, 8), (6, -4, 6), (3, -3, 4), (1, -2, 2))


def cell(state):
    return *state[:2], KEY(*state)


def example(first=6, second=1, *, alias=False):
    masks = (first, second, 2, 4, 4, 4, 4)
    rows = {cell(s): mask for s, mask in zip(GOOD, masks, strict=True) if mask}
    seen = set(s for s in GOOD if cell(s) in rows)
    if alias:
        seen.remove(START)
        seen.add((24, -4, 11))
    return Policy(KEY, rows), Visits(seen, frozenset(rows), KEY)


def level(speed, last=2):
    states = [(24 + i * speed, speed, 24 - i) for i in range(24)]
    rows = {cell(x): 2 for x in states}
    rows[cell(states[-1])] = last
    return Policy(KEY, rows), Visits(set(states), frozenset(rows), KEY)


class FirstLoss(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.checker = Inspector(lambda: None)

    def test_hand_tie_safe_alternative_exact_or_alias(self):
        for alias in (False, True):
            policy, visits = example(alias=alias)
            trips = all_orders(policy, START)
            lost = self.checker.observe(trips, visits, ORDERS)
            self.assertEqual([x.tick if x else None for x in lost], [None, 1, None, None, 1, 1])
            first = lost[1]
            self.assertEqual(first.thrust, 2)
            self.assertEqual(first.state, START)
            self.assertEqual(first.after, (21, -3, 8))
            self.assertEqual(first.next_need, 9)
            self.assertEqual(first.cause, "insufficient_fuel")
            self.assertEqual(first.first, "first")
            self.assertEqual(first.row, "tie")
            self.assertEqual(first.practice, "alias" if alias else "exact")
            self.assertTrue(first.available)
            self.assertEqual(first.detail()["left"], 24)
            self.assertEqual(first.outcome, "")
            self.assertGreater(len(trips[1].actions), first.tick)

    def test_later_unique_error_has_no_permitted_replacement(self):
        policy, visits = example(2, 2)
        lost = self.checker.observe(all_orders(policy, START), visits, ORDERS)
        for event in lost:
            self.assertEqual((event.first, event.row, event.practice), ("later", "unique", "exact"))
            self.assertEqual((event.tick, event.state, event.thrust), (2, GOOD[1], 1))
            self.assertEqual(event.after, (16, -4, 8))
            self.assertEqual(event.next_need, 9)
            self.assertFalse(event.available)
            self.assertTrue(event.viable & 1)

    def test_absent_row_and_immediate_terminal(self):
        empty = Policy(KEY, {})
        visits = Visits(set(), frozenset(), KEY)
        for state, order, kind in (((1, -2, 2), 0, "crash"), ((40, 0, 24), 5, "escape")):
            flight = all_orders(empty, state)[order]
            event = self.checker.first_loss(flight, visits, ORDERS[order])
            self.assertEqual(event.cause, kind)
            self.assertIsNone(event.next_need)
            self.assertEqual(event.tick, 1)
            self.assertEqual(event.row, "absent")
            self.assertEqual(event.practice, "absent")
            self.assertTrue(event.available)

    def test_exact_last_tick_ground_priority_and_timeout(self):
        good, seen = level(-1)
        for order, trip in zip(ORDERS, all_orders(good, (24, -1, 24)), strict=True):
            self.assertEqual(len(trip.actions), 24)
            self.assertIsNone(self.checker.first_loss(trip, seen, order))
        wrong, seen = level(-1, 3)
        failed = all_orders(wrong, (24, -1, 24))[0]
        loss = self.checker.first_loss(failed, seen, "012")
        self.assertEqual((loss.tick, loss.cause, loss.detail()["left"]), (24, "crash", 1))
        self.assertEqual(loss.state, (1, -1, 1))
        self.assertTrue(loss.available)
        level_policy, seen = level(0)
        trip = all_orders(level_policy, (24, 0, 24))[0]
        event = self.checker.first_loss(trip, seen, "012")
        self.assertEqual(trip.outcome, "timeout")
        self.assertLess(event.tick, 24)
        self.assertEqual(event.outcome, "")
        self.assertEqual(event.cause, "no_suffix")
        self.assertIsNone(event.next_need)
        # Granting a fresh horizon here would falsely preserve the opportunity.
        self.assertLessEqual(minimum_fuel(*event.after[:2], 24), event.after[2])
        self.assertGreaterEqual(minimum_fuel(*event.after[:2], 24-event.tick), INF)

    def test_tail_is_checked_after_the_irreversible_step(self):
        policy, visits = example()
        flight = all_orders(policy, START)[1]
        bad = bytes([(flight.actions[-1]+1) % 3])
        with self.assertRaises(ValueError):
            self.checker.first_loss(replace(flight, actions=flight.actions[:-1]+bad), visits, "021")
        with self.assertRaises(ValueError):
            self.checker.first_loss(replace(flight, masks=b""), visits, "021")
        with self.assertRaises(ValueError):
            self.checker.first_loss(replace(flight, outcome="soft"), visits, "021")
        with self.assertRaises(ValueError):
            self.checker.first_loss(flight, Visits(set(), frozenset(), KEY), "021")
        with self.assertRaises(ValueError):
            self.checker.first_loss(flight, visits, "012")

    def test_no_infeasible_launch_or_partial_orders(self):
        visit = Visits(set(), frozenset(), KEY)
        impossible = all_orders(Policy(KEY, {}), (24, -4, 0))
        with self.assertRaises(ValueError):
            self.checker.observe(impossible, visit, ORDERS)
        possible = all_orders(Policy(KEY, {}), START)
        for flights, priorities in ((possible[:-1], ORDERS), (possible, ORDERS[::-1]),
                                    (possible, ("012",)*6), (possible, ORDERS[:5])):
            with self.assertRaises(ValueError):
                self.checker.observe(flights, visit, priorities)


def nominal(mask):
    """Artificial marginal outcomes to check weights independently of physical reachability."""
    actual, losses = [], []
    for j in range(6):
        good = bool(mask & (1 << j))
        actual.append(SimpleNamespace(landed=good, outcome="soft" if good else "crash"))
        if good:
            losses.append(None)
        elif j % 2:
            losses.append(Loss(2, GOOD[1], 2, 1, 1, (16, -4, 8), "", "exact", 9, 9))
        else:
            losses.append(Loss(1, START, 0, 2, 2, (21, -3, 8), "", "absent", 10, 9))
    return tuple(losses), tuple(actual)


class Mass(unittest.TestCase):
    def test_exhaust_all_possible_pairs_with_unequal_bucket_widths(self):
        widths = (1, 2, 3, 4, 6)
        book = Accounts(widths)
        outcomes = [nominal(i) for i in range(64)]
        bucket_ids = [j for j, n in enumerate(widths) for _ in range(n*256)]
        totals = [[0] * 5 for _ in range(2)]
        expected = first = difference = 0
        for b, pair in zip(bucket_ids, product(range(64), repeat=2), strict=True):
            weight = 12 // widths[b]
            a, p = pair
            totals[0][b] += a == 63
            totals[1][b] += p == 63
            units = [(0 if i == 63 else sum(not (i & (1 << j)) for j in (0, 2, 4)) * (60//(6-i.bit_count())))
                     for i in pair]
            expected += weight * units[0]
            first += weight * (units[1]-units[0])
            difference += weight * ((a == 63)-(p == 63))
            am, bm = outcomes[a], outcomes[p]
            book.add(b, pair, ("absent", "alias"), (am[0], bm[0]), (am[1], bm[1]))
        data = book.finish(256, totals)
        self.assertEqual(data["unit"], 60)
        self.assertEqual(data["positions"], 4096)
        self.assertEqual(data["denominator"], 256*5*12)
        self.assertEqual(data["delta"], difference)
        self.assertEqual(data["paired"]["both"]["n"], 1)
        self.assertEqual(data["paired"]["neither"]["n"], 63*63)
        self.assertEqual(data["paired"]["neither"]["both_zero"], 1)
        self.assertEqual(data["by"]["direction"]["neither"]["net_units"], 0)
        self.assertEqual(data["by"]["first_or_later"]["first"]["net_units"], first)
        self.assertEqual(data["by"]["row"]["absent"]["live"]["weighted_units"], expected)
        self.assertEqual(data["arms"]["live"]["failed"]["flights"], 6*32*64)
        self.assertEqual(data["arms"]["peer"]["failed"]["units"], 60*63*64)
        for field in PARTITIONS:
            self.assertEqual(sum(r["net_units"] for r in data["by"][field].values()), difference*60)

    def test_all_success_has_no_loss_rows(self):
        book = Accounts([1]*5)
        events, trials = nominal(63)
        for j in range(5):
            book.add(j, (63, 63), ("exact", "exact"), (events, events), (trials, trials))
        data = book.finish(1, [[1]*5, [1]*5])
        self.assertTrue(all(not rows for rows in data["by"].values()))
        self.assertEqual(data["arms"]["live"]["failed"]["flights"], 0)
        self.assertEqual(data["paired"]["both"]["weight"], data["denominator"])

    def test_trigger_counts_and_zero_cells(self):
        self.assertEqual([allocate((1 << (6-k))-1) for k in range(7)], [0, 60, 30, 20, 15, 12, 10])
        for bad in (-1, True, 64, 1.1):
            with self.assertRaises(ValueError):
                allocate(bad)
        with self.assertRaises(ValueError):
            Accounts([0, 1, 1, 1, 1])
        with self.assertRaises(ValueError):
            Accounts([1]*5).finish(1, [[0]*5]*2)
        events, flights = nominal(0)
        with self.assertRaises(ValueError):
            Accounts([1]*5).add(0, (0, 1), ("exact", "alias"), (events, events), (flights, flights))
        with self.assertRaises(ValueError):
            Accounts([1]*5).add(0, (0, 0), ("exact", "alias"), (events, events[:-1]), (flights, flights))


if __name__ == "__main__":
    unittest.main()
