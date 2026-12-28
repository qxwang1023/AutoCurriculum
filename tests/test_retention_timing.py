"""Exhaust all short histories, including failure after a recovery."""
from itertools import product
from unittest import TestCase

from autocurriculum.orders.inputs import Unknown
from autocurriculum.retention.timing import components, partition, statuses


class TimingTests(TestCase):
    def test_disjoint_states_and_time_decomposition(self):
        paths = list(product((0,1),repeat=5))
        def sequence(row):
            return [statuses(max(row[:i+1]),x,min(row[i:]),1) for i,x in enumerate(row)]
        for left,right in product(paths, repeat=2):
            joined = [components(x,y) for x,y in zip(sequence(left),sequence(right),strict=True)]
            result = partition(joined,2)
            def ever(k):
                return [int(any(k[:i+1])) for i in range(5)]
            def score(k):
                return 2*sum(k)-k[0]-k[-1]
            before, after = ever(left), ever(right)
            self.assertEqual(result["full"][0],score(before)-score(after))
            self.assertEqual(sum(result["full"][:2]),score(left)-score(right))
            sustained = [min(left[i:])-min(right[i:]) for i in range(5)]
            self.assertEqual(result["full"][3],score(sustained))
            self.assertEqual(result["early"][3],score(sustained[:3]))
            self.assertEqual(result["late"][3],score(sustained[2:]))

    def test_unknown_and_out_of_order_events_fail(self):
        for args in ((0,1,0,1),(1,0,1,1),(2,1,1,1), (0,0,-1,1)):
            with self.assertRaises(Unknown):
                statuses(*args)
        with self.assertRaises(Unknown):
            partition([[1,0,0,1]]*5,4)

    def test_newly_passing_position_with_later_loss(self):
        self.assertEqual(statuses(1,1,0,1), [0,0,1,0])
        self.assertEqual(statuses(1,0,0,1), [0,1,0,0])
        self.assertEqual(components([0,0,1,0],[1,0,0,0]), [1,0,-1,0])
