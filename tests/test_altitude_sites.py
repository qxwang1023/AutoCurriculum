"""A first loss can have more than one witness, or a different time on each arm."""

from copy import deepcopy
import unittest

from autocurriculum.altitude.loss import Loss
from autocurriculum.altitude.sites import JointSites, earliest
from tools.altitude_paths import all_sites, joint_sites


ONE = Loss(1, (24, -3, 9), 0, 1, 1, (21, -3, 8), "", "absent", 9, 9)
TWO = Loss(1, (24, -3, 9), 0, 2, 1, (22, -2, 7), "", "absent", 9, 8)
LATE = Loss(2, (20, -4, 9), 4, 2, 1, (17, -3, 7), "", "exact", 9, 8)
ABSENT = "first/absent/absent"
UNIQUE = "later/unique/exact"


def data():
    shared = dict(neither=[2, 10, 1, 3], by={})
    timing = dict(arms={})
    for arm, first, later in (("live", 3, 7), ("peer", 7, 3)):
        ticks = shared["by"][arm+"_tick"] = {str(i): [0]*4 for i in range(25)}
        for idx, w in enumerate((first, later),1):
            ticks[str(idx)] = [1, w, int(w == 3), w if w == 3 else 0]
        timing["arms"][arm] = dict(earliest_units={ABSENT:60*first, UNIQUE:60*later})
    seen = JointSites()
    # First position. The four earliest orders contribute 15 each, not six times 60.
    seen.add((0, 0), ([LATE, LATE, ONE, ONE, TWO, TWO], [LATE]*6), 3)
    # Only two orders succeed on the peer arm in the second position.
    seen.add((0, 3), ([LATE]*6, [None, None, ONE, ONE, TWO, TWO]), 7)
    seen.add((63, 0), ([None]*6, [LATE]*6), 123)
    seen.add((63, 63), ([None]*6, [None]*6), 456)
    return seen, shared, timing


def projection(seen, shared, timing):
    return dict(bands=dict(high=dict(timing=timing)),
                exploration=dict(shared=shared, sites=seen.finish(shared, timing)))


class Locations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.possible = all_sites(lambda: None)

    def test_exact_sites_and_order_ties(self):
        panel = projection(*data())
        result = panel["exploration"]["sites"]
        self.assertEqual(result["rows"], [
            [1, 24, -3, 9, 1, 90, 210, 90, 0],
            [1, 24, -3, 9, 2, 90, 210, 90, 0],
            [2, 20, -4, 9, 2, 420, 180, 0, 180],
        ])
        self.assertEqual(result["by_row"], {ABSENT:[180,420,180,0], UNIQUE:[420,180,0,180]})
        ranked = joint_sites(panel, self.possible)
        self.assertEqual(ranked["live"]["top"][0], [2, 20, -4, 9, 2, 420])
        self.assertEqual(ranked["peer"]["top"][0], [1, 24, -3, 9, 1, 210])
        self.assertEqual(ranked["peer_zero"], dict(sites=1, units=180, top=[[2,20,-4,9,2,180]]))

    def test_no_simultaneous_failure(self):
        seen, shared, timing = data()
        shared["neither"] = [0]*4
        for group in shared["by"].values():
            for key in group:
                group[key] = [0]*4
        panel = projection(JointSites(), shared, timing)
        self.assertTrue(all(v == dict(sites=0, units=0, top=[]) for v in joint_sites(panel,self.possible).values()))
        with self.assertRaises(ValueError):
            seen.finish(shared, timing)

    def test_all_orders_tied_at_the_first_failure_share_one_position(self):
        for n in range(1, 7):
            events = [LATE]*(6-n)+[TWO]*n
            self.assertEqual(earliest(events), [TWO]*n)
            sample = JointSites()
            sample.add((0,0), (events, list(reversed(events))), 13)
            self.assertEqual(dict(sample.places), {(1,24,-3,9,2):[60*13]*4})
        with self.assertRaises(ValueError):
            earliest([None]*6)
        with self.assertRaises(ValueError):
            sample.add((0,0), ([None]*6, [TWO]*6), 3)
        with self.assertRaises(ValueError):
            sample.add((1,0), ([TWO]*6, [TWO]*6), 3)

    def test_reader_rejects_a_safe_edge_and_a_forged_margin(self):
        expected = projection(*data())
        for index, value in ((0, 3), (4, 0), (5, 91), (6, True), (7, 91), (8, 12)):
            panel = deepcopy(expected)
            panel["exploration"]["sites"]["rows"][0][index] = value
            with self.subTest(column=index), self.assertRaises(ValueError):
                joint_sites(panel, self.possible)
        for a in (0, 1, 2):
            panel = deepcopy(expected)
            rows = panel["exploration"]["sites"]
            if a == 0:
                rows["by_row"][ABSENT][0] += 1
            elif a == 1:
                rows["rows"].reverse()
            else:
                rows["rows"].append(rows["rows"][-1])
            with self.assertRaises(ValueError):
                joint_sites(panel, self.possible)

    def test_writer_detects_unpaired_entries(self):
        for k in ("earliest", "total", "subset", "label"):
            seen, shared, timing = data()
            if k == "earliest":
                shared["by"]["live_tick"]["2"][1] += 1
            elif k == "total":
                shared["neither"][1] -= 1
            elif k == "subset":
                seen.places[(1,24,-3,9,1)][2] += 1
            else:
                timing["arms"]["peer"]["earliest_units"][UNIQUE] -= 1
            with self.assertRaises(ValueError):
                seen.finish(shared, timing)
