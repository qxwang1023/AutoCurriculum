"""Independent fraction checks for high-grid stratification and registered omissions.

Only aggregate records are required for audit(). Interval reconstruction uses
transient within-split totals available while rebuilding the report.
"""

from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
from math import lcm
from random import Random

WIDTHS = (58, 120, 96, 72, 48)
SCALE = lcm(*WIDTHS)
HASH = "5d850adb4855df873f5d459534ab49a372ab5e2ed33f685f6d9e62e61bd8ad3f"


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def ratio(row):
    n = row["denominator"]
    a, b = row["live"], row["peer"]
    check(type(a) is type(b) is type(n) is int and n > 0 and 0 <= min(a, b) <= max(a, b) <= n
          and a-b == row["delta"], "incorrect integer ratio")
    return Fraction(a, n), Fraction(b, n)


def member(row, field, item):
    if field == "height_velocity":
        return tuple(row[:2]) == tuple(item)
    key = {"height": 0, "velocity": 1, "fuel": 2, "slack": 4}
    return row[key[field]] == item


def fractions(points, *, wanted=(1, 2, 3, 4, 5), retain=False):
    """Compute each success probability directly from per-coordinate hits."""
    sizes = Counter(pt[3] for pt in points)
    if retain:
        if not points:
            return None
        weights = {b: Fraction(1, WIDTHS[b-1]) for b in sizes}
    else:
        if any(not sizes[b] for b in wanted):
            return None
        weights = {b: Fraction(1, sizes[b]) for b in wanted}
    total = sum(weights[b]*sizes[b] for b in weights)
    return tuple(sum(weights[b] * sum(p[k] for p in points if p[3] == b)
                     for b in weights) / (720*total) for k in (6, 7))


def compare(row, truth):
    if truth is None:
        check("unavailable" in row and "delta" not in row and "interval" not in row,
              "missing condition was scored")
    else:
        check("unavailable" not in row and ratio(row) == truth, "different conditional probabilities")


def check_signs(row, gaps):
    counts = [sum(d > 0 for d in gaps), gaps.count(0), sum(d < 0 for d in gaps)]
    check(row["signs"] == counts and row["no_variation"] == (len(set(gaps)) == 1),
          "incorrect split signs or spread flag")


def reverse_omissions(data, guard):
    """Recover split and dyad totals from mean changes without reading any subject scores."""
    baseline = ratio(data["overall"])
    full = [36*q for q in baseline]
    omissions = data["omissions"]
    names = [data["cohort"] + f"{i:02d}" for i in range(1, 37)]
    check([r["value"] for r in omissions["split"]] == names, "missing split omission")
    restored = []
    for row in omissions["split"]:
        restored.append([x-35*y for x, y in zip(full, ratio(row), strict=True)])
    check([sum(a) for a in zip(*restored, strict=True)] == full, "leave-one-split sums")
    check(all(0 <= x <= 1 and (100*SCALE*x).denominator == 1 for row in restored for x in row),
          "non-integral split total")
    gaps = [a-b for a, b in restored]
    check_signs(data["overall"], gaps)
    for j, row in enumerate(omissions["split"]):
        check_signs(row, gaps[:j]+gaps[j+1:])
    deleted = omissions["dyad"]
    check(len(deleted) == 360, "missing reciprocal omissions")
    for i, name in enumerate(names):
        guard()
        pair_sum = [Fraction(0), Fraction(0)]
        for j in range(10):
            row = deleted[10*i+j]
            check(row["split"] == name and row["dyad"] == j+1, "dyad order changed")
            remaining = []
            for k, new in enumerate(ratio(row)):
                revised = 36*new - (full[k]-restored[i][k])
                omitted = 10*restored[i][k] - 9*revised
                check(0 <= omitted <= 1 and 0 <= revised <= 1
                      and (omitted*10*SCALE).denominator == 1, "non-integral or invalid dyad")
                remaining.append(revised)
                pair_sum[k] += omitted
            check_signs(row, gaps[:i]+[remaining[0]-remaining[1]]+gaps[i+1:])
        check(pair_sum == [10*q for q in restored[i]], "reciprocal pair reweighting")
    return restored


def audit(data, excluded, guard):
    """Check every published pooled selection and every leave-one contrast from marginals."""
    points = data["coordinates"]["rows"]
    check(len(set(tuple(row[:3]) for row in points)) == len(points) == 394
          and [sum(p[3] == j for p in points) for j in range(1, 6)] == list(WIDTHS),
          "different high coordinates or support")
    for h, v, f, b, slack, n, a, p, both, zero in points:
        check(21 <= h <= 24 and -4 <= v <= 1 and 0 <= f <= 24 and n == 720 and slack >= 0
              and b == 1+sum(slack < t for t in (14, 9, 5, 2))
              and 0 <= both <= min(a,p) <= max(a,p) <= 720 and 0 <= zero <= n-a-p+both,
              "incorrect coordinate marginals")
    compare(data["overall"], fractions(points))
    compare(data["coverage"], fractions(points))
    axes = dict(height=range(21, 25), velocity=range(-4, 2), fuel=range(25),
                slack=range(1+max(p[4] for p in points)), height_velocity=product(range(21, 25), range(-4, 2)))
    omissions = data["omissions"]
    for field, support in axes.items():
        for x, group, cut in zip(support, data["conditions"][field], omissions[field], strict=True):
            guard()
            found = tuple(group["value"]) if isinstance(x, tuple) else group["value"]
            check(found == x and group["value"] == cut["value"], "condition identity")
            part = [p for p in points if member(p, field, x)]
            rest = [p for p in points if not member(p, field, x)]
            check(len(part) == cut["removed"] == group["coordinates"], "condition support")
            compare(group, fractions(part, retain=field in ("slack", "fuel")))
            compare(cut, fractions(rest))
    check(len(data["buckets"]) == 5, "incomplete bucket omissions")
    for b, info in enumerate(data["buckets"], 1):
        guard()
        keep = [i for i in range(1,6) if i != b]
        check(info["bucket"] == b and info["width"] == WIDTHS[b-1], "wrong bucket label")
        compare(info["only"], fractions([p for p in points if p[3] == b], wanted=[b]))
        compare(info["without"], fractions([p for p in points if p[3] != b], wanted=keep))
    for j, (point, row) in enumerate(zip(points, omissions["coordinate"], strict=True)):
        if not j % 24:
            guard()
        check(tuple(row["value"]) == tuple(point[:3]) and row["removed"] == 1, "wrong omitted start")
        compare(row, fractions(points[:j]+points[j+1:]))
    rest = [p for p in points if tuple(p[:3]) not in excluded]
    check(394-len(rest) == omissions["other_map_cutoffs"]["removed"] == len(excluded) == 18,
          "wrong historical threshold omission")
    compare(omissions["other_map_cutoffs"], fractions(rest))
    return reverse_omissions(data, guard)


def indices(guard):
    """Uniform variates in place of the main choices() call."""
    uniform = Random(2612281149).random
    digest = sha256()
    result = []
    for j in range(64000):
        if not j % 512:
            guard()
        sample = bytes(int(uniform()*36) for _ in range(36))
        result.append(sample)
        digest.update(sample)
    check(digest.hexdigest() == HASH, "wrong resampled indices")
    return result


def interval(record, gaps, samples, guard):
    """Check 2.5% and 97.5% ranks after reduction to an independent common denominator."""
    if gaps is None:
        check("unavailable" in record, "empty bucket treated as a valid interval")
        return
    check(len(samples) == 64000 and len(gaps) == 36, "partial interval")
    check_signs(record, gaps)
    factor = lcm(*(x.denominator for x in gaps))
    integers = [int(x * factor) for x in gaps]
    values = []
    for j, sample in enumerate(samples):
        if j % 2048 == 0:
            guard()
        values.append(sum(integers[k] for k in sample))
    values.sort()
    check([Fraction(x, record["denominator"]) for x in record["interval"]]
          == [Fraction(values[1599], 36*factor), Fraction(values[62400], 36*factor)], "different interval")


def transient(data, parts, excluded, guard):
    """Check secondary intervals before discarding within-split coordinate counts."""
    coords = data["coordinates"]["rows"]
    check(len(parts) == len(coords) and all(len(block) == 36 for block in parts), "incomplete input")
    samples = indices(guard)

    def gaps(keep, bins=(1, 2, 3, 4, 5)):
        buckets = [[parts[i] for i in keep if coords[i][3] == b] for b in bins]
        if not all(buckets):
            return None
        return [sum(Fraction(sum(column[s][0]-column[s][1] for column in group), 20*len(group))
                    for group in buckets)/len(buckets) for s in range(36)]

    interval(data["overall"], gaps(range(394)), samples, guard)
    count = 1
    for field in ("height", "velocity", "fuel"):
        for row in data["omissions"][field]:
            keep = [i for i, point in enumerate(coords) if not member(point, field, row["value"])]
            interval(row, gaps(keep), samples, guard)
            count += 1
    for j, row in enumerate(data["buckets"], 1):
        keep = [i for i in range(1, 6) if i != j]
        interval(row["without"], gaps(range(394), keep), samples, guard)
        count += 1
    available = [j for j, p in enumerate(coords) if tuple(p[:3]) not in excluded]
    interval(data["omissions"]["other_map_cutoffs"], gaps(available), samples, guard)
    return count + 1
