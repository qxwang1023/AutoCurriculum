"""Hand-checked small examples for the post hoc joint row diagnostic."""
from collections import Counter
from itertools import product
from random import Random
import unittest

from tools.orders_joint import counts, empirical, leaders, masks, minimum_set, parts, signed, WIDTH


class Joint(unittest.TestCase):
    def test_counts_are_signs_not_positive_means(self):
        data = [(2,-1,3),(-2,3,1),(0,1,2),(1,1,1)]
        flags = masks(data)
        self.assertEqual(flags,[(1,0,1),(0,1,1),(0,1,1),(1,1,1)])
        self.assertEqual(counts(flags),(2,1))
        self.assertEqual(counts([flags[i] for i in (1,1,2,3)]),(1,1))
        self.assertEqual(counts([flags[i] for i in (0,0,0,3)]),(1,1))
        self.assertEqual(counts([flags[i] for i in (0,0,1,1)]),(2,0))

    def test_movement_and_interaction_with_every_sign(self):
        seen = Counter()
        for base,empty,tie,both in product((-1,0,1),repeat=4):
            row=parts(base,empty,tie,both)
            self.assertEqual(sum(row),both-base)
            self.assertEqual(signed([both-base]),leaders(row)[0][2])
            seen[len(leaders(row))]+=1
        self.assertEqual(set(seen),{1,2,3})
        self.assertEqual(leaders(parts(1,1,1,0)),(("I","-","-"),))
        self.assertEqual(leaders((2,-1,-1)),(("E","+","0"),))
        self.assertEqual(leaders((1,1,-1)),(("E","+","+"),("T","+","+"),("I","-","+")))
        self.assertEqual(minimum_set((2,-1,3,2,-1,5)),(1,4))
        self.assertEqual(minimum_set((0,)*6),tuple(range(6)))
        self.assertEqual(signed((1,1,0,0,-2,-4)),"++00--")

    def test_explicit_uniform_mapping(self):
        rng = Random(273)
        actual, digest = empirical(Random(273),33,lambda:None)
        self.assertEqual(actual,[bytes(rng.choices(range(WIDTH),k=WIDTH)) for _ in range(33)])
        self.assertEqual(len(digest),64)
