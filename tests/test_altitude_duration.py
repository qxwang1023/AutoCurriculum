"""Short, exact counterexamples for geometric, clock and fuel losses."""

from collections import Counter
from dataclasses import replace
from itertools import product
import unittest

from autocurriculum.altitude.duration import budget, distances, earliest, fastest, geometry, pressure, viable
from autocurriculum.altitude.grid import HIGH, launches
from autocurriculum.altitude.loss import Inspector
from autocurriculum.altitude.mass import Accounts
from autocurriculum.altitude.opportunity import Opportunity
from autocurriculum.altitude.scoring import ORDERS, all_orders, successes
from autocurriculum.altitude.timing import Timing
from autocurriculum.orders.inputs import Policy
from autocurriculum.replication.visited import Visits
from autocurriculum.world import legal, step
from tools.altitude_boundaries import MAPPING, PATH, synthetic


def script(start, text):
    state = start
    rows = {}
    seen = set()
    for tick, code in enumerate(text):
        h, v, f = state
        key = h, v, MAPPING(*state)
        action = int(code)
        if key in rows and rows[key] != 1 << action:
            raise AssertionError("inconsistent illustrative policy")
        rows[key] = 1 << action
        seen.add(state)
        state, _, end = step(state, action, 24-tick)
        if end:
            break
    return Policy(MAPPING, rows), Visits(seen, frozenset(rows), MAPPING)


def loss_depth(graph, state):
    """Exhaustively search possible prefixes in the finite fuel graph, without durations."""
    layer = {state}
    for tick in range(1, 25):
        next_states = set()
        for current in layer:
            for thrust in legal(current[2]):
                after, _, outcome = step(current, thrust, 25-tick)
                if outcome == "soft":
                    continue
                if outcome or graph.distance.get(after, 25) > 24-tick:
                    return tick
                next_states.add(after)
        layer = next_states
    return None


class Identity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inspector = Inspector(lambda: None)

    def test_braking_and_climbing_triangles(self):
        points = {(h, v) for h in range(1, 41) for v in range(-40, 41) if geometry(h, v)}
        self.assertEqual(set(distances()) - {(0, -1)}, points)
        self.assertEqual(len(points), 528)
        self.assertEqual(max(distances().values()), 21)
        for s in range(2, 10):
            change = s*(s-1)//2
            self.assertTrue(geometry(change, -s))
            self.assertFalse(geometry(change-1, -s))
            self.assertTrue(geometry(40-change, s))
            self.assertFalse(geometry(41-change, s))

    def test_duration_allowance_is_independent_of_thrust(self):
        for v, f, t in product(range(-9, 10), range(25), range(1, 25)):
            choices = {budget(v+a-1, f-a, t-1) for a in legal(f)}
            self.assertEqual(choices, {budget(v, f, t)-1})

    def test_same_key_different_margins_common_action(self):
        self.assertEqual(MAPPING(24, -4, 10), MAPPING(24, -4, 11))
        self.assertEqual(fastest(24, -4), 3)
        self.assertEqual([viable((24, -4, f), t) for f, t in product((10, 11), (7, 24))], [3, 3, 3, 7])
        self.assertEqual(viable((24, -4, 24), 6), 0)
        member, observed = synthetic(6, 1, alias=True)[:2]
        trip = all_orders(member, PATH[0])[1]
        event = self.inspector.first_loss(trip, observed, "021")
        result = pressure(PATH[0], event)
        self.assertEqual((result.initial, result.remaining, result.earlier_cost), (0, 0, 0))
        self.assertEqual((result.barrier, result.fuel_short, result.time_short), ("fuel", 1, 0))
        self.assertTrue(result.fastest_offered)
        self.assertEqual(result.lost_step_cost, 1)
        for bad in (replace(event, tick=2), replace(event, need=8), replace(event, next_need=8),
                    replace(event, after=(21, -3, 9)), replace(event, thrust=0)):
            with self.assertRaises(ValueError):
                pressure(PATH[0], bad)

    def test_finite_and_geometric_barriers(self):
        cases = (((24, 0, 24), "1"*24, "time"), ((24, -1, 24), "2"+"1"*22, "both"),
                 ((1, -2, 2), "0", "contact"), ((40, 0, 24), "2", "ceiling"),
                 ((6, -3, 8), "0", "braking"), ((38, 1, 24), "2", "climb"))
        for start, choices, label in cases:
            member, views = script(start, choices)
            trip = all_orders(member, start)[0]
            boundary = self.inspector.first_loss(trip, views, "012")
            result = pressure(start, boundary)
            self.assertEqual(result.barrier, label)
            if label in ("time", "both"):
                self.assertEqual(result.time_short, 1)
                self.assertEqual(result.fuel_short, int(label == "both"))
                self.assertGreater(result.earlier_cost, 0)
                self.assertIsNotNone(result.lost_step_cost)
            else:
                self.assertIsNone(result.lost_step_cost)

    def test_exact_earliest_possible_failure(self):
        counts = Counter()
        for bucket in launches(HIGH):
            for state in bucket:
                result = earliest(state)
                counts[result] += 1
                self.assertEqual(result, loss_depth(self.inspector.graph, state))
        self.assertEqual(counts, {1: 38, 2: 102, 3: 110, 4: 113, 5: 31})
        self.assertIsNone(earliest((1, 0, 0)))
        with self.assertRaises(ValueError):
            earliest((1, -4, 24))

    def test_full_accounting_with_unavoidable_success(self):
        points = (PATH[0], (22, -2, 8), (24, -1, 24), (24, 0, 24), (1, 0, 0))
        a, b = synthetic(6, 1, alias=True), synthetic(2, 2)
        book, times, physics = Accounts([1]*5), Timing([1]*5), Opportunity([1]*5)
        for i, s in enumerate(points):
            trips = [all_orders(person[0], s) for person in (a, b)]
            losses = [self.inspector.observe(t, p[1], ORDERS) for t, p in zip(trips, (a, b))]
            marks = tuple(map(successes, trips))
            book.add(i, marks, tuple(x[1].kind(s) for x in (a, b)), losses, trips)
            times.add(i, marks, losses, trips)
            physics.add(i, s, marks, trips, losses)
        result = book.finish(1, book.hits)
        output = physics.finish(result, times.finish(result))
        self.assertEqual(output["physical_first"]["never"], [1, 1])
        self.assertEqual(sum(x["live"]["weighted_units"] for x in output["by"]["timing_barrier"].values()),
                         result["arms"]["live"]["failed"]["weighted_units"])


if __name__ == "__main__":
    unittest.main()
