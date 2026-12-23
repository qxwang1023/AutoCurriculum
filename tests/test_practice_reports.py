"""Tests for the read-only R views, including differences that go both ways."""
import unittest

from autocurriculum.practice.collect import examples
from autocurriculum.practice.sharing import additional, threshold, mask
from autocurriculum.practice.sensitivity import failure_pairs, local_exposure, unique_starts
from autocurriculum.practice.tables import differences


class PresentationTests(unittest.TestCase):
    def test_added_fuel_does_not_add_time(self):
        # Coast then hover lands from (2, 0, 1). Hovering first requires one
        # extra unit and a third tick to perform that same two-step landing.
        def pooled(h,v,f):
            return int(f>=3)
        start=(2,0,1)
        self.assertEqual(threshold(start,pooled,3,1),2)
        self.assertIsNone(threshold(start,pooled,2,1))
        self.assertIsNone(threshold(start,lambda h,v,f:f,3,1))
        self.assertEqual(additional(start,pooled,3),(2,{1}))
        self.assertEqual(additional(start,pooled,2),(2,set()))
        self.assertEqual(additional((2,0,24),pooled),(24,set()))
        self.assertEqual(mask({1}),"010")

    def test_examples_follow_measured_directions(self):
        def row(bits):
            return dict(paths=["000222.112220"]*21,flags=[bits]*21,options=[None]*21)
        arms=dict(live=row("10"),yoked=row("01"),challenger=row("01"),
                  baseline=row("10"),legacy=row("01"))
        scene=dict(students=[arms],starts=[[4,14,0,8],[3,11,-1,6]])
        out={}
        examples("R01",scene,"challenger",out)
        for name,task in (("early",0),("gain",0),("miss",1),("fuel",1),("loss",0)):
            self.assertEqual(out[name][1]["task"],task)
        self.assertEqual(out["early"][1]["cp"],1)
        self.assertEqual(out["gain"][1]["cp"],20)

    def test_local_pass_and_single_partition_failure(self):
        def row(s,p):
            e=[p,1-p,0.,0.,0.]
            return dict(split=s,step_windows=[e]*20,draw_windows=[e]*20,
                        step_share=e,draw_share=e)
        rows=dict(live=[row("R01",.2)]*8,yoked=[row("R01",.2)]*8,
                  challenger=[row("R01",.22)]*8)
        peers=[dict(split="R01",overlap=.99,task_tv=.01,unused=1,padded=0)]*8
        settings=dict(max_mean_tv=.03,max_gap=.015,min_overlap=.97,max_task_tv=.03)
        payload=dict(plan=dict(match=settings),config=dict(splits=["R01"]),clock="challenger",
                     effects={"live-"+k:dict(auc=dict(splits={"R01":.01}),end=dict(splits={"R01":.01}))
                              for k in ("clock","yoked")})
        local=local_exposure(rows,peers,payload)
        self.assertEqual([r["matched"] for r in local],[True,False])
        self.assertAlmostEqual(local[1]["step_gap"],.02)

    def test_first_miss_changes_are_paired_by_student_not_by_action(self):
        first=dict(split="R01",seed=2,b=4,start=[14,-2,8],task=318,kind="strict",
                   state=[14,-2,8],action=1,method="live")
        other=dict(first,kind="tie",state=[12,-1,6],action=0,method="yoked")
        origins={(4,14,-2,8):{m:[8,0,0] for m in ("live","yoked")}}
        view=failure_pairs([first,other],origins,"challenger")
        self.assertEqual(view["pairs"]["live-yoked"],dict(
            gained=0,lost=0,both=1,transitions=[["strict","tie",1]]))

    def test_clock_alias_and_equal_start_weighting(self):
        names=["live","yoked","challenger","baseline","legacy"]
        entries={(i,i+1,0,8):{m:[8,320,8] for m in names} for i in range(5)}
        entries[2,3,0,8]["live"]=[8,160,0]
        report=unique_starts(entries,names,"challenger")
        self.assertEqual(report["observed"],5)
        self.assertEqual(report["deltas"]["live-clock"]["end"]["negative"],1)
        self.assertAlmostEqual(report["deltas"]["live-clock"]["auc"]["equal_starts"],-.1)
        def item(end):
            return dict(split="R01",seed=42,exact=dict(auc=end,end=end,strict=0,tie=0,unvisited=0),
                        b5=end,worst=end,forget=0,restricted_steps=0,shift=end)
        metrics=dict(live=[item(.5)],challenger=[item(.75)])
        row=next(differences(metrics,dict(clock="challenger",effects=["live-clock"])))
        self.assertEqual((row["right"],row["end"]),("challenger",-.25))
