"""Small deterministic counterexamples for the diagnostic action search."""
from fractions import Fraction
import unittest

from tools.orders_shortcuts import (DECISIONS, FRAME, SCALE, advance, choices, departures,
                                   play, scaled, scheduled, shortest)


class Shortcuts(unittest.TestCase):
    def test_required_count_is_not_capped_at_two(self):
        origin = (3,-1,3)
        empty = lambda *p: 0
        path = ((1,1),(2,1),(3,1))
        best,visits = shortest(origin,empty,2,True,3,lambda:None)
        self.assertEqual(best,path)
        self.assertGreater(visits,3)
        self.assertTrue(scheduled(origin,empty,2,best))
        with self.assertRaises(ValueError):
            shortest(origin,empty,2,True,2,lambda:None)
        for i in range(3):
            self.assertFalse(scheduled(origin,empty,2,path[:i]))

    def test_reached_row_and_late_choice(self):
        origin = (2,0,1)
        empty = lambda *p: 0
        path,_ = shortest(origin,empty,2,True,2,lambda:None)
        self.assertEqual(path,((2,1),))
        self.assertFalse(scheduled(origin,empty,2,((1,1),)))
        self.assertEqual(choices((1,-1,1),lambda *p:2,2),(1,1))
        self.assertFalse(scheduled(origin,empty,2,()))
        full = play(origin,{},lambda *p:p,FRAME,DECISIONS[2])
        self.assertEqual(departures(origin,full),((1,1),))

    def test_unused_duplicate_wrong_and_infeasible(self):
        for path in (((1,1),(3,1)), ((1,1),(1,1)), ((1,0),), ((1,2),)):
            with self.assertRaises(ValueError):
                scheduled((1,-1,1),lambda *p:0,2,path)
        with self.assertRaises(ValueError):
            choices((1,-1,1),lambda *p:4,2)
        with self.assertRaises(ValueError):
            advance((1,-1,0),1,1)
        self.assertEqual(advance((1,-1,1),1,24),(None,True))
        self.assertEqual(advance((2,-1,1),1,24),(None,False))

    def test_whole_scaled_values(self):
        self.assertEqual(scaled((2,-1,1),(Fraction(-1,9),1,Fraction(-2,34))),
                         (str(17*SCALE//9),"0",str(16*SCALE//17)))
        with self.assertRaises(ValueError):
            scaled((1,),(Fraction(1,107),))
