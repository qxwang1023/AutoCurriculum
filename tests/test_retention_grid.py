"""An oracle for every binary nine-frame history on three nested test grids."""
from itertools import product
from unittest import TestCase

from autocurriculum.orders.inputs import Unknown
from autocurriculum.retention.grid import compare, extra_indices
from autocurriculum.retention.timeline import timeline, trapezoid


class SamplingGridTests(TestCase):
    def test_hidden_failure_in_the_hand_example(self):
        path = timeline([1,0,1,1,1])
        self.assertEqual(list(extra_indices(path,2)),[0])
        self.assertEqual(compare(path.retained,[1,0,0],2),
                         dict(original=5,sampled=6,coarse=8,hidden=2,integration=1,total=3))

    def test_every_schedule_on_nine_frames(self):
        for row in product((0,1), repeat=9):
            path=timeline(row)
            for s in (2,4,8):
                apparent=[min(row[i::s]) for i in range(0,9,s)]
                extra=[u-v for u,v in zip(apparent,path.retained[::s],strict=True)]
                self.assertEqual(list(extra_indices(path,s)),[j*s for j,x in enumerate(extra) if x])
                comparison=compare(path.retained,extra,s)
                self.assertEqual(comparison["original"],16*trapezoid(path.retained))
                self.assertEqual(comparison["sampled"],16*trapezoid(path.retained[::s]))
                self.assertEqual(comparison["coarse"],16*trapezoid(apparent))
                self.assertGreaterEqual(comparison["hidden"],0)
                self.assertEqual(comparison["total"],comparison["hidden"]+comparison["integration"])

    def test_missing_endpoint_and_spurious_terminal_increase(self):
        with self.assertRaises(Unknown):
            extra_indices(timeline([1]*9),3)
        with self.assertRaises(Unknown):
            compare([0,1,1],[0,1],2)
