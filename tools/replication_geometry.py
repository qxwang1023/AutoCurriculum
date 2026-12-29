"""Check split geometry independently, without a solver or trainer from the project.

Each bit k of a state records that a path landing in the remaining horizon
spends exactly k units. Since all costs are nonnegative, an initial supply f
covers every step of any such path with k <= f.
"""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations, product
import json
import os
from pathlib import Path
from random import Random
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import exclusive, working_set_peak


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def budget_sets(guard):
    """A bottom-up independent feasibility check on all 2,400 candidate starts."""
    earlier = {}
    for _ in range(24):
        guard()
        current = {}
        for height in range(1, 41):
            # At most 24 increments of magnitude one from velocities -4 through 1.
            for speed in range(-28, 26):
                costs = 0
                for thrust in (0, 1, 2):
                    dy = speed - 1 + thrust
                    end = height + dy
                    suffix = int(dy >= -1) if end <= 0 else earlier.get((end, dy), 0)
                    costs |= suffix << thrust
                if costs:
                    current[height, speed] = costs & ((1 << 25) - 1)
        earlier = current
    return earlier


def buckets(exact):
    groups = [[] for _ in range(5)]
    for h, v in product(range(1, 17), range(-4, 2)):
        mask = exact.get((h, v), 0)
        for f in range(25):
            if mask >> f & 1:
                need = f
                break
        else:
            continue
        for f in range(need, 25):
            spare = f - need
            j = 4 if spare <= 1 else 3 if spare <= 4 else 2 if spare <= 8 else 1 if spare <= 13 else 0
            groups[j].append((h, v, f))
    check([len(g) for g in groups] == [536, 445, 356, 267, 178], "physical bucket inventories")
    return groups


def below(stream, bound):
    while True:
        x = stream.getrandbits(bound.bit_length())
        if x < bound:
            return x


def generation():
    rng = Random(2612291150)
    seen = set()
    result = []
    while len(result) < 756:
        x = 5300000000 + below(rng, 1000000000)
        if x not in seen:
            seen.add(x)
            result.append(x)
    return result


def reconstruct(seed, groups):
    stream = Random(seed)
    parts = {"sealed": [], "dev": [], "train": []}
    for bucket in groups:
        order = bucket[:]
        for j in range(len(order), 1, -1):
            k = below(stream, j)
            order[k], order[j-1] = order[j-1], order[k]
        width = len(order) // 5
        parts["sealed"].append(sorted(order[:width]))
        parts["dev"].append(sorted(order[width:2*width]))
        parts["train"].append(sorted(order[2*width:]))
    return parts


def sets(row, groups):
    roles = reconstruct(row["seed"], groups)
    for role, data in roles.items():
        digest = sha256((json.dumps(data, separators=(",", ":")) + "\n").encode("ascii"))
        check(digest.hexdigest() == row["files"][role], "changed " + role)
    return {k: {x for block in v for x in block} for k, v in roles.items()}


def histogram(items):
    counts = Counter(items)
    return dict(pairs=sum(counts.values()), histogram=sorted([k, v] for k, v in counts.items()),
                minimum=min(counts), maximum=max(counts), total=sum(k*v for k, v in counts.items()))


def verify(checkpoint):
    groups = buckets(budget_sets(checkpoint))
    roster = json.loads((ROOT / "configs/replication-roster.json").read_bytes())
    previous = json.loads((ROOT / "runs/1100/manifest.json").read_bytes())["splits"]
    new, old = [], []
    sample = generation()
    for j in range(36):
        checkpoint()
        entry = roster["splits"][f"NH{j+1:02}"]
        check(entry["seed"] == sample[j] and entry["seeds"] == sample[36+20*j:56+20*j],
              "independent student order")
        new.append(sets(entry, groups))
        old.append(sets(previous[f"SH{j+1:02}"], groups))
    check(set(roster["splits"]) == {f"NH{i:02}" for i in range(1, 37)}, "unknown student block")
    check(sum(len(g) for g in groups) == 1782, "launch coverage")
    counts = Counter(x for row in new for x in row["sealed"])
    summary = roster["overlap"]
    check(len(counts) == summary["distinct"] and sum(counts.values()) == 12780, "held-out union")
    check(summary["multiplicity"] == sorted([k, v] for k, v in Counter(counts.values()).items()),
          "coordinate multiplicity")
    for side, field in ((new, "within_new"), (old, "within_old")):
        check(summary[field] == histogram(len(a["sealed"] & b["sealed"])
                                          for a, b in combinations(side, 2)), field)
    for role in ("train", "dev", "sealed"):
        checkpoint()
        pairwise = histogram(len(a["sealed"] & b[role]) for a, b in product(new, old))
        check(summary["new_to_old_sh"][role] == pairwise, "historical cross-role overlap")
        check(summary["distinct_in_old_sh"][role] ==
              len(set(counts) & set().union(*(row[role] for row in old))), role)
    other = histogram(len(a["sealed"] & b["train"]) for a, b in product(new, new) if a is not b)
    check(summary["held_in_other_new_practice"] == other, "other NH practice overlap")
    uncovered = sorted({x for group in groups for x in group} - counts.keys())
    print("Independent ordinary SH assignment verified for all 216 role lists.")
    print("Distinct NH held starts", len(counts), "omitted", uncovered)
    for point in ((15, 1, 6), (15, -4, 8), (4, 1, 3)):
        print("Prior coordinate", point, "NH multiplicity", counts[point])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=5)
    args = parser.parse_args()
    start = monotonic()
    clock = ReplayBudget(args.minutes, start=start, allow_acceptance=True)
    with exclusive():
        clock.begin()
        with clock.batch():
            clock.outer_end = min(clock.outer_end, monotonic() + 145)
            verify(clock.check)
    print("Elapsed", round(monotonic()-start, 3), "s. Longest", round(clock.max_elapsed, 3),
          "s. Peak", working_set_peak(), "bytes")


if __name__ == "__main__":
    main()
