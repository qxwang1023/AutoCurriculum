from html.parser import HTMLParser
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from autocurriculum.codec import ROOT, atomic, hash_file, read_json, write_json
from autocurriculum.multi.view import page, matched_assets
from autocurriculum.multi.report import build
from autocurriculum.multi.failure import (diagnose_path, feasible_thrusts, first_error,
                                         preference, step_counts, visits)
from autocurriculum.runtime import Pause
from tools.verify_multisplit import embedded, profile_attachments


class Scan(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids=[]
        self.linked=[]
        self.remote=[]

    def handle_starttag(self,tag,attrs):
        attrib=dict(attrs)
        if "id" in attrib:
            self.ids.append(attrib["id"])
        for k in ("href","src","xlink:href"):
            val=attrib.get(k,"")
            if val.startswith("#"):
                self.linked.append(val[1:])
            if val.startswith(("//","https:","http:")):
                self.remote.append(val)


def fake_replay():
    case=dict(starts=[[4,0,(1,0,1)]],seeds={"3":{}})
    for name in ("adaptive","static","uniform","original"):
        case["seeds"]["3"][name] = dict(actions=[["0"]]*3)
    return {"S01":case}


class SplitViews(unittest.TestCase):
    def test_reversible_and_irreversible_fuel_use(self):
        self.assertEqual(feasible_thrusts((1,-1,1),24),[1])
        self.assertEqual(feasible_thrusts((1,0,0),1),[0])
        missed=diagnose_path((4,1,2),"2000000")
        self.assertEqual(missed["first_irreversible"],1)
        self.assertEqual(missed["outcome"],"crash")
        good=diagnose_path((4,1,2),"0002")
        self.assertIsNone(good["first_irreversible"])
        self.assertEqual(good["outcome"],"soft")
        with self.assertRaisesRegex(ValueError,"empty flight"):
            diagnose_path((1,0,0),"")

    def test_decision_coverage_excludes_impossible_thrusts(self):
        self.assertEqual(preference(None,(1,-1,1)),("unvisited",(0,1)))
        self.assertEqual(preference([.2,.2,1],(1,-1,1)),("tie",(0,1)))
        self.assertEqual(preference([.2,.3,1],(1,-1,1)),("strict",(1,)))
        s = (14,-4,8)
        self.assertEqual(feasible_thrusts(s,24),[1])
        self.assertEqual(feasible_thrusts((9,-5,8),23),[])
        bad = diagnose_path(s,"000")
        info = dict(visits=1,exact=0,fuels={7:1},q=[0,0,0])
        detail = first_error(s,bad,info)
        self.assertEqual(detail["step"],1)
        self.assertTrue(detail["viable_tie"])
        self.assertEqual(detail["other_fuel"],[])
        info["q"] = [0,1,0]
        with self.assertRaisesRegex(ValueError,"greedy"):
            first_error(s,bad,info)
        self.assertIsNone(diagnose_path(s,"11222")["first_irreversible"])

    def test_exposure_counts_midflight_visits_without_future_steps(self):
        # Two lessons share a second-state bin. No post-impact state is an input.
        raw=dict(encoding="partial",records=[(0,0,"10","crash"),(0,1,"10","crash")],
                 snapshots=[dict(q=[[1,-1,4,0.,0.,0.]])])
        states=[(1,-1,6),(1,-1,8),(1,-1,9)]
        hits = visits(raw,[[(2,-1,7),(2,-1,8)]],states)
        self.assertEqual(hits[states[0]]["fuels"],{6:1,7:1})
        self.assertEqual(hits[states[0]]["exact"],1)
        self.assertEqual(hits[states[1]]["exact"],0)
        self.assertEqual(hits[states[1]]["visits"],2)
        self.assertIsNone(hits[states[2]]["q"])
        raw["snapshots"][0]["q"] = []
        with self.assertRaisesRegex(ValueError,"Q allocation"):
            visits(raw,[[(2,-1,7),(2,-1,8)]],states)

    def test_step_share_charges_crossing_and_censored_flights(self):
        records = [(1,4,"00000","soft"),(4,0,"000","")]
        self.assertEqual(step_counts(records,8,2),[
            [0,2,0,0,0],[0,2,0,0,0],[0,1,0,0,1],[0,0,0,0,2]])
        with self.assertRaisesRegex(ValueError,"incomplete"):
            step_counts(records,10,2)
        with self.assertRaisesRegex(ValueError,"invalid"):
            step_counts(records,6,2)

    def test_unique_vector_ids_escaped_json_and_no_network(self):
        payload=dict(exports={},config=dict(steps=2,stride=1),message="</script><script>bad</script>")
        html=page(ROOT,payload,fake_replay(),None).decode("utf-8")
        parser=Scan()
        parser.feed(html)
        self.assertEqual(len(parser.ids),len(set(parser.ids)))
        self.assertFalse(set(parser.linked)-set(parser.ids))
        self.assertFalse(parser.remote)
        self.assertNotIn("@@",html)
        self.assertNotIn(payload["message"],html)
        page_data=html.split('<script id="evidence" type="application/json">',1)[1].split("</script>",1)[0]
        self.assertEqual(json.loads(page_data)["message"],payload["message"])
        self.assertIn("connect-src 'none'",html)
        self.assertTrue({"checkpoint","probe","lane0","lane1","A-leg","B-leg"}.issubset(parser.ids))

    def test_combined_page_keeps_cohorts_separate_and_checks_all_attachments(self):
        payload = dict(exports={}, config=dict(steps=2, stride=1))
        with TemporaryDirectory(dir=ROOT) as tmp:
            root = Path(tmp)
            folder, dest = root/"runs/042", root/"report"
            def render():
                return page(ROOT, payload, fake_replay(), None, study=root).decode("utf-8")
            self.assertEqual(profile_attachments(render(), root), 0)
            self.assertEqual(matched_assets(root), (None, {}))
            config = {"number": "042"}
            write_json(folder/"config.json", config)
            hashes = {name: write_json(folder/(name+".json"), {}) for name in ("lock", "scores")}
            exports = {}
            for key in ("buckets", "checkpoints", "effects", "exposure", "means", "students"):
                name = "matched_" + key + ".csv"
                atomic(dest/name, ("id,value\n1," + key + "\n").encode())
                exports[name] = hash_file(dest/name)
            title = "</script><script>bad</script>"
            stats = dict(config=config, hashes=hashes, exports=exports, title=title, area=0.125)
            write_json(dest/"matched.json", stats)
            html = render()
            self.assertNotIn(title, html)
            self.assertEqual(profile_attachments(html, root), 6)
            self.assertEqual(embedded(html, "profileEvidence"), stats)
            self.assertNotIn("area", embedded(html, "evidence"))
            with self.assertRaisesRegex(ValueError, "payload differs"):
                profile_attachments(html.replace('"area":0.125', '"area":0.250'), root)
            with self.assertRaisesRegex(ValueError, "duplicated"):
                profile_attachments(html + html, root)
            values = embedded(html, "profileFiles")
            wrong = html.replace(values["matched_means.csv"], values["matched_effects.csv"])
            with self.assertRaisesRegex(ValueError, "CSV attachment"):
                profile_attachments(wrong, root)
            atomic(dest/"matched_means.csv", b"damaged")
            with self.assertRaisesRegex(ValueError, "table differs"):
                render()
            write_json(folder/"lock.json", {"changed": True})
            with self.assertRaisesRegex(ValueError, "registered source"):
                render()

    def test_page_regenerates_exactly_from_published_json_with_numeric_fuel_keys(self):
        with TemporaryDirectory(dir=ROOT) as tmp:
            root = Path(tmp)
            data = dict(config=dict(steps=2, stride=1), development={}, validation={}, comparisons={},
                        failure_case=None, fuels={9: 2, 10: 2})
            fake = (data, {}, fake_replay())
            with patch("autocurriculum.multi.report.reconstruct", return_value=fake), \
                 patch("autocurriculum.multi.report.tables", return_value={"sample": iter([{"value": 2}])}):
                build("041", root=root)
            folder = root / "report"
            published = read_json(folder/"multisplit.json")
            self.assertEqual(published["fuels"], {"9": 2, "10": 2})
            self.assertEqual((folder/"multisplit.html").read_bytes(),
                             page(ROOT, published, fake_replay(), folder, study=root))

    def test_stop_during_staging_preserves_previous_multisplit_page(self):
        with TemporaryDirectory(dir=ROOT) as tmp:
            root=Path(tmp)
            path=root/"report/multisplit.html"
            atomic(path,b"old")
            def request(p,data):
                atomic(p,data)
                (root/"STOP_REQUESTED").touch()
            fake=({"config":{},"development":{},"validation":{},"failure_case":None},{},{})
            with patch("autocurriculum.multi.report.reconstruct",return_value=fake), \
                 patch("autocurriculum.multi.report.tables",return_value={"sample":iter([{"value":2}])}), \
                 patch("autocurriculum.multi.report.atomic",side_effect=request):
                with self.assertRaisesRegex(Pause,"STOP_REQUESTED"):
                    build("041",root=root)
            self.assertEqual(path.read_bytes(),b"old")
            self.assertEqual(list(path.parent.iterdir()),[path])
            self.assertTrue((root/"STOP_REQUESTED").exists())
