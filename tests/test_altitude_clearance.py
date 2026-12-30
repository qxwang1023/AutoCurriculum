"""Algebraic landing times, boundary cases and the effect of a single action on slack."""

from dataclasses import replace
from itertools import product
import unittest

from autocurriculum.altitude import clearance as c
from autocurriculum.altitude.duration import distances, pressure
from autocurriculum.altitude.loss import Loss
from autocurriculum.pools import minimum_fuel
from autocurriculum.world import step
from tools.altitude_clearance import witness


class Envelope(unittest.TestCase):
    def test_all_unconstrained_shortest_paths(self):
        paths = distances()
        n = 0
        for h, v in product(range(1, 41), range(-32, 32)):
            value = c.minimum(h,v)
            self.assertEqual(value is None, (h,v) not in paths)
            if value:
                t, f = value
                self.assertEqual((t,f), (paths[h,v], minimum_fuel(h,v)))
                self.assertTrue(c.possible(h,v,f,t))
                self.assertFalse(c.possible(h,v,f,t-1))
                self.assertFalse(c.possible(h,v,f-1,t))
                actual = witness(h, v)
                self.assertEqual((len(actual), sum(actual)), value)
                n += 1
        self.assertEqual(n, 528)

    def test_both_triangle_equalities_and_rounding_at_a_square(self):
        for speed in range(2,10):
            coast = speed*(speed-1)//2
            self.assertIsNone(c.minimum(coast-1,-speed))
            self.assertEqual(c.minimum(coast,-speed), (speed-1, 2*(speed-1)))
            self.assertIsNotNone(c.minimum(40-coast,speed))
            self.assertIsNone(c.minimum(41-coast,speed))
        self.assertEqual([c.minimum(x,0) for x in [24,25,26]], [(9,8),(9,8),(10,9)])
        self.assertEqual(c.minimum(1,0), (1,0))
        self.assertIsNone(c.minimum(0,-1))
        self.assertIsNone(c.minimum(41,0))

    def test_bad_clock_cannot_be_squared(self):
        self.assertFalse(c.possible(1,9,24,1))
        with self.assertRaisesRegex(ValueError, "negative time"):
            c.margin(1,9,24,1)
        self.assertTrue(c.possible(1,0,0,1))
        self.assertEqual(c.classify((1,0,0),1,0),(None,None,None))
        with self.assertRaises(ValueError):
            c.classify((1,0,0),1,1)
        with self.assertRaises(ValueError):
            c.classify((1,-3,20),24,2)

    def test_fuel_time_slack_and_altitude_slack_differ(self):
        state = 24,-4,10
        self.assertEqual(c.minimum(*state[:2]), (7,10))
        self.assertEqual(c.margin(*state,24),2)
        for a, cost in enumerate([0,2,4]):
            after = step(state,a,24)[0]
            self.assertEqual(c.verify_charge(state,24,a,after), (2,cost))
        self.assertEqual(c.classify(state,24,2), ("fuel",0,1))
        self.assertEqual(c.classify(state,7,2), ("both",1,1))
        self.assertEqual(c.classify((24,-4,11),7,2), ("time",1,0))
        self.assertEqual(c.classify((24,-4,11),24,2), (None,0,0))

    def test_zero_thrust_can_lose_braking_space_at_unchanged_fuel_margin(self):
        start = (6,-3,8)
        after = step(start,0,24)[0]
        self.assertEqual(after, (2,-4,8))
        self.assertEqual(c.margin(*start,24), c.margin(*after,23))
        self.assertEqual(c.classify(start,24,0), ("braking",None,None))
        self.assertEqual(c.classify((1,-2,2),24,0), ("contact",None,None))
        self.assertEqual(c.classify((38,1,24),24,2), ("climb",None,None))
        self.assertEqual(c.classify((40,0,24),24,2), ("ceiling",None,None))

    def test_limiter_difference_is_invariant_even_at_contact(self):
        for v,f,t in product(range(-9,10),range(25),[1,3,7,24]):
            for a in range(min(f,2)+1):
                self.assertEqual(c.limiting(v,f,t), c.limiting(v+a-1,f-a,t-1))

    def test_refuse_misidentified_edge_or_deficit(self):
        start = (24,-4,10)
        lost = Loss(1,start,6,2,3,(21,-3,8),"","exact",10,9)
        params = pressure(start,lost)
        self.assertEqual(c.check_loss(start,lost,params), "fuel")
        for change in (dict(barrier="time"), dict(fuel_short=0), dict(time_short=1)):
            with self.assertRaises(ValueError):
                c.check_loss(start,lost,replace(params,**change))
        for change in (dict(after=(21,-3,9)), dict(thrust=0), dict(need=11)):
            with self.assertRaises(ValueError):
                c.check_loss(start,replace(lost,**change),params)


if __name__ == "__main__":
    unittest.main()
