"""Check the publication order without reading or modifying the local Git history."""
from unittest import TestCase

from tools import replication_lineage as timeline


def fake_history():
    created = ("A", "100644", "a"*40)

    def added(files):
        return {p: created for p in files}

    def phase(index):
        return added(["runs/1150/"+p for p in timeline.PHASES[index]])

    return {
        timeline.REGISTERED: added(timeline.DOCUMENTS),
        timeline.HAND_EXAMPLE: {"docs/replication-protocol.md": ("M", "100644", "b"*40)},
        timeline.SECONDARY: added(timeline.SETTINGS),
        "implementation": added(timeline.SOURCE | timeline.READERS),
        timeline.BIND: phase(0),
        timeline.TRAINED: phase(1),
        timeline.OMISSIONS: added(["configs/replication-rechecks.json"]),
        timeline.CHECKED: phase(2),
        timeline.DECISIONS: added(["configs/replication-decisions.json"]),
        timeline.OBSERVED: phase(3),
        timeline.STRESS: added([timeline.POST_HOC]),
        "primary_paths": added([timeline.PRIMARY_CENSUS]),
        "stress_result": added([timeline.STRESS_RESULT]),
        "optional": phase(4),
        "optional_check": phase(5),
        "optional_score": phase(6),
        "optional_paths": added([timeline.CLOCK_CENSUS]),
        "archived": added([timeline.VERSION])
    }


class CommitTests(TestCase):
    def test_complete_history_and_primary_prefix(self):
        recorded = fake_history()
        objects, evidence = timeline.check_history(list(recorded), recorded, True)
        self.assertEqual(len(evidence), 7)
        self.assertEqual(len([k for k in objects if k.startswith("runs/1150/")]), 85)
        cut = list(recorded)[:10]
        self.assertEqual(len(timeline.check_history(cut, recorded, False)[1]), 4)
        with self.assertRaises(ValueError):
            timeline.check_history(cut, recorded, True)

    def test_partial_commit_replacement_and_source_round_trip(self):
        for path, commit in (("runs/1150/T28.bin", timeline.TRAINED), ("runs/1150/Y36.bin", timeline.OBSERVED),
                             ("runs/1150/F01.bin", "optional")):
            marked = fake_history()
            del marked[commit][path]
            with self.assertRaisesRegex(ValueError, "incomplete"):
                timeline.check_history(list(marked), marked, True)
        for path in ("runs/1150/verified.bin", "autocurriculum/replication/workflow.py",
                     "configs/replication-roster.json", "runs/1142/config.json",
                     "tools/replication_paths.py", "autocurriculum/world.py"):
            marked = fake_history()
            marked["optional_paths"][path] = ("M", "100644", "b"*40)
            marked["archived"][path] = ("M", "100644", "a"*40)
            with self.subTest(path=path), self.assertRaises(ValueError):
                timeline.check_history(list(marked), marked, True)

    def test_control_cannot_precede_the_independent_primary_verification(self):
        marked = fake_history()
        order = list(marked)
        i, j = order.index("primary_paths"), order.index("optional")
        order[i], order[j] = order[j], order[i]
        with self.assertRaisesRegex(ValueError, "precede"):
            timeline.check_history(order, marked, True)

    def test_stress_is_post_hoc_even_when_the_proposal_is_frozen(self):
        marked = fake_history()
        for earlier, later in ((timeline.OBSERVED, timeline.STRESS), (timeline.STRESS, "stress_result")):
            order = list(marked)
            i, j = order.index(earlier), order.index(later)
            order[i], order[j] = order[j], order[i]
            with self.assertRaisesRegex(ValueError, "stress"):
                timeline.check_history(order, marked, True)

    def test_nul_records_and_duplicate_or_missing_paths(self):
        raw = b":000000 100644 " + b"0"*40 + b" " + b"f"*40 + b" A\0file name\0"
        self.assertEqual(timeline.parse(raw), {"file name": ("A", "100644", "f"*40)})
        for bad in (raw[:-1], raw+raw, b"unknown\0"):
            with self.assertRaises(ValueError):
                timeline.parse(bad)
