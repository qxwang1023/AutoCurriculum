"""Exercise the new temporal, intervention and influence calculations on 032 policies.

Load the directly compressed 1142 greedy frames, use neither new students nor
training, and compare against every published 032 ordinary split and student.
"""
import argparse
from csv import DictReader
import os
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

from autocurriculum.codec import fingerprint, read_json
from autocurriculum.orders.inputs import Panel
from autocurriculum.replication.aggregates import describe
from autocurriculum.replication.blocks import reduce_split
from autocurriculum.replication.enrollment import ARMS, require
from autocurriculum.replication.omissions import coordinate_rows, influences
from autocurriculum.replication.patterns import CUTS
from autocurriculum.replication.protocol import FRAMES, Budget, Study, checked
from autocurriculum.replication.statistics import WEIGHTS
from autocurriculum.retention.flight import Frame
from autocurriculum.runtime import Pause, exclusive, working_set_peak


def historical(study):
    root = study.timer.root
    manifest = read_json(root / "versions/032/manifest.json")
    paths = {}
    for file in ("retention.json", "retention_students.csv", "retention_omissions.csv"):
        key = "report/"+file
        paths[file] = checked(root / key, manifest["outputs"][key])
    prior = read_json(paths["retention.json"])["summary"]
    with paths["retention_students.csv"].open(encoding="utf8", newline="") as source:
        pupils = {(r["split"], int(r["seed"])): r for r in DictReader(source)}
    with paths["retention_omissions.csv"].open(encoding="utf8", newline="") as source:
        deleted = {tuple(int(r[k]) for k in ("height", "velocity", "fuel", "steps")): r
                   for r in DictReader(source)}
    require(len(pupils) == 720 and len(deleted) == 2*1782, "incomplete 032 tables")
    return prior, pupils, deleted


def evaluate(panel, name):
    timer = panel.timer
    with timer.batch():
        buckets = panel.starts(name)
        starts = tuple(x for group in buckets for x in group)
    grids = {}
    for pair in panel.jobs[name]:
        with timer.batch():
            for member in panel.members(pair):
                if member.arm not in ARMS:
                    continue
                address = (member.seed, member.arm)
                require(address not in grids, "duplicate recorded student")
                rows = []
                for t in range(len(FRAMES)):
                    timer.check()
                    actual = Frame(member.policy(t)).evaluate(starts)
                    rows.append(actual)
                grids[address] = tuple(rows)
    with timer.batch():
        order = panel.splits[name]
        rows = tuple(tuple(grids[seed, arm] for arm in ARMS) for seed in order)
        return reduce_split(name, buckets, order, rows, ARMS, timer.check)


def compare_split(block, original, pupils):
    for index, frame in enumerate(original["splits"][block.name]):
        a, b = [block.summaries[k] for k in ARMS]
        observed = (a["J"][index], b["J"][index], a["S"][index], b["S"][index],
                    block.shared["J"][index], block.shared["S"][index])
        require(observed == tuple(frame[i] for i in (0, 1, 3, 4, 6, 7)), "split history "+block.name)
    for row in block.people:
        k = block.name, row["seed"]
        expected = pupils[k]
        require(all(int(expected[arm]) == row[arm]["final"] for arm in ARMS), "student endpoint")
        require(int(expected["S_area_delta"]) == row["live"]["area_S"]-row["peer"]["area_S"],
                "student area")


def compare_all(now, old):
    for a, b in zip(now["curves"], old["curves"], strict=True):
        require(all(a[k] == b[k] for k in ("steps", "J", "S")), "changed retention")
    for key in ("J", "S"):
        require(old["areas"][key] == now["areas"][key], "area disagreement")
    require(now["bootstrap_S"]["interval"] == old["bootstrap"]["area_S"], "interval")
    require(now["unweighted_counts"] == old["unweighted_counts"]["J"], "slot count disagreement")
    for i, row in enumerate(now["buckets"]):
        require(all(v == old["buckets"][i]["J"][k] for k, v in row["final"].items()),
                "bucket combination")
    for arm in ARMS:
        require(now["events"][arm] == old["events"][arm], "event disagreement")
    for t, actual, expected in zip(CUTS, now["margins"], old["mechanisms"], strict=True):
        require(all(actual[k] == v for k, v in expected.items() if k != "single"), "scope interaction")
        for scope in ("empty", "tie"):
            joint = actual["scopes"][scope]["joint"]
            require(all(joint[k] == v for k, v in expected["single"][scope].items()), "single scope")
        both = actual["scopes"]["both"]
        past = old["margins"][t]
        require([r["delta"] for r in both["orders"]] == past["deltas"]
                and both["minima_delta"] == past["minima_delta"]
                and both["min_paired"] == past["min_paired"], "six individual margins")


def compare_omissions(rows, old):
    for row in rows:
        for field, steps in (("early", 6000), ("final", 40000)):
            prior = old[*row["start"], steps]
            result = row[field]
            require([int(prior[k]) for k in ("remaining_delta", "denominator")] == result["value"]
                    and result["signs"] == [int(prior[k]) for k in ("wins", "ties", "losses")]
                    and result["changed"] == prior["changed_splits"].split()
                    and len(row["splits"]) == int(prior["copies"])
                    and result["contribution"] == WEIGHTS[row["bucket"]-1]*int(prior["removed_net_slots"]),
                    "wrong coordinate omission " + str(row["start"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=60)
    parser.add_argument("--split", choices=[f"SH{i+1:02}" for i in range(36)])
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(args.minutes, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            study = Study.open(timer)
            original, pupils, deleted = historical(study)
            source = Panel(timer, "SH")
        blocks = []
        for name in ([args.split] if args.split else source.splits):
            block = evaluate(source, name)
            with timer.batch():
                compare_split(block, original, pupils)
                blocks.append(block)
                print(name, "all 21 J/S curves and 20 students matched at", round(monotonic()-start, 3),
                      "s. Peak", working_set_peak(), flush=True)
        if not args.split:
            now = describe(blocks, study.plan, timer)
            with timer.batch():
                compare_all(now, original)
                focus = set(map(tuple, study.plan["secondary"]["prior_coordinates"]))
                coords = coordinate_rows(blocks, focus, timer.check)
                require(len(coords) == 1782, "historical coordinate inventory")
                compare_omissions(coords, deleted)
                effects, splits, pairs = influences(blocks, coords, focus, timer.check)
                require(len(splits) == 36 and len(pairs) == 360, "wrong number of deletion tests")
            print("All events, margins, scopes, trapezoidal integrals and 3,564 historical omissions matched.")
            print("Historical analysis digest", fingerprint([now, effects, coords, splits, pairs]))
    print("Flight checks", len(blocks)*20*2*21*355*16, "training steps 0, wall seconds",
          round(monotonic()-start, 3), "batches", timer.batches, "max", round(timer.max_elapsed, 3),
          "peak bytes", working_set_peak())


if __name__ == "__main__":
    try:
        main()
    except Pause as problem:
        print(problem, file=sys.stderr)
        raise SystemExit(75)
