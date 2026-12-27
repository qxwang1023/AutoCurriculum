"""Descriptive overlap of winners. No changes to the registered per-order gate."""
from collections import Counter
from fractions import Fraction

from .flight import ORDERS
from .paired import PAIRS, SCALE, SIZES, WEIGHTS, WIDTH, indices, ordinary, require, signs

CATEGORIES = ("positive", "with_wins", "tied", "with_losses", "negative", "mixed")
OPENINGS = ("h14", "h15", "single", "several")


def classify(start):
    from .divergence import feasible
    for h in (14, 15):
        if start == (h, -4, 8):
            return "h"+str(h)
    actions = feasible(start, 24)
    require(bool(actions), "original SH position has no winning continuation")
    return "single" if len(actions) == 1 else "several"


def same_launches(source, analysis, records):
    """Attribute SH only. The two physical coordinates are the only link to SC."""
    names = analysis["sh"]
    slots = Counter()
    groups = {}
    labels = {}
    for name in names:
        source.timer.check()
        view = []
        for b, bucket in enumerate(source.starts(name)):
            for origin in bucket:
                if origin not in labels:
                    labels[origin] = classify(origin)
                category = labels[origin]
                view.append((b,category))
                slots[category] += 1
        require(len(view) == WIDTH, "original SH starts")
        groups[name] = view
    require(sum(slots.values()) == 36*WIDTH and len(labels) == analysis["coverage"]["covered"],
            "coverage across launch groups")
    counts = Counter(labels.values())
    results = {}
    for left, right in PAIRS:
        key = left+"-"+right
        rows = []
        for j, idx in enumerate(indices("both")):
            baseline = analysis["effects"][key]["both"]["rows"][j]
            contributions = {k:0 for k in OPENINGS}
            reduced = []
            for pos, name in enumerate(names):
                source.timer.check()
                arms = records[name]
                view = groups[name]
                kept = [0]*5
                size = [0]*5
                for b, category in view:
                    size[b] += int(category in ("single","several"))
                require(min(size)>0 and tuple(size[:4])==tuple(SIZES[:4]), "wrong retained buckets")
                total = 0
                # All-success cases cancel. Debit only actual misses for each arm.
                for arm, sign in ((left,-1),(right,1)):
                    for p, mask in arms[arm]["misses"]:
                        if mask & (1<<idx):
                            bucket, group = view[p%WIDTH]
                            contributions[group] += sign*WEIGHTS[bucket]
                            total += sign*WEIGHTS[bucket]
                            if group in ("single","several"):
                                kept[bucket] += sign
                require(total == baseline["split"][pos], "contributions changed the partition")
                reduced.append(sum(Fraction(x, 5*20*n) for x,n in zip(kept,size,strict=True)))
            require(sum(contributions.values()) == baseline["delta"], "contribution sum")
            rows.append(dict(order=ORDERS[j], components=contributions, without_both=str(sum(reduced)/36),
                             remaining_signs=signs(reduced)))
        results[key]=rows
    structure = {k:dict(slots=slots[k],unique=counts[k]) for k in OPENINGS}
    return dict(post_hoc=True, panel="SH", groups=structure, pairs=results)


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
