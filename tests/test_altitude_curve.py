"""Sequential masks and transition counts for the optional fixed-student high curve."""

import unittest

from autocurriculum.altitude.curve import Curve, frame_score
from autocurriculum.altitude.independent import PRIORITIES, fly, frame
from autocurriculum.altitude.scoring import all_orders, successes
from autocurriculum.orders.inputs import Policy, checked_frames
from autocurriculum.precision.policies import STEPS, pack
from tools.altitude_boundaries import MAPPING, PATH, synthetic


def changing():
    """Four full plateaus separated by a missing row or tie. The final one lasts five frames."""
    raw = []
    for t, step in enumerate(STEPS):
        q = []
        if t:
            masks = (2 if 3 <= t < 6 or 7 <= t < 10 or 11 <= t < 15 or t >= 16 else 6,
                     1, 2, 4, 4, 4, 4)
            for s, m in zip(PATH, masks):
                q.append([*s[:2], MAPPING(*s), *(1 if m & 1 << i else -1 for i in range(3))])
        raw.append(dict(step=step, q=q))
    return pack(raw)


def control(denominator, marks, people=1):
    arm = dict(weighted_success=sum(w for m, w in marks if m == 63),
               weighted_zero=sum(w for m, w in marks if m == 0))
    keys = ("012", "021", "102", "120", "201", "210")
    orders = {k: dict(live=sum(w for m, w in marks if m & (1 << j))) for j, k in enumerate(keys)}
    return dict(accounts=dict(denominator=denominator, arms=dict(live=arm), people=people,
                              positions=len(marks)), orders=orders)


class Checkpoints(unittest.TestCase):
    def test_large_bucket_lanes_and_intersection(self):
        # The high-grid maximum is 120. Test up to the packing limit.
        for n in (1, 48, 58, 72, 96, 120, 255):
            self.assertEqual(frame_score((bytes([63])*n,), (3,)), [3*n]*8)
            self.assertEqual(frame_score((bytes([0])*n,), (1,)), [0]*8)
        self.assertEqual(frame_score((bytes([1, 62]),), (7,)), [0, 14, 7, 7, 7, 7, 7, 7])
        for words in (bytes([63])*256, b"", bytes([64])):
            with self.assertRaises(ValueError):
                frame_score((words,), (1,))

    def test_compare_all_frames_with_independent_reader(self):
        starts = ((PATH[0],), (PATH[1], PATH[2]), (PATH[-1],), ((22, -2, 8),), ((24, -1, 24),))
        curve = Curve(starts, MAPPING)
        text = changing()
        curve.student(15, text, lambda: None)
        for j, _ in enumerate(STEPS):
            dense = frame(text, j)
            ending = []
            for k, group in enumerate(starts):
                for state in group:
                    mask = sum(1 << i for i, order in enumerate(PRIORITIES)
                               if fly(dense, state, order).outcome == "soft")
                    ending.append((mask, curve.weights[k]))
                    if j == 20:
                        curve.confirm(state, mask)
            target = control(10, ending)
            counts = target["accounts"]["arms"]["live"]
            expected = [counts["weighted_success"], 10-counts["weighted_zero"],
                        *(x["live"] for x in target["orders"].values())]
            self.assertEqual(curve.values[j], expected)
        result = curve.finish(target, "live")
        self.assertEqual(result["flights"], 21*6*6)
        self.assertGreater(result["frames"][6]["loss"], 0)
        self.assertGreater(result["frames"][16]["gain"], 0)
        self.assertEqual(result["frames"][16]["first"], 0)
        self.assertEqual(result["captures"]["all_last_five"], result["frames"][-1]["all_six"])

    def test_ever_last_five_and_final_only(self):
        points = tuple((s,) for s in PATH[:5])
        curve = Curve(points, MAPPING)
        curve.students = 1
        captures = ({2}, {16, 17, 18, 19, 20}, {20}, set(), {1, 19, 20})
        results = []
        for t in range(21):
            result = [bytes([63 if t in steps else 1]) for steps in captures]
            results.append(result)
            curve.values[t] = frame_score(result, (1,)*5)
        curve.add(results)
        final = []
        for group, values in zip(points, results[-1]):
            curve.confirm(group[0], values[0])
            final.append((values[0], 1))
        out = curve.finish(control(5, final), "live")
        self.assertEqual(out["captures"], dict(ever_all=4, all_last_five=1, ever_then_missed_final=1,
                                               new_at_final=1))

    def test_no_averaging_over_missing_or_different_endpoint(self):
        fixture = synthetic(6, 1)[2]
        starts = tuple((s,) for s in PATH[:5])
        curve = Curve(starts, MAPPING)
        curve.student(77, fixture, lambda: None)
        with self.assertRaises(ValueError):
            curve.student(78, fixture, lambda: None)
        with self.assertRaises(ValueError):
            curve.confirm(PATH[0], 63)

    def test_repeat_initial_empty_frame_with_another_student(self):
        starts = tuple((s,) for s in PATH[:5])
        curve = Curve(starts, MAPPING)
        values = None
        for seed, text in enumerate((changing(), synthetic(2, 2)[2], synthetic(0, 1)[2])):
            curve.student(seed, text, lambda: None)
            student = Policy(MAPPING, checked_frames(text, lambda: None)[-1])
            for group in starts:
                curve.confirm(group[0], successes(all_orders(student, group[0])))
            if seed == 0:
                values = list(curve.values[0])
            else:
                self.assertEqual(curve.values[0], [(seed+1)*v for v in values])


if __name__ == "__main__":
    unittest.main()
