"""Adversarial checks for pairing, resampling, path changes and attribution."""
from fractions import Fraction
from itertools import product
from random import Random
import unittest

from autocurriculum.orders.bootstrap import attach, bounds, draws, paired_vectors
from autocurriculum.orders.divergence import case, depart, differences, first_loss
from autocurriculum.orders.flight import ORDERS, RULES, TABLES, fly
from autocurriculum.orders.inputs import Policy
from autocurriculum.orders.paired import (CUMULATIVE, SCALE, SIZES, WEIGHTS, WIDTH, by_scope,
                                          envelope, flows, indices, ordinary, stress)
from autocurriculum.orders.replay import Accumulator, FULL, N_RULES, audit_positions
from autocurriculum.orders.sensitivity import omission
from autocurriculum.world import step


def policy(rows):
    return Policy(lambda h, v, f: min(f, 4), rows)


def independent_path(p, start, scope, order):
    """Literal legal-choice list and separate termination loop, no shared prefixes."""
    state = start
    commands, states, masks = [], [], []
    for t in range(24):
        h, v, f = state
        m = p.rows.get((h, v, min(f, 4)), 0)
        possible = [a for a in range(3) if a <= f and (not m or 2**a & m)]
        change = (scope == "both" or m and scope == "tie" or not m and scope == "empty")
        move = min(possible, key=lambda a: order.index(str(a))) if change else min(possible)
        commands.append(move)
        masks.append(m)
        states.append(state)
        v += move - 1
        state = max(h + v, 0), v, f - move
        if state[0] == 0:
            end = "soft" if v >= -1 else "crash"
            break
        if state[0] > 40:
            end = "escape"
            break
    else:
        end = "timeout"
    return bytes(commands), bytes(masks), state, end, states


class Branches(unittest.TestCase):
    def test_all_tiny_policies(self):
        # Every legal mask at both reachable, near-ground rows including absence.
        for start_mask, later_mask in product(range(8), repeat=2):
            p = policy({s: m for s, m in [((2, 0, 2), start_mask), ((1, -1, 2), later_mask)] if m})
            old = fly(p, (2, 0, 2))
            altered = differences(old)
            for i, rule in enumerate(RULES):
                candidate = independent_path(p, old.start, *rule)
                self.assertEqual(i in altered, candidate[0] != old.actions)
                actual = depart(p, old, rule, altered[i])[0] if i in altered else old
                self.assertEqual(candidate[:4], (actual.actions, actual.masks, actual.finish, actual.outcome))
                self.assertEqual(candidate[4], [x[1] for x in actual.positions()])

    def test_fresh_state_can_change_later_decisions(self):
        p = policy({(1, -1, 2): 4, (2, 0, 1): 3})
        issue = case(p, (2, 0, 2), "both", "102")
        self.assertEqual(issue["first"]["evidence"], "empty")
        self.assertEqual(issue["first"]["tick"], 1)
        self.assertEqual(issue["changed"]["moves"][1]["evidence"], "tie")
        self.assertNotEqual(issue["changed"]["moves"][1]["action"], issue["once"]["moves"][1]["action"])
        self.assertEqual(issue["changed"]["moves"][1]["state"], (2, 0, 1))
        self.assertEqual(issue["original"]["lost"], None)
        # A 1,0,1 landing is possible after the first burn. The second burn loses it.
        self.assertEqual(issue["changed"]["lost"], 2)
        self.assertEqual(issue["once"]["lost"], 3)

    def test_loss_before_branched_row(self):
        # The first burn is strict and removes all ways to land. A later empty
        # choice still has to be queried and reported, although it cannot save it.
        p = policy({(15, -4, 4): 2})
        item = case(p, (15, -4, 8), "both", "210")
        self.assertEqual(item["first"]["tick"], 2)
        self.assertEqual([item[k]["lost"] for k in ("original", "once", "changed")], [1, 1, 1])

    def test_left_and_fuel_rechecked(self):
        # Hover through the penultimate decision, coast into contact on the last.
        rows = {(1, 0, f): 2 for f in range(1, 5)}
        trace = fly(policy(rows), (1, 0, 23))
        self.assertEqual((len(trace.actions), trace.outcome), (24, "soft"))
        self.assertIsNone(first_loss(trace))
        late = fly(policy(rows), (1, 0, 24))
        self.assertEqual((len(late.actions), late.outcome), (24, "timeout"))
        self.assertEqual(first_loss(late), 24)
        self.assertEqual(fly(policy({}), (40, 1, 2), TABLES["empty", "210"]).outcome, "escape")
        self.assertEqual(step((1, -3, 0), 0, 1).outcome, "crash")

    def test_exact_scope_and_trajectory_identity(self):
        p = policy({(1, -1, 2): 4, (2, 0, 1): 3, (3, -1, 3): 1})
        points = [(0, 0, (2, 0, 2)), (0, 1, (3, -1, 3))]
        record = Accumulator("live", [42], points, False)
        for i, (_, _, start) in enumerate(points):
            baseline = fly(p, start)
            missed = record.observe(i, p, baseline, True, None)
            expected = 0
            for j, rule in enumerate(RULES):
                alternative = independent_path(p, start, *rule)
                expected += (alternative[3] != "soft") << j
                record.hits[j][0] += int(alternative[3] == "soft")
            self.assertEqual(missed, expected)
        record.covered.append(42)
        data = record.result()
        summary = flows(data, False)
        self.assertEqual(summary[0]["depart"], 0)
        self.assertGreater(sum(r["depart"] for r in summary), 0)
        data["hits"][1][0] += 1
        with self.assertRaises(ValueError):
            flows(data, False)

    def test_random_audit_not_conditioned_on_outcome(self):
        sample = audit_positions({"controls": {"fast_audit_seed": 2612271149}, "panels": {"SH": {"n": 36}}})
        self.assertEqual(len(sample), 36)
        self.assertTrue(all(len(row) == 128 and max(row) < 7100 for row in sample.values()))
        self.assertNotEqual(sample["SH01"], sample["SH02"])


class Pairing(unittest.TestCase):
    def test_macro_and_coincident_positions(self):
        record = dict(checks=dict(flights=2*WIDTH), firm=[], misses=[[0, FULL], [WIDTH-1, 1],
                                                                    [WIDTH+CUMULATIVE[0], 1 << 3]])
        hits = [[2*n for n in SIZES] for _ in RULES]
        for row in hits:
            row[0] -= 1
        hits[0][4] -= 1
        hits[3][1] -= 1
        record["hits"] = hits
        score = ordinary(record, 2)
        self.assertEqual(Fraction(score[0][0], SCALE), 1 - Fraction(1, 535) - Fraction(1, 175))
        self.assertEqual(score[0][1], SCALE)
        self.assertEqual(score[3][1], SCALE - WEIGHTS[1])
        self.assertEqual(sum(score[1]) - sum(score[0]), WEIGHTS[4])
        for bad in ([[0, 0]], [[0, -1]], [[710, 1]], [[1, 1], [1, 1]], [[0, 1 << 16]]):
            with self.assertRaises(ValueError):
                ordinary(dict(record, misses=bad), 2)

    def test_same_student_intersection(self):
        record = dict(checks=dict(flights=6), firm=[1, 1, 0], misses=[[1, FULL], [2, FULL]],
                      hits=[[2, 2, 1, 0] for _ in RULES])
        panel = stress(record, 3)
        self.assertEqual(panel[0], [[1, 0, 0, 0], [0, 1, 0, 0], [1, 1, 1, 0]])
        record["hits"][1][3] = 1
        with self.assertRaises(ValueError):
            stress(record, 3)

    def test_paired_common_minimum(self):
        # Separate minima would give +2. The paired worst rule gives -3.
        a = [10, 5, 9, 9, 9, 9]
        b = [3, 8, 9, 8, 8, 8]
        out = envelope([{"delta": x-y} for x, y in zip(a, b)])
        self.assertEqual((out["minimum"], out["maximum"], out["movement"]), (-3, 7, 10))
        self.assertEqual(out["worst"], ["021"])
        self.assertEqual(out["reversals"], ["021"])
        self.assertEqual(out["zero"], ["102"])
        self.assertEqual(out["epsilon"], [7, 10])
        self.assertNotEqual(out["minimum"], min(a)-min(b))

    def test_threshold_boundaries(self):
        for vals, category, eps in (([1]*6, "positive_throughout", None),
                                    ([3, 0, 1, 1, 1, 2], "tie_at_one", [1, 1]),
                                    ([0, 1, -1, 0, 0, 0], "not_applicable", None),
                                    ([-2, -1, 1, 1, 0, 0], "not_applicable", None)):
            result = envelope([{"delta": v} for v in vals])
            self.assertEqual((result["deployment"], result["epsilon"]), (category, eps))

    def test_disjoint_scopes_and_residual(self):
        rows = [dict(delta=10)] * N_RULES
        rows[indices("both")[1]] = dict(delta=17)
        rows[indices("empty")[1]] = dict(delta=12)
        rows[indices("tie")[1]] = dict(delta=11)
        grouped = by_scope(rows)
        self.assertEqual(grouped["both"]["rows"][1]["interaction"], 4)
        self.assertEqual(len(set().union(*(indices(s) for s in ("empty", "tie", "both")))), 16)

    def test_drop_repeated_launch_once_from_each_bucket(self):
        # 36 partitions with the identical synthetic pool; the only net win is
        # the first B5 start. Deleting it erases the edge everywhere.
        pools = [[(b, i, 0) for i in range(n)] for b, n in enumerate(SIZES)]
        name_map = {f"SH{i+1:02}": pools for i in range(36)}
        a = [20*n for n in SIZES]
        b = a[:]
        b[-1] -= 1
        part = {"live": dict(hits=[a], misses=[]), "peer": dict(hits=[b], misses=[[WIDTH-35, 1]])}
        result = omission(dict.fromkeys(name_map, part), name_map, 0, {"delta": WEIGHTS[4]*36}, lambda: None)
        self.assertEqual(result["low"]["effect"], "0")
        self.assertEqual(result["low"]["copies"], 36)
        self.assertEqual(Fraction(result["high"]["effect"]), Fraction(1, 20*5*34))


class JointResampling(unittest.TestCase):
    def setUp(self):
        self.spec = dict(seed=974, size=3, draws=100, family=6, simultaneous=[1, 98], positive_splits=3)
        self.rows = [dict(split=v) for v in ([1, 2, 3], [-1, -2, -3], [2, 2, 2], [0, 0, 0], [3, 3, 0], [1, 2, 3])]
        for row in self.rows:
            v = row["split"]
            row["signs"] = [sum(x > 0 for x in v), v.count(0), sum(x < 0 for x in v)]

    def test_reuse_before_sorting(self):
        ix = list(draws(self.spec, lambda: None))
        rng = Random(974)
        self.assertEqual(ix, [bytes(rng.choices([0, 1, 2], k=3)) for _ in range(100)])
        out = list(paired_vectors(self.rows, ix))
        self.assertTrue(all(a == -b == f and c == 6 and d == 0 for a, b, c, d, e, f in out))
        intervals, _ = bounds(self.rows, self.spec, ix)
        self.assertEqual(intervals, [[sorted(v)[1], sorted(v)[98]] for v in zip(*out)])
        with self.assertRaises(ValueError):
            bounds(self.rows[:-1], self.spec, ix)
        with self.assertRaises(ValueError):
            bounds(self.rows, self.spec, ix[:-1])

    def test_gate_requires_every_order_and_practice(self):
        ix = list(draws(self.spec, lambda: None))
        table = dict(rows=self.rows)
        attach(table, self.spec, ix, True)
        self.assertFalse(table["all_supported"])
        self.assertEqual([r["direction"] for r in self.rows],
                         ["gain", "loss", "gain", "unresolved", "unresolved", "gain"])
        table = dict(rows=[self.rows[0].copy() for _ in ORDERS])
        attach(table, self.spec, ix, False)
        self.assertFalse(table["all_supported"])
        attach(table, self.spec, ix, True)
        self.assertTrue(table["all_supported"])
        self.assertGreater(table["lower"], 0)
