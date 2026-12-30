"""CSV conventions preserve denominators, exact margins, omissions and leading-zero orders."""

import csv
from io import StringIO
import unittest

from autocurriculum.altitude import tables


class Tables(unittest.TestCase):
    def test_signed_exact_ratio_and_interval(self):
        r = dict(live=1,peer=4,delta=-3,denominator=6,signs=[2,2,32],interval=[-5,1])
        values = dict(zip(tables.ESTIMATE, tables.estimate(r), strict=True))
        self.assertEqual(values["delta_pp"], "-50.000000000")
        self.assertEqual(values["low_pp"], "-83.333333333")
        self.assertEqual(values["high"], 1)
        self.assertEqual(values["ties"], 2)
        self.assertEqual(values["peer_percent"], "66.666666667")
        self.assertEqual(tables.percent(10**27-1,10**27), "100.000000000")
        blob, size = tables.csv_bytes((tables.ESTIMATE, tables.estimate(r)), lambda: None)
        self.assertEqual(size, 1)
        self.assertEqual(list(csv.DictReader(StringIO(blob.decode()))), [{k: "" if v is None else str(v)
                                                                          for k, v in values.items()}])
        for key, x in (("delta",3),("denominator",3),("denominator",True),("interval",[2,1])):
            with self.assertRaises(ValueError):
                tables.estimate({**r,key:x})

    def test_unavailable_is_distinct_from_zero(self):
        for status in ("empty_condition","empty_bucket"):
            missing = tables.estimate(dict(unavailable=status))
            self.assertEqual(missing, (*([None]*(len(tables.ESTIMATE)-1)),status))
        item = tables.estimate(dict(live=0,peer=0,delta=0,denominator=720))
        self.assertEqual(item[0:4], (720,0,0,0))
        self.assertEqual(item[4], "0.000000000")
        self.assertEqual(item[7:], (None,)*8)
        with self.assertRaises(ValueError):
            tables.estimate(dict(unavailable="empty_condition",denominator=0))

    def test_cell_boundaries(self):
        self.assertEqual(tables.label((21,-4,10)), "(21|-4|10)")
        fields = [("a","b","c"),("P012",-4,None), ("first/tie/alias",0,10**26)]
        raw, n = tables.csv_bytes(fields, lambda: None)
        self.assertEqual(n,2)
        self.assertEqual(raw,b"a,b,c\nP012,-4,\nfirst/tie/alias,0,100000000000000000000000000\n")
        self.assertEqual(list(csv.reader(StringIO(raw.decode())))[1], ["P012","-4",""])
        self.assertEqual(tables.line("-0.000000000"), "-0.000000000")
        for x in ("=cmd","-3+4","@id","\t2"," a","A\rB","+42","=1+1",False,1.2,{},[],
                  "-.12","-0.2.2","-3.11","-0.000000000-1","-0.000000000/4"):
            with self.assertRaises(ValueError):
                tables.line(x)

    def test_invalid_or_empty_rows(self):
        for records in ([("a",)], [("x","x"),(1,1)], [("x","y"),(1,)], [("x",),(1,2)]):
            with self.assertRaises(ValueError):
                tables.csv_bytes(records,lambda: None)

    def test_complete_frame_exports(self):
        frames = [dict(step=t,all_six=0,any_six=1,first=0,gain=0,loss=0,orders=[0,1]*3)
                  for t in range(0,40001,2000)]
        example = dict(frames=frames,denominator=1)
        data = {"panels": {n: dict(exploration=dict(curves=dict(live=example,peer=example))) for n in ("SH","NH")}}
        raw, rows = tables.csv_bytes(tables.curves(data), lambda: None)
        reader = list(csv.DictReader(StringIO(raw.decode())))
        self.assertEqual((rows,len(reader)), (84,84))
        self.assertEqual([r["cohort"] for r in reader[::42]], ["NH","SH"])
        self.assertEqual(reader[0]["P021"], "1")
        self.assertEqual(reader[-1]["step"], "40000")
        frames.pop(7)
        with self.assertRaises(ValueError):
            list(tables.curves(data))


if __name__ == "__main__":
    unittest.main()
