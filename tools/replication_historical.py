"""Calibrate the prospective choice audit against 032, without running a new classroom.

For each historical split, Node checks the original 1149 ordered digest and all
21 frames. At two checkpoints a separate, layered choice graph must agree
with the Python landing probability and reachability recursions.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import monotonic
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import atomic, canonical
from autocurriculum.orders.inputs import Panel
from autocurriculum.replication.blocks import Location
from autocurriculum.replication.choices import Bounds, FIELDS, tables
from autocurriculum.replication.enrollment import ARMS, require
from autocurriculum.replication.patterns import CUTS
from autocurriculum.replication.protocol import Budget, FRAMES, plain
from autocurriculum.retention.flight import Frame
from autocurriculum.runtime import Pause, exclusive, working_set_peak
from tools.replication_endpoint import baseline_inventory, verified
from tools.replication_languages import SH, compare_branching, historical
from tools.replication_decisions import publish as publish_decisions


def compare_split(archive, bounds, name, reply):
    timer = archive.timer
    with timer.batch():
        bounds.splits[name] = tables()
        points = [Location(x, b) for b, group in enumerate(archive.starts(name)) for x in group]
        starts = [cell.start for cell in points]
        seen = set()
        before = {t: {k: counts.copy() for k, counts in bounds.raw[t].items()} for t in CUTS}
        nodes = bounds.nodes
    for pair in archive.jobs[name]:
        with timer.batch():
            for person in archive.members(pair):
                if person.arm not in ARMS:
                    continue
                j = archive.splits[name].index(person.seed)
                require((person.arm, j) not in seen, "duplicate arm")
                seen.add((person.arm, j))
                for t in CUTS:
                    policy = person.policy(t)
                    words = Frame(policy).evaluate(starts)
                    bounds.observe(name, j, person.evidence, t, points, words, policy)
    with timer.batch():
        require(len(seen) == 40, "missing position")
        for t in CUTS:
            for arm in ARMS:
                record = reply["stats"][arm]["branching"][str(FRAMES[t])]
                nodes += record["nodes"]
                for key in FIELDS:
                    raw = bounds.raw[t][arm][key]-before[t][arm][key]
                    weight = bounds.splits[name][t][arm][key]
                    require([raw, weight] == record["counts"][key], "bound mismatch " + name)
        require(nodes == bounds.nodes, "different decision graph size")


def receipt(timer, rows, graph, write):
    path = ROOT / "docs/replication-branches-sh.json"
    tmp = path.with_name("."+path.name+".tmp")
    require(all(map(plain, (path.parent, path, tmp))) and not tmp.exists(), "unsafe destination")
    data = dict(schema=1, panel="SH", enrollment=0, calibration=True,
                flights=sum(r["totalFlights"] for r in rows),
                steps=sum(r["totalSteps"] for r in rows),
                path_index=sha256(b"".join(bytes.fromhex(r["paths"]) for r in rows)).hexdigest(),
                choices=graph)
    require(data["flights"] == 257644800, "incomplete SH replay")
    expected = canonical(data)+b"\n"
    if write and not path.exists():
        timer.check()
        atomic(path, expected)
    require(path.read_bytes() == expected, "historical choice calibration changed")
    print("Verified", path.name, len(expected), "bytes", sha256(expected).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    names = parser.add_mutually_exclusive_group(required=True)
    names.add_argument("--all", action="store_true")
    names.add_argument("--split", choices=SH)
    parser.add_argument("--receipt", choices=("write", "check"))
    parser.add_argument("--minutes", type=float, default=50)
    args = parser.parse_args()
    if args.receipt and not args.all:
        parser.error("the full historical panel is required for a receipt")
    start = monotonic()
    timer = Budget(args.minutes, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            archive = Panel(timer, "SH")
            baseline = baseline_inventory(ROOT)
            key = "report/retention.json"
            original = json.loads(verified(ROOT, key, baseline["outputs"][key]))["summary"]
            bounds = Bounds(SimpleNamespace(timer=timer, panel=archive.splits))
        results = []
        for name in SH if args.all else [args.split]:
            reply = historical(timer, name, archive)
            compare_split(archive, bounds, name, reply)
            results.append(reply)
            print("Branching agrees.", name, "cumulative nodes", bounds.nodes, "elapsed",
                  round(monotonic()-start, 3), "s. Peak", working_set_peak(), flush=True)
        if args.all:
            with timer.batch():
                graph = bounds.finish(original)
                compare_branching(graph, results, SH)
                if args.receipt:
                    receipt(timer, results, graph, args.receipt == "write")
            publish_decisions(timer, results, "SH", original["primary"], original["unweighted_counts"]["J"],
                              args.receipt)
    print("Archived data. No new training. Elapsed", round(monotonic()-start, 3),
          "s. Longest", round(timer.max_elapsed, 3), "s. Batches", timer.batches,
          "parent peak", working_set_peak())


if __name__ == "__main__":
    try:
        main()
    except Pause as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(75)
