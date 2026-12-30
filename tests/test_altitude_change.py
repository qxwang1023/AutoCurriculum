"""Signed exploratory changes on the same 36 splits, including the B5 contribution."""

from contextlib import nullcontext
from fractions import Fraction
from random import Random
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from autocurriculum.altitude import change
from autocurriculum.altitude.weighting import add_cells, weighted


WIDTHS = dict(original=[107,89,71,53,35], bridge=[79,120,96,72,48], high=[58,120,96,72,48])


def report(blocks):
    total = add_cells(blocks)
    return dict(widths=[n//20 for n,a,b in blocks[0]], overall=weighted(total),
                buckets=[dict(only=weighted([total[-1]]),without=weighted(total[:-1]))])


def make(widths, side):
    return [[(n*20,*side(i,j,n*20)) for j,n in enumerate(widths)] for i in range(36)]


def average(control,values,ids):
    for name in change.SCALES:
        yield name, sum(change.recompute(values[i])[name]-change.recompute(control[i])[name] for i in ids)/len(ids)


class Differences(unittest.TestCase):
    def test_unit_step_in_fifth_has_exactly_one_fifth_influence(self):
        a=make(WIDTHS["original"],lambda i,j,n:(0,0))
        b=make(WIDTHS["high"],lambda i,j,n:(n if j==4 else 0,0))
        controls=[change.summarize(v,report(v)) for v in (a,b)]
        d, fields=change.differences(*controls)
        self.assertEqual(fields["gap"],fields["live"])
        self.assertEqual(fields["gap"],fields["fifth_contribution"])
        self.assertEqual(fields["gap"],[d//5]*36)
        self.assertEqual(fields["without_fifth"],[0]*36)
        self.assertEqual(fields["peer"],[0]*36)

    def test_full_reversal_can_exceed_one_hundred_points(self):
        a=make(WIDTHS["bridge"],lambda i,j,n:(0,n))
        b=make(WIDTHS["high"],lambda i,j,n:(n,0))
        controls=[change.summarize(v,report(v)) for v in (a,b)]
        d, fields=change.differences(*controls)
        self.assertEqual(fields["gap"],[2*d]*36)
        self.assertEqual(fields["fifth_contribution"],[2*d//5]*36)
        self.assertEqual(fields["without_fifth"],[2*d]*36)

    def test_equal_band_margins_do_not_imply_zero_paired_variation(self):
        blocks=make(WIDTHS["high"],lambda i,j,n:(n if i<18 else 0,n if i>=18 else 0))
        fixed=change.summarize(blocks,report(blocks))
        swapped=change.summarize(blocks[::-1],report(blocks))
        d, fields=change.differences(fixed,swapped)
        self.assertEqual(fields["gap"],[-2*d]*18+[2*d]*18)
        self.assertEqual(change.differences(fixed,fixed)[1]["gap"],[0]*36)
        self.assertEqual(sum(fields["gap"]),0)

    def test_direct_rational_averages_for_random_whole_splits(self):
        rng=Random(3404)
        all_bands={k:make(x,lambda i,j,n:(rng.randrange(n+1),rng.randrange(n+1))) for k,x in WIDTHS.items()}
        sums={k:change.summarize(v,report(v)) for k,v in all_bands.items()}
        for key in ("original","bridge"):
            d, fields=change.differences(sums[key],sums["high"])
            for _ in range(6):
                ids=rng.choices(range(36),k=36)
                for measure, value in average(all_bands[key],all_bands["high"],ids):
                    self.assertEqual(value, Fraction(sum(fields[measure][i] for i in ids),36*d))

    def test_review_both_reference_bands_and_all_fields(self):
        class Fixed:
            @staticmethod
            def interval(deltas):
                return [sum(deltas)]*2
        timer=SimpleNamespace(batch=nullcontext, check=lambda:None)
        blocks={k:make(w,lambda i,j,n:(n-j,n//2)) for k,w in WIDTHS.items()}
        bands={k:report(v) for k,v in blocks.items()}
        with patch.object(change,"indices",return_value=None),patch.object(change,"interval") as check:
            result=change.paired(blocks,bands,timer,Fixed())
            self.assertEqual(check.call_count,10)
        self.assertEqual(result["intervals"],10)
        self.assertEqual(result["direction"],"high_minus_reference")
        for ref in ("original","bridge"):
            group=result["against"][ref]
            self.assertEqual(set(group),set(change.SCALES))
            for key,row in group.items():
                self.assertTrue(row["no_variation"])
                self.assertEqual(row["interval"],[row["delta"]]*2)
                self.assertEqual(sum(row["signs"]),36)
                self.assertNotIn("decision",row)

    def test_missing_split_or_invalid_bucket(self):
        blocks=make(WIDTHS["original"],lambda i,j,n:(n,n//2))
        obj=report(blocks)
        with self.assertRaises(ValueError):
            change.summarize(blocks[1:],obj)
        with self.assertRaises(ValueError):
            change.summarize(blocks,{**obj,"widths":[1]*5})
        blocks[-1][-1]=(700,701,0)
        with self.assertRaises(ValueError):
            change.summarize(blocks,obj)


if __name__ == "__main__":
    unittest.main()
