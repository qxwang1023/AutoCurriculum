"""Projection checks with small legal flight tables and constructed paired cases."""
from itertools import product
import unittest

from autocurriculum.orders.flight import ORDERS
from autocurriculum.orders.inputs import Policy
from autocurriculum.orders.synchronized import CONSTANT, SIZE, compress, decode, depends, separation, vector
from autocurriculum.orders.uniform import Value, POWERS


class SynchronizedTests(unittest.TestCase):
    def test_prefix_order(self):
        self.assertEqual([tuple(decode(j)) for j in range(SIZE)],list(product(ORDERS,repeat=3)))
        self.assertEqual([decode(j) for j in CONSTANT],[[o]*3 for o in ORDERS])
        for x in (-1,216,True):
            with self.assertRaises(ValueError):
                decode(x)

    def test_deterministic_suffix(self):
        empty = Policy(lambda h,v,f:min(f,2),{})
        for origin in ((1,-1,1),(2,-1,2),(1,0,0)):
            result = vector(empty,origin,lambda:None)
            self.assertEqual(len(result),SIZE)
            self.assertEqual(sum(result)*POWERS[21],Value(empty,lambda:None)(origin))
        vals = vector(empty,(2,-1,2),lambda:None)
        expected = [int(a[0]=="1" and b.index("1")<b.index("0")) for a,b,c in product(ORDERS,repeat=3)]
        self.assertEqual(list(vals),expected)

    def test_cutoff_with_an_ambiguous_suffix_is_rejected(self):
        # From (4,-1,4) it is possible to stay at speed -1 for three thrusts,
        # then either brake once more or hit the ground at speed -2.
        empty = Policy(lambda h,v,f:min(f,2),{})
        with self.assertRaisesRegex(ValueError,"later priority"):
            vector(empty,(4,-1,4),lambda:None)

    def test_separation_without_a_change_under_fixed_priorities(self):
        x = bytes(int(a[0]=="0") for a,b,c in product(ORDERS,repeat=3))
        y = bytes(int(a[0]=="0" and b[0]=="0") for a,b,c in product(ORDERS,repeat=3))
        cases = list(separation(x,y))
        self.assertEqual(cases,[dict(at=14,pair=[1,0],multiplicity=48,mass="2/9")])
        self.assertEqual(list(separation(y,y)),[])
        self.assertEqual(depends(x),"1")
        self.assertEqual(depends(y),"12")
        self.assertEqual(depends(bytes(int(a==c) for a,b,c in product(ORDERS,repeat=3))),"13")
        self.assertEqual(depends(bytes(int(a==b==c) for a,b,c in product(ORDERS,repeat=3))),"123")
        self.assertEqual(depends(bytes(SIZE)),"")
        with self.assertRaises(ValueError):
            depends(x[:-1])

    def test_compression_preserves_the_whole_vector(self):
        # The sum equals zero in every column. The two distinct split vectors must survive.
        v = [i%2 for i in range(SIZE)]
        rows = [v,[-k for k in v]]+[[0]*SIZE]*34
        data = compress(rows)
        self.assertEqual(len(data["columns"]),2)
        self.assertEqual([data["columns"][i] for i in data["index"]],list(map(list,zip(*rows))))
        with self.assertRaises(ValueError):
            compress(rows[1:])
