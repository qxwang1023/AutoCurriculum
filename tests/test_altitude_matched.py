"""Height comparisons are paired by student, speed and launch, never inferred from marginal rates."""

from copy import deepcopy
from fractions import Fraction
from itertools import product
from types import SimpleNamespace
import unittest

from autocurriculum.altitude import matched
from autocurriculum.altitude.grid import BRIDGE, HIGH, launches
from autocurriculum.pools import minimum_fuel


def bands():
    return {"bridge": launches(BRIDGE), "high": launches(HIGH)}


def panel(n, masks):
    tracker = matched.Matched(bands())
    margins = [{}, {}]
    for state in tracker.keys:
        margins[int(state[0] >= 21)][state] = SimpleNamespace(n=n, live=0, peer=0, both=0)
    for i in range(n):
        tracker.begin(i)
        for state, bucket in reversed(tuple(tracker.keys.items())):
            h, v, f = state
            a, b = masks(i, h, v, f)
            q = margins[int(h >= 21)][state]
            q.live += a == 63
            q.peer += b == 63
            q.both += a == b == 63
            tracker.observe(bucket, state, (a, b))
        tracker.end(i)
        if tracker.current or tracker.seed is not None:
            raise AssertionError("retained student outcomes")
    return tracker, margins


class Grid(unittest.TestCase):
    def test_common_grid_and_omitted_edges(self):
        keys, groups = matched.design(bands())
        self.assertEqual([len(g) for g in groups], [14,30,24,18,12])
        self.assertEqual(matched.WEIGHTS, (180,84,105,140,210))
        for i in range(2):
            selected = {state for g in groups for controls in g for state in controls[i]}
            self.assertEqual(len(selected), 8*98)
            self.assertEqual({x for x in keys.keys()-selected if x[0] > 20},
                             {(21,-2,8 if i == 0 else 24), (22,-2,8 if i == 0 else 24)})
        for index, bucket in enumerate(groups):
            for fixed, adjusted in bucket:
                self.assertEqual({s[1] for s in fixed+adjusted},{fixed[0][1]})
                self.assertEqual({s[2] for s in fixed}, {fixed[-1][2]})
                self.assertEqual({s[2]-minimum_fuel(*s[:2]) for s in adjusted},
                                 {fixed[-1][2]-minimum_fuel(*fixed[-1][:2])})
                self.assertEqual({keys[p] for p in adjusted}, {index})
                self.assertEqual(fixed[-2:],adjusted[-2:])

    def test_reject_incomplete_or_swapped_launches(self):
        original = bands()
        for mode in ("swap","delete","duplicate","labels"):
            obj = {k:[list(g) for g in rows] for k, rows in original.items()}
            high = obj["high"]
            if mode == "swap":
                high[0][0], high[4][0] = high[4][0], high[0][0]
            elif mode == "delete":
                high[0].pop()
            elif mode == "duplicate":
                high[1][0] = high[1][1]
            else:
                obj["bridge"],obj["high"] = obj["high"],obj["bridge"]
            with self.assertRaises(ValueError):
                matched.design(obj)

    def test_partial_or_wrong_student_is_never_an_implicit_failure(self):
        tracker = matched.Matched(bands())
        start, bucket = next(iter(tracker.keys.items()))
        with self.assertRaises(ValueError):
            tracker.observe(bucket,start,(0,0))
        tracker.begin(1)
        for bad in ((-1,0), (0,64), (True, True), (0,)):
            with self.assertRaises(ValueError):
                tracker.observe(bucket,start,bad)
        tracker.observe(bucket,start,(0,0))
        with self.assertRaises(ValueError):
            tracker.observe(bucket,start,(0,0))
        with self.assertRaises(ValueError):
            tracker.end(1)
        with self.assertRaises(ValueError):
            tracker.begin(2)
        for state, j in tracker.keys.items():
            if state != start:
                tracker.observe(j,state,(63,0))
        with self.assertRaises(ValueError):
            tracker.end(2)
        tracker.end(1)
        with self.assertRaises(ValueError):
            tracker.begin(1)
        with self.assertRaises(ValueError):
            tracker.finish({}, {}, people=1)


class Trajectories(unittest.TestCase):
    def test_all_256_binary_profiles(self):
        for bits in product([0,1],repeat=8):
            frequency = [[0,0] for _ in range(256)]
            frequency[int("".join(map(str,bits[::-1])),2)] = [2,174]
            obj = matched.reduce_paths(frequency,2,174)
            self.assertEqual([r["success"] for r in obj["heights"]],[x*174 for x in bits])
            for i, item in enumerate(obj["heights"][1:]):
                self.assertEqual(item["lost"], 174*int(bits[i] > bits[i+1]))
                self.assertEqual(item["gained"],174*int(bits[i] < bits[i+1]))
            self.assertEqual(obj["any_rise"],174*int(list(bits) != sorted(bits, reverse=True)))
            self.assertEqual(obj["never"],174*int(not any(bits)))
            self.assertEqual(obj["always"],174*int(all(bits)))

    def test_equal_marginals_can_hide_different_histories(self):
        def alternate(student, height, v, f):
            return 63 if (student+height)%2 else 62, 63 if student else 31

        tracker, margins = panel(2,alternate)
        data = tracker.finish(*margins,people=2)
        self.assertEqual(data["denominator"], 25200)
        for mode in ("fuel","slack"):
            a, b = data[mode]["live"], data[mode]["peer"]
            self.assertEqual(a["any_rise"],25200)
            self.assertEqual(b["any_rise"],0)
            self.assertEqual(b["always"],b["never"])
            for side in (a,b):
                self.assertEqual([r["success"] for r in side["heights"]],[12600]*8)
            self.assertEqual([r["lost"] for r in b["heights"][1:]],[0]*7)
            self.assertEqual([r["gained"] for r in a["heights"][1:]],[12600]*7)
        damaged = deepcopy(margins)
        damaged[1][24,-4,24].live = 0
        with self.assertRaises(ValueError):
            tracker.finish(*damaged,people=2)

    def test_two_alignment_estimands_with_direct_fractions(self):
        def rule(i,h,v,f):
            return (63 if f > 12+i else 1, 63 if f-minimum_fuel(h,v) >= 3*i else 0)

        tracker, margins = panel(4,rule)
        obj = tracker.finish(*margins,people=4)
        d = obj["denominator"]
        for label in ("fuel","slack"):
            result = obj[label]
            invariant = "live" if label == "fuel" else "peer"
            self.assertEqual(result[invariant]["always"]+result[invariant]["never"], d)
            for t, h in enumerate(range(17,25)):
                for a, side in enumerate(("live","peer")):
                    direct = Fraction()
                    for bucket in bands()["high"]:
                        anchors = [s for s in bucket if s[0] == 24]
                        values = []
                        for _,v,reference in anchors:
                            f = reference if label == "fuel" else reference+minimum_fuel(h,v)-minimum_fuel(24,v)
                            values.extend(rule(i,h,v,f)[a] == 63 for i in range(4))
                        direct += Fraction(sum(values), 5*len(values))
                    self.assertEqual(direct, Fraction(result[side]["heights"][t]["success"],d))


if __name__ == "__main__":
    unittest.main()
