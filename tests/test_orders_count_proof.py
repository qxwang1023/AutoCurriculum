"""Checks on the finite empirical resampling law. No training or archive access."""
from collections import Counter
from itertools import product
import unittest

from tools.orders_count_proof import BASE,indicators,short_law,signed_rows
from tools.orders_sign_tail import Halves,active,bounds,check_small,upper_by_tree


def noop():
    pass


class WinningCounts(unittest.TestCase):
    def test_four_categories(self):
        rows = [(5,)*6,(-5,)*6,(1,1,0,0,0,0),(0,0,1,1,1,1),(1,1,1,-4,0,-1)]
        self.assertEqual(indicators(rows),[0,3,1,2,1])
        actual = Counter()
        for words in product(rows,repeat=5):
            minimum = min(sum(v>0 for v in col) for col in zip(*words,strict=True))
            actual[minimum,sum(min(row)>0 for row in words)] += 1
        result,n = short_law(indicators(rows),noop)
        self.assertEqual(n,56)
        self.assertEqual(result,actual)

    def test_assumptions_fail_closed(self):
        bad = [(1,0,0,0,0,0),(1,1,1,1,0,1),(1,1,1,0,1,1),(0,0,0,1,0,0)]
        for row in bad:
            with self.assertRaises(ValueError):
                indicators([row])
        with self.assertRaises(ValueError):
            short_law([0,2,4],noop)

    def test_sparse_weights_on_different_starts(self):
        full = [2140,1780,1420,1060,700]
        def example(misses):
            return dict(hits=[full.copy() for _ in range(16)],misses=misses)
        a,b = example([(0,32769)]),example([(7099,32768)])
        a["hits"][0][0] -= 1
        a["hits"][15][0] -= 1
        b["hits"][15][-1] -= 1
        row = signed_rows([dict(a=a,b=b)],"a","b")[0]
        self.assertEqual(row,(-BASE//107,)+(0,)*14+(BASE//35-BASE//107,))
        for malformed in [[(0,65536)],[(0,0)],[(0,1),(0,32768)],[(7100,1)],[]]:
            a["misses"] = malformed
            with self.assertRaises(ValueError):
                signed_rows([dict(a=a,b=b)],"a","b")


class HalfWords(unittest.TestCase):
    def test_uneven_lattice_including_exact_zero(self):
        # Four draws with scores -7, -1, 2, 5 have no attainable zero.
        first = Halves([-7,-1,2,5],noop)
        self.assertEqual(first.cdf(-1),first.cdf(0))
        second = Halves([-3,-3,3,3],noop)
        self.assertEqual(second.signs(),(80,176))
        self.assertEqual(second.cdf(11),240)
        self.assertEqual(second.cdf(12),256)
        self.assertEqual(second.cdf(-13),0)
        second.check_quantiles([-12,12])
        with self.assertRaises(ValueError):
            second.check_quantiles([-13,12])

    def test_integer_assumptions(self):
        for invalid in [[],[1,1,1],[1.0,-1.0],[True,False],[0,-1,1,1000000]]:
            with self.assertRaises(ValueError):
                Halves(invalid,noop)

    def test_literal_words_and_domination(self):
        rows = [(4,4,-3,5),(2,2,3,2),(-5,-5,-5,0),(-2,-2,0,-2)]
        self.assertEqual(active(list(zip(*rows))), (0,2))
        self.assertEqual(check_small(rows,noop),256)
        self.assertEqual(check_small([(0,0),(0,0)],noop),4)
        self.assertEqual(bounds([(0,0)],lambda v:Halves(v,noop).signs()),[(0,0),(4,4)])
        self.assertEqual(upper_by_tree({0:4,1:8,2:7},{(0,1):4,(1,2):5,(0,2):2}),10)

    def test_sum_of_marginal_means_is_not_a_joint_event(self):
        a,b = [-1,1],[1,-1]
        result = bounds([a,b],lambda v:Halves(v,noop).signs())
        self.assertEqual(result,[(2,2),(3,4)])
        for j,total in enumerate((2,4)):
            self.assertTrue(result[j][0]<=total<=result[j][1])
