"""Fuel grouping never changes the action set or consumes a sealed observation."""
from unittest import TestCase

from autocurriculum.adapt.decoding import row_function
from autocurriculum.adapt.fit import fit, observed_minima, old_boundary
from autocurriculum.feedback.learner import classifier
from autocurriculum.precision.policies import Frozen, pack, unpack, verify, STEPS


def counts(a, wins=1, clean=0):
    row = [0]*12
    row[4*a:4*a+4] = [wins+1, wins, clean, clean]
    return row


class EmpiricalFuelTests(TestCase):
    def setUp(self):
        self.samples = {
            (15, -4, 8): counts(0, 4, 1),
            (15, -4, 9): counts(1, 2, 0),
            (15, -4, 11): counts(2, 3, 3),
            (14, -3, 7): counts(0, 2, 1),
            (6, -2, 4): counts(1, 2, 1),
            (6, -2, 6): counts(2, 2, 1),
        }

    def test_training_only_minima_and_limits(self):
        self.assertEqual(observed_minima(self.samples)[15, -4], [8, 9, 11])
        self.assertEqual(observed_minima(self.samples, clean=True)[15, -4], [8, None, 11])
        self.assertEqual(old_boundary(15, -4), 8)
        self.assertEqual(fit(self.samples)["cuts"], [[15, -4, 9]])
        self.assertEqual(fit(self.samples, direction="down")["cuts"], [])
        self.assertEqual(fit(self.samples, support=3, radius=3)["cuts"], [[15, -4, 11]])
        self.assertEqual(fit(self.samples, criterion="all", radius=2)["cuts"], [[15, -4, 10]])
        self.assertEqual(fit(self.samples, criterion="second")["cuts"], [[6, -2, 5], [15, -4, 9]])
        self.assertEqual(fit(self.samples), fit(dict(reversed(list(self.samples.items())))))
        with self.assertRaises(ValueError):
            fit(self.samples, clean=1)
        with self.assertRaises(ValueError):
            fit(self.samples, radius=0)

    def test_named_groups_and_all_legal_states(self):
        spec = fit(self.samples)
        group, decode = classifier(spec), row_function(spec)
        self.assertEqual([group(15, -4, f) for f in range(11)], [0,1,2,3,4,4,4,4,4,5,5])
        for h in range(1, 41):
            for v in range(-32, 32):
                ids = [group(h, v, f) for f in range(25)]
                self.assertEqual(ids, [decode(h, v, f) for f in range(25)])
                self.assertEqual(ids, sorted(ids))
                self.assertTrue(all(min(f, 2) == min(i, 2) for f, i in enumerate(ids)))
        with self.assertRaises(ValueError):
            classifier(dict(spec, cuts=[[1, -1, 4], [1, -1, 5]]))
        with self.assertRaises(ValueError):
            classifier(dict(spec, cuts=[[1, -1, 1]]))

    def test_ties_and_unvisited_rows_on_both_sides(self):
        spec = fit(self.samples)
        rows = [[15, -4, 4, .3, .3, .1], [15, -4, 5, 0., 0., 1.]]
        frames = [dict(step=t, q=rows if t else []) for t in STEPS]
        blob = pack(frames)
        verify(frames, blob)
        decoded = unpack(blob)
        first = Frozen(row_function(spec), decoded[0])
        last = Frozen(row_function(spec), decoded[-1])
        self.assertEqual(first.mask((15, -4, 8)), 0)
        self.assertEqual(last.mask((15, -4, 8)), 3)
        self.assertEqual(last.greedy((15, -4, 8)), 0)
        self.assertEqual(last.greedy((15, -4, 9)), 2)
