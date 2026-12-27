"""Leave-one-physical-launch and leave-one-partition checks from the release tables.

Recount the affected buckets after omission. Preserve all original observations
and bootstrap results. The count of remaining positive splits is descriptive.
"""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction as Q
from math import lcm
import os
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import read_json
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import exclusive, working_set_peak
from tools.orders_tables import SH, WIDTHS, ORDERS, equal, read_record

SCALE = 5 * 20 * lcm(*WIDTHS)
ORDINALS = (0, 11, 12, 13, 14, 15)


def load(timer):
    with timer.batch():
        frames = {name: read_record("replay", name) for name in SH}
        starts = {name: read_json(ROOT/"runs/1100"/name/"sealed.json.gz") for name in SH}
        inventory = defaultdict(list)
        for name, pools in starts.items():
            equal(tuple(map(len, pools)), WIDTHS, "bucket widths")
            for j, bucket in enumerate(pools):
                for k, origin in enumerate(bucket):
                    inventory[tuple(origin)].append((name, j, k))
        for copies in inventory.values():
            equal(len(set(s for s, _, _ in copies)), len(copies), "repeated start within split")
            equal(len(set(b for _, b, _ in copies)), 1, "repeated start moved buckets")
        grid = {s: {k: dict(v[k]["misses"]) for k in ("peer", "live")} for s, v in frames.items()}
    return grid, inventory


def bucket_net(grid, j):
    def diff(i):
        # Every successful paired launch omitted by the sparse miss format has zero difference.
        return sum(int(bool(grid["peer"].get(i+355*k, 0) & (1 << j))) -
                   int(bool(grid["live"].get(i+355*k, 0) & (1 << j))) for k in range(20))
    raw = list(map(diff, range(355)))
    return [raw[sum(WIDTHS[:b]):sum(WIDTHS[:b+1])] for b in range(5)]


def contribution(bucket):
    return Q(sum(bucket), 100*len(bucket))


def pp(x):
    return f"{100*float(x):+.8f}"


def verify(timer, grid, launches, j, expected):
    with timer.batch():
        values = {}
        by_start = {}
        for name, arms in grid.items():
            timer.check()
            groups = bucket_net(arms, j)
            by_start[name] = groups
            values[name] = sum(map(contribution, groups))
        paired = sum(values.values())/36
        equal([x*SCALE for x in values.values()], expected["split"], "paired differences")
        leave = [sum(v for k, v in values.items() if k != name)/35 for name in values]
        equal(list(map(Q, expected["omit_split"])), [min(leave), max(leave)], "split omission range")
        rows = {}
        for ix, (origin, copies) in enumerate(launches.items()):
            if ix % 64 == 0:
                timer.check()
            reduced = values.copy()
            net = 0
            for name, b, k in copies:
                current = by_start[name]
                new_bucket = current[b][:k] + current[b][k+1:]
                net += current[b][k]
                reduced[name] = sum(contribution(new_bucket if i == b else g)
                                    for i, g in enumerate(current))
            rows[origin] = (sum(reduced.values())/36, sum(x > 0 for x in reduced.values()), net)
        original = expected["omit_launch"]
        for key, choose in (("low", min), ("high", max)):
            origin = tuple(original[key]["origin"])
            equal(Q(original[key]["effect"]), choose(x[0] for x in rows.values()), "extreme effect")
            equal(Q(original[key]["effect"]), rows[origin][0], "named launch")
            equal(original[key]["net"], rows[origin][2], "named net total")
            equal(original[key]["copies"], len(launches[origin]), "named occurrences")
        equal(original["reversals"], sum(x[0]*paired < 0 for x in rows.values()), "omission signs")
        equal(original["zero"], sum(x[0] == 0 for x in rows.values()), "omission zeros")
        smallest = min(rows, key=lambda x: rows[x][1])
        print(expected["order"], "pp", pp(paired), "split omissions", pp(min(leave)), pp(max(leave)),
              "launch omissions", pp(min(rows.values())[0]), pp(max(rows.values())[0]),
              "lowest at", original["low"]["origin"], "observed launch copies", original["low"]["copies"])
        print("positive split counts after deleting one launch", dict(sorted(Counter(x[1] for x in rows.values()).items())),
              "minimum at", smallest, "remaining pp", pp(rows[smallest][0]), flush=True)
        return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=10)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    timer = ReplayBudget(args.minutes, start=START, allow_acceptance=True)
    folder = ROOT / (".work/round6/preview" if args.preview else "report")
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            results = read_json(folder/"orders.json")
            main_rows = results["analysis"]["effects"]["live-peer"]["both"]["rows"]
            equal([x["order"] for x in main_rows], ORDERS, "priorities")
        grid, launches = load(timer)
        equal(len(launches), results["analysis"]["coverage"]["covered"], "unique launches")
        print("Physical launches", len(launches), "assignment counts", dict(Counter(map(len, launches.values()))))
        columns = [verify(timer, grid, launches, j, r) for j, r in zip(ORDINALS, main_rows, strict=True)]
        with timer.batch():
            for pos, name in enumerate(SH):
                all_six = [x[name] for x in columns]
                row = results["primary_splits"][pos]
                equal(row["split"], name, "split label")
                equal(row["minimum"], min(all_six)*SCALE, "weakest order")
                equal(row["maximum"], max(all_six)*SCALE, "strongest order")
                equal(row["sign_change"], min(all_six) < 0 < max(all_six), "partition reversal")
                if min(all_six) <= 0:
                    print(name, [pp(x) for x in all_six])
            print("Wins in all six orders", sum(all(x[name]>0 for x in columns) for name in SH))
    print("Elapsed", round(monotonic()-START, 3), "longest batch", round(timer.max_elapsed, 3),
          "peak", working_set_peak())


if __name__ == "__main__":
    main()
