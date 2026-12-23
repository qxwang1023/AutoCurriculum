"""Additional checks for the read-only confirmation tools."""
import sys
import unittest

from autocurriculum.codec import ROOT
from autocurriculum.feedback.collect import join_paths, packed, support
from autocurriculum.feedback.report import escaped
from autocurriculum.feedback.sensitivity import schedule_sensitivity
from tools.feedback_physics import check_miss, recoverable, verdict

sys.path.insert(0,str(ROOT/"tools"))
from feedback_exposure import check_pair
from verify_feedback import unpack


class Playback(unittest.TestCase):
    def test_js_data_cannot_escape_embedded_slot(self):
        self.assertNotIn("<",escaped({"v":"</script>"}))
        obj={"a":[0,1,2],"b":"00120"}
        self.assertEqual(unpack(packed(obj)),obj)

    def test_path_order_and_bad_flag(self):
        row=dict(bits=["01","0"],paths=[["2","01"],["00"]])
        self.assertEqual(join_paths(dict(curve=[row]),[2,1]),["2.01.00"])
        row["bits"][0]="03"
        with self.assertRaises(ValueError):
            join_paths(dict(curve=[row]),[2,1])

    def test_origin_integration_and_support(self):
        groups=[[(1,0,0),(1,0,1)]]
        outcome=dict(curve=[dict(bits=[b]) for b in ("00","01","11")])
        data={}
        support(data,"m",outcome,groups)
        self.assertEqual(data[0,1,0,0]["m"],[1,1,1])
        self.assertEqual(data[0,1,0,1]["m"],[1,3,1])

    def test_boolean_search_is_fuel_constrained(self):
        self.assertTrue(recoverable(1,-2,2,1))
        self.assertFalse(recoverable(1,-2,1,1))
        self.assertTrue(recoverable(1,0,0,1))
        self.assertFalse(recoverable(1,0,0,0))
        self.assertEqual(verdict((1,-2,2),"2"),"1")
        self.assertEqual(verdict((1,-2,2),"0"),"0")
        for path in ("00","1","3",""):
            with self.assertRaises(ValueError):
                verdict((1,0,0),path)

    def test_altered_diagnosis_rejected(self):
        event=dict(first=1,state=[1,-2,2],possible=[2],action=0,group=2,kind="strict",row=[1.,0.,0.])
        check_miss([1,-2,2],"0",event,[1,2,3,6])
        for field,x in (("group",3),("first",2),("possible",[0]),("row",[0.,0.,1.]),("kind","tie")):
            with self.assertRaises(ValueError):
                check_miss([1,-2,2],"0",dict(event,**{field:x}),[1,2,3,6])

    def test_padding_order_is_checked_even_with_matched_counts(self):
        tape={"keys":tuple(range(300))}
        copy={"keys":tape["keys"]+(44,45),"ticks":[0]*300+[39700,39900,40000]}
        expected=dict(donor_draws=300,draws=302,common_steps=39700,tail_steps=300,
                      padded=2,unused=0,overlap=300/302,task_tv=2*298/(300*302))
        check_pair(tape,copy,expected)
        copy["keys"]=tape["keys"]+(45,44)
        with self.assertRaises(ValueError):
            check_pair(tape,copy,expected)

    def test_early_checkpoint_excludes_any_repeated_tail(self):
        row=dict(split="T01",seed=18,auc=.8,end=.9,macro=[0.,.4,.9])
        rows={"live":[row],"yoked":[dict(row,macro=[0.,.3,.9])]}
        peer=dict(split="T01",seed=18,padded=3,unused=0,common_steps=39000,tail_steps=1000)
        result=schedule_sensitivity(rows,[peer],dict(steps=40000,stride=20000))
        self.assertEqual(result["checkpoint"],20000)
        self.assertAlmostEqual(result["groups"]["all"]["delta"][-1],.1)
        self.assertEqual(result["groups"]["equal"]["n"],0)
