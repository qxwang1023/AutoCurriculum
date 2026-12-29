"""Exhaustive two-coordinate deletions, without writing a row for every combination."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
from math import comb
from struct import Struct

from .enrollment import WIDTHS, require
from .omissions import affected_bucket_sums, drop_set, ratio
from .statistics import DEN, WEIGHTS, signs


@dataclass(frozen=True, slots=True)
class Contribution:
    start: tuple
    bucket: int
    active: int
    # A present coordinate may have exactly zero adjustment.
    adjustment: tuple
    singly_scaled: tuple


def quantities(sections):
    base = [s.delta("final") for s in sections]
    raw = defaultdict(list)
    for j, section in enumerate(sections):
        totals = affected_bucket_sums(section, "final")
        for point in section.points:
            b = point.bucket
            effect = (totals[b]-WIDTHS[b]*point.final)*WEIGHTS[b]
            raw[point.start].append((j, b, effect))
    out = []
    for start, group in sorted(raw.items()):
        b = group[0][1]
        u = [0]*len(base)
        active = 0
        for i, index, value in group:
            require(b == index and not ((active >> i) & 1), "wrong coordinate identification")
            active |= 1 << i
            u[i] = value
        single = tuple(v*(WIDTHS[b]-1)+t for v, t in zip(base, u, strict=True))
        out.append(Contribution(start, b, active, tuple(u), single))
    return base, out


def paired(base, a, b):
    """Scale every split to one common denominator. The vote is its exact sign."""
    left, right = WIDTHS[a.bucket]-1, WIDTHS[b.bucket]-1
    same = a.active & b.active
    if a.bucket != b.bucket or not same:
        # Separate buckets, or no common affected split.
        return left*right, [x*right + y*left for x, y in
                            zip(a.singly_scaled, b.adjustment, strict=True)]
    # Shared bucket. For a double occurrence, add the two adjustments and
    # divide by n-2. Else the denominator stays n-1. Zero effects still count.
    scale = left*(left-1)
    result = [scale*d + (x+y)*(left-1+((same >> j) & 1))
              for j, (d, x, y) in enumerate(zip(base, a.adjustment, b.adjustment, strict=True))]
    return scale, result


def census(sections, timer):
    with timer.batch():
        base, rows = quantities(sections)
        require(len(rows) > 1 and len(base) == 36, "missing panel")
    counts = Counter()
    digest = sha256()
    encode = Struct(">qIBB").pack
    best = {}
    nonpositive = 0
    for first in range(0, len(rows), 12):
        with timer.batch():
            for i in range(first, min(first+12, len(rows))):
                a = rows[i]
                timer.check()
                for b in rows[i+1:]:
                    scale, values = paired(base, a, b)
                    delta = sum(values)
                    nonpositive += delta <= 0
                    win, tie, loss = signs(values)
                    counts[win, tie, loss] += 1
                    digest.update(encode(delta, scale, win, tie))
                    if "least" not in best or delta*best["least"][1] < best["least"][0]*scale:
                        best["least"] = delta, scale, win, a.start, b.start
                    if "greatest" not in best or delta*best["greatest"][1] > best["greatest"][0]*scale:
                        best["greatest"] = delta, scale, win, a.start, b.start
                    if "fewest_wins" not in best or win < best["fewest_wins"][2]:
                        best["fewest_wins"] = delta, scale, win, a.start, b.start
                    if "most_wins" not in best or win > best["most_wins"][2]:
                        best["most_wins"] = delta, scale, win, a.start, b.start
    with timer.batch():
        require(sum(counts.values()) == comb(len(rows), 2), "incomplete deletion census")
        examples = {}
        for label, (delta, scale, win, a, b) in best.items():
            raw = drop_set(sections, {a, b}, "final")
            require(raw["signs"][0] == win and raw["value"] == ratio(delta, DEN*scale),
                    "different deletion witness")
            examples[label] = dict(starts=[list(a), list(b)], **raw)
        return dict(coordinates=len(rows), n=sum(counts.values()), nonpositive=nonpositive,
                    below_27=sum(n for (w, _, _), n in counts.items() if w < 27),
                    histogram=[[*key, n] for key, n in sorted(counts.items())],
                    digest=digest.hexdigest(), examples=examples)
