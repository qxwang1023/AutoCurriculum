"""Training interface checks that require no optional Node installation."""
import json
from time import monotonic
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from autocurriculum.codec import ROOT
from autocurriculum.replication.enrollment import Invalid
from autocurriculum.runtime import Pause
from tools import replication_teacher as other


def history(method, p):
    detail = [0, 10, 0, .55] if method == "live" else [0, 101]
    return dict(method=method, snapshots=[{"q": [[4, -1, 2, 0, 0.34, -1]]}],
                decisions=[None, [0, 0, 9, "example", p, detail]])


class TranscriptBridgeTests(unittest.TestCase):
    def setUp(self):
        self.timer = SimpleNamespace(end=monotonic()+60, check=lambda: None, root=ROOT)
        self.study = {"files": {"train": "checksum"}, "seed": 3, "seeds": [10, 11, 12, 13]}
        self.job = ("EX", 10, 11)
        self.cfg = {"profile": [[1., 0., 0., 0., 0.]], "order": ["live", "peer"], "unused": {}}

    def test_node_gets_no_practice_or_outcome_trace(self):
        payload = [history(k, 1) for k in ("live", "live", "peer", "peer")]
        reply = SimpleNamespace(stdout=json.dumps(payload).encode(), stderr=b"", returncode=0)
        with (patch.object(other, "command", return_value=["no-node"]),
              patch.object(other.subprocess, "run", return_value=reply) as run):
            results, seconds = other.practice(self.timer, self.cfg, self.study, self.job)
        packet = json.loads(run.call_args.kwargs["input"])
        self.assertEqual(packet, dict(first=10, second=11, profile=self.cfg["profile"], clock=False,
                                      split=dict(seed=3, files={"train": "checksum"})))
        self.assertGreaterEqual(seconds, 0)
        for item in results:
            values = item["snapshots"][0]["q"][0]
            self.assertTrue(all(type(x) is int for x in values[:3]))
            self.assertTrue(all(type(x) is float for x in values[3:]))
            self.assertIs(type(item["decisions"][1][4]), float)

    def test_normalization_cannot_repair_missing_student_or_wrong_profile(self):
        with self.assertRaisesRegex(Invalid, "missing JavaScript learner"):
            other.normalize([history("live", 1)], self.cfg)
        with self.assertRaisesRegex(Invalid, "practice share"):
            other.normalize([history("live", 0) for _ in range(4)], self.cfg)
        malformed = [history("peer", 1) for _ in range(4)]
        malformed[2]["snapshots"][0]["q"][0][4] = False
        with self.assertRaisesRegex(Invalid, "numeric row"):
            other.normalize(malformed, self.cfg)

    def test_only_an_intact_dyad_can_start_a_child(self):
        with patch.object(other.subprocess, "run") as run:
            for a, b in [(10, 13), (11, 10), (0, 11), (12, 12)]:
                with self.subTest(a=a, b=b), self.assertRaises(Invalid):
                    other.practice(self.timer, self.cfg, self.study, ("EX", a, b))
            self.timer.end = monotonic()+2
            with self.assertRaises(Pause):
                other.practice(self.timer, self.cfg, self.study, self.job)
            run.assert_not_called()
