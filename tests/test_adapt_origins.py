from fractions import Fraction
from unittest import TestCase

from autocurriculum.adapt.origins import add, combine, leave_out


class OriginTests(TestCase):
    def test_area_units_include_both_endpoints(self):
        curve = [dict(bits=["10"])]+[dict(bits=["11"])]*19+[dict(bits=["01"])]
        bucket = [[(1,0,1), (1,0,2)]]
        result = dict(method="a", curve=curve, errors=[dict(b=0, i=0, kind="strict")])
        found = {}
        add(found, bucket, result)
        self.assertEqual(found[0,1,0,1]["a"], [1,39,0,1])
        self.assertEqual(found[0,1,0,2]["a"], [1,39,1,0])
        self.assertEqual(combine({"a":found, "b":found})[0,1,0,2]["a"], [2,78,2,0])

    def test_one_launch_across_partitions(self):
        win = dict(a=[2,20,2,0], b=[2,20,1,1])
        tie = dict(a=[2,20,2,0], b=[2,20,2,0])
        lose = dict(a=[2,20,1,1], b=[2,20,2,0])
        groups = dict(p={(0,1):win, (0,2):tie, (1,3):tie, (1,4):tie},
                      q={(0,1):win, (0,2):lose, (1,3):tie, (1,4):tie})
        obs = dict(splits=dict(p=.125, q=0.), positive=1, mean=.0625)
        summary, values = leave_out(groups, "a", "b", "end", obs, lambda: None, sizes=(2,2))
        self.assertEqual(values[0,1], (-.125,0))
        self.assertEqual(values[0,2], (.25,2))
        self.assertEqual(summary["positive"], [0,2])
        self.assertEqual(summary["means"], [-.125,.25])
        _, reverse = leave_out(groups, "b", "a", "strict", obs, lambda: None, sizes=(2,2))
        self.assertEqual(reverse, values)
        with self.assertRaises(ValueError):
            leave_out(groups, "a", "b", "auc", obs, lambda: None, sizes=(2,2))
