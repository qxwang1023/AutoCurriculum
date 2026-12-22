from html.parser import HTMLParser
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from autocurriculum.codec import ROOT, atomic
from autocurriculum.multi.view import page
from autocurriculum.multi.report import build
from autocurriculum.multi.failure import diagnose_path, feasible_thrusts
from autocurriculum.runtime import Pause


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
