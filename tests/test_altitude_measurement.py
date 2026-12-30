"""Constructed policies, order intersections and exact finite-panel calculations."""

from base64 import b64decode, b64encode
from contextlib import nullcontext
from fractions import Fraction
from hashlib import sha256
from itertools import permutations
from pathlib import Path
from random import Random
from types import MappingProxyType
import unittest
from unittest.mock import patch
import zlib

from autocurriculum.altitude import scoring
from autocurriculum.altitude.capacity import WIDTHS
from autocurriculum.altitude.estimation import DEN, LCM, SPLIT, WEIGHTS, aggregate, decision, split
from autocurriculum.altitude.grid import HIGH, launches
from autocurriculum.altitude.protocol import PLAN, ROOT
from autocurriculum.codec import read_json
from autocurriculum.orders.flight import Flight
from autocurriculum.orders.inputs import Policy
from autocurriculum.practice.decode import fuel_key
from autocurriculum.precision.policies import STEPS, pack

MAPPING = fuel_key(scoring.FUEL)
START = (24, -4, 10)
STATES = (START, (20, -4, 9), (15, -5, 9), (10, -5, 8), (6, -4, 6), (3, -3, 4), (1, -2, 2))
ACTIONS = (1, 0, 1, 2, 2, 2, 2)
ZERO = (0,) * 5
FULL = tuple(20 * n for n in WIDTHS)
SPEC = read_json(ROOT / PLAN)["primary"]


def masks(first):
    return {(h, v, MAPPING(h, v, f)): (first if i == 0 else 1 << ACTIONS[i])
            for i, (h, v, f) in enumerate(STATES)}


def wire(first=6, begin=1):
    table = [[*key, *(int(bool(mask & (1 << a))) for a in range(3))]
             for key, mask in masks(first).items()]
    return pack([dict(step=t, q=table if i >= begin else []) for i, t in enumerate(STEPS)])


class Timer:
    @staticmethod
    def batch():
        return nullcontext()

    @staticmethod
    def check():
        pass


class Policies(unittest.TestCase):
    def test_hand_solution_and_loss_of_order_intersection(self):
        policy = scoring.decode(wire(), MAPPING, Timer.check)
        trips = scoring.all_orders(policy, START)
        self.assertEqual(scoring.successes(trips), 13)
        for i, trip in enumerate(trips):
            if i in (0, 2, 3):
                self.assertEqual(tuple(trip.actions), ACTIONS)
                self.assertEqual(trip.finish, (0, -1, 0))
                self.assertEqual(trip.outcome, "soft")
            else:
                self.assertEqual(trip.actions[0], 2)
                self.assertFalse(trip.landed)
        self.assertNotEqual(scoring.successes(trips), scoring.FULL)
        with self.assertRaises(TypeError):
            policy.rows[(1, -1, 1)] = 2
        strict = scoring.decode(wire(2), MAPPING, Timer.check)
        self.assertEqual(scoring.successes(scoring.all_orders(strict, START)), 63)
        with self.assertRaises(ValueError):
            scoring.successes(trips[:-1])

    def test_absent_and_three_way_tie_have_distinct_traces(self):
        row = (*START[:2], MAPPING(*START))
        empty = Policy(MAPPING, MappingProxyType({}))
        tie = Policy(MAPPING, MappingProxyType({row: 7}))
        a = scoring.all_orders(empty, START)
        b = scoring.all_orders(tie, START)
        self.assertEqual([trip.actions for trip in a], [trip.actions for trip in b])
        self.assertTrue(all(x.masks[0] == 0 and y.masks[0] == 7 for x, y in zip(a, b)))
        self.assertTrue(all(scoring.flight_bytes(x) != scoring.flight_bytes(y) for x, y in zip(a, b)))

    def test_after_divergence_every_query_uses_its_own_state(self):
        keys = []
        frozen = scoring.decode(wire(6), MAPPING, Timer.check)

        class Audit:
            @staticmethod
            def mask(state):
                keys.append(state)
                return frozen.mask(state)

        trips = scoring.all_orders(Audit(), START)
        self.assertEqual(keys, [state for flight in trips for _, state, _, _ in flight.positions()])
        self.assertEqual(list(trips[0].positions())[1][1], (20, -4, 9))
        self.assertEqual(list(trips[1].positions())[1][1], (21, -3, 8))
        self.assertEqual(keys.count(START), 6)

    def test_legal_priority_all_masks_and_fuels(self):
        for fuel in range(25):
            for mask in range(1 << min(3, 1 + fuel)):
                state = (1, -4, fuel)
                rows = {(1, -4, MAPPING(*state)): mask} if mask else {}
                trips = scoring.all_orders(Policy(MAPPING, rows), state)
                for perm, trip in zip(permutations(range(3)), trips, strict=True):
                    target = next(a for a in perm if a <= fuel and (mask == 0 or mask & 1 << a))
                    self.assertEqual(trip.actions, bytes([target]))
                    self.assertEqual(trip.masks, bytes([mask]))

    def test_missing_illegal_short_trailing_and_oversized_are_not_absences(self):
        packed = b64decode(wire())
        for bad in (None, b"", "", wire(begin=2), wire(begin=21),
                    b64encode(packed + b"x").decode(), b64encode(packed[:-1]).decode(),
                    b64encode(zlib.compress(bytes(340000))).decode(), "not-a-policy"):
            with self.assertRaises((ValueError, zlib.error)):
                scoring.decode(bad, MAPPING, Timer.check)
        for mask in (True, 0, -1, 2, 3, 4, 7, 8):
            with self.assertRaises(ValueError):
                scoring.all_orders(Policy(MAPPING, {(1, 0, 0): mask}), (1, 0, 0))
        self.assertTrue(all(f.landed and f.actions == b"\0"
                            for f in scoring.all_orders(Policy(MAPPING, {}), (1, 0, 0))))

    def test_flight_record_lengths_and_terminal_codes(self):
        for i, outcome in enumerate(("soft", "crash", "escape", "timeout"), 1):
            flight = Flight(START, b"\x04\x00", b"\x02\x01", (6, -5, 3), outcome)
            self.assertEqual(scoring.flight_bytes(flight), bytes([2, i, 6, 27, 3, 4, 0, 2, 1]))
        path = scoring.all_orders(Policy(MAPPING, {}), START)
        with self.assertRaises(ValueError):
            scoring.update_pair(sha256(), (21, -4, 10), (path, path))
        with self.assertRaises(ValueError):
            scoring.update_pair(sha256(), START, (path, path[1:]))
        with self.assertRaises(ValueError):
            scoring.flight_bytes(Flight(START, b"", b"", (0, -1, 1), "soft"))

    def test_exact_intersection_before_aggregating(self):
        # Two launch pairs have the same six totals by order and opposite all-six counts.
        positive = Flight(START, b"\1", b"\0", (0, -1, 0), "soft")
        negative = Flight(START, b"\1", b"\0", (0, -2, 0), "crash")
        visits = (positive, negative) * 3
        live = ((positive,) * 6, (negative,) * 6)
        peer = (visits, visits[::-1])
        for arm in (live, peer):
            self.assertEqual([sum(f.landed for f in pair) for pair in zip(*arm)], [1] * 6)
        self.assertEqual([sum(scoring.successes(slot) == 63 for slot in arm) for arm in (live, peer)],
                         [1, 0])

    def test_wrong_roster_grid_or_arm_fails_before_launch(self):
        bins = launches(HIGH)
        seeds = tuple(range(20))
        policy = wire()
        data = tuple((s, (policy, policy)) for s in seeds)
        with patch.object(scoring, "all_orders") as flights:
            for subjects, pairs, starts, fuel in (
                    (seeds, data[::-1], bins, scoring.FUEL), (seeds, data[:-1], bins, scoring.FUEL),
                    (seeds, data, bins[::-1], scoring.FUEL), ((1,) * 20, data, bins, scoring.FUEL),
                    (seeds, data, bins, dict(scoring.FUEL, offset=3)),
                    (seeds, ((0, (policy,)), *data[1:]), bins, scoring.FUEL)):
                with self.assertRaises(ValueError):
                    scoring.evaluate(Timer(), "NH01", subjects, pairs, starts, fuel)
            flights.assert_not_called()

    def test_scoring_module_has_no_solver(self):
        import ast
        source = ast.parse(Path(scoring.__file__).read_text(encoding="utf-8"))
        names = {n.module for n in ast.walk(source) if isinstance(n, ast.ImportFrom)}
        self.assertTrue(names.isdisjoint({"grid", "reverse", "pools", "world"}))
        for label in ("viable_actions", "minimum_fuel", "search", "once"):
            self.assertFalse(any(getattr(n, "id", None) == label or getattr(n, "arg", None) == label
                                 for n in ast.walk(source)))


class Arithmetic(unittest.TestCase):
    def test_exact_endpoints_and_opposite_unweighted_sign(self):
        self.assertEqual(LCM, 41760)
        self.assertEqual(WEIGHTS, (720, 348, 435, 580, 870))
        self.assertEqual(SPLIT, 4176000)
        self.assertEqual(DEN, 150336000)
        self.assertEqual(split((FULL, ZERO))["delta"], SPLIT)
        self.assertEqual(split((ZERO, FULL))["delta"], -SPLIT)
        row = split(((0, 2, 0, 0, 0), (0, 0, 0, 0, 1)))
        self.assertEqual(row["delta"], -174)

    def test_fractional_averaging_people_buckets_and_splits(self):
        rng = Random(150)
        raw, exact = [], Fraction(0)
        for _ in range(36):
            left, right = [0] * 5, [0] * 5
            for _ in range(20):
                for j, width in enumerate(WIDTHS):
                    a, b = rng.randrange(width+1), rng.randrange(width+1)
                    left[j] += a
                    right[j] += b
                    exact += Fraction(a-b, width * 5 * 20 * 36)
            raw.append((tuple(left), tuple(right)))
        panel = aggregate(raw)
        self.assertEqual(Fraction(panel["delta"], DEN), exact)
        self.assertEqual(sum(row["delta"] for row in panel["rows"]), panel["delta"])
        with self.assertRaises(ValueError):
            aggregate(raw[:-1])
        with self.assertRaises(ValueError):
            aggregate([((0,) * 4, ZERO)] + raw[1:])

    def test_gate_and_constant_panel(self):
        for x, call in ((0, "unresolved"), (1, "gain"), (-1, "loss")):
            result = decision([x] * 36, SPEC, Timer.check)
            self.assertTrue(result["no_variation"])
            self.assertEqual(result["bootstrap"]["interval"], [36*x, 36*x])
            self.assertEqual(result["decision"], call)
            self.assertEqual(result["bootstrap"]["ranks"], [1599, 62400])
            self.assertEqual(result["bootstrap"]["indices"], SPEC["resampling"]["indices_sha256"])

    def test_zero_tolerance_win_threshold_and_zero_endpoint(self):
        for n, call, reason in ((3, "unresolved", "inconclusive"), (26, "unresolved", "mean_only_no_replication"),
                                (27, "gain", "replicated")):
            result = decision([1] * n + [0] * (36-n), SPEC, Timer.check)
            self.assertFalse(result["no_variation"])
            self.assertEqual(result["signs"], [n, 36-n, 0])
            self.assertEqual((result["decision"], result["reason"]), (call, reason))
            self.assertEqual(result["bootstrap"]["interval"][0] == 0, n == 3)
        for bad in ([1] * 35, [True] * 36, [SPLIT+1] * 36, [.1] * 36):
            with self.assertRaises(ValueError):
                decision(bad, SPEC, Timer.check)


if __name__ == "__main__":
    unittest.main()
