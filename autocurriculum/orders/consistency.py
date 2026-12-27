"""Descriptive overlap of winners. No changes to the registered per-order gate."""
from collections import Counter
from fractions import Fraction

from .flight import ORDERS
from .paired import PAIRS, SCALE, indices, ordinary, require

CATEGORIES = ("positive", "with_wins", "tied", "with_losses", "negative", "mixed")


def sign_pattern(six):
    require(len(six) == 6, "one paired difference per common order required")
    low, high = min(six), max(six)
    if low > 0:
        return "positive"
    if high < 0:
        return "negative"
    if low < 0 < high:
        return "mixed"
    if high:
        return "with_wins"
    return "with_losses" if low else "tied"


def describe_overlap(analysis, records, guard):
    """A 6-entry sign profile belongs to the same partition or person throughout."""
    scores = {name: {a: ordinary(block) for a, block in records[name].items()} for name in analysis["sh"]}
    joint = indices("both")
    result = {}
    for a, b in PAIRS:
        key = a+"-"+b
        rows = analysis["effects"][key]["both"]["rows"]
        require([r["order"] for r in rows] == list(ORDERS), "different column order")
        splits = {k: [] for k in CATEGORIES}
        students, profile = Counter(), Counter()
        for i, (name, panel) in enumerate(scores.items()):
            guard()
            group = [[panel[a][j][p] - panel[b][j][p] for j in joint] for p in range(20)]
            six = [row["split"][i] for row in rows]
            require(list(map(sum, zip(*group, strict=True))) == six, "unpaired block")
            splits[sign_pattern(six)].append(name)
            for item in group:
                students[sign_pattern(item)] += 1
                profile["".join("+" if x > 0 else "-" if x < 0 else "0" for x in item)] += 1
        require(sum(students.values()) == sum(profile.values()) == 720 and
                sum(map(len, splits.values())) == 36, "incomplete winner overlap")
        for j, row in enumerate(rows):
            for symbol, size in zip("+0-", row["students"], strict=True):
                require(size == sum(n for pattern, n in profile.items() if pattern[j] == symbol),
                        "student margin mismatch")
        # Recompute the six whole-order paired means for each leave-one-partition-out sample.
        by_order = []
        for row in rows:
            values = [row["delta"]-v for v in row["split"]]
            n = 35*20*SCALE
            item = dict(order=row["order"], minimum=str(Fraction(min(values), n)),
                        maximum=str(Fraction(max(values), n)),
                        reversals=[s for s, x in zip(scores, values, strict=True) if x*row["delta"] < 0],
                        ties=[s for s, x in zip(scores, values, strict=True) if x == 0])
            if key == "live-peer":
                require([item["minimum"], item["maximum"]] == row["omit_split"],
                        "changed primary influence measure")
            by_order.append(item)
        result[key] = dict(partitions=splits, students={k:students[k] for k in CATEGORIES},
                           patterns=dict(profile), omission=by_order)
    return result
