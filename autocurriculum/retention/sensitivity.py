"""Descriptive omissions and smaller shared launch panels. No new decision rule."""
from collections import defaultdict
from fractions import Fraction
from random import Random

from ..orders.paired import signs
from .protocol import SH, SIZES, require
from .statistics import DEN, PEOPLE


def ratio(q):
    return [q.numerator, q.denominator]


def omission(base, slots, totals):
    """Exact update for one physical coordinate, wherever it was enrolled.

    All quantities in 'totals' and 'slots' are unweighted signed slot counts
    summed over the 20 students. The other four buckets retain their weights.
    """
    changed, pair = [], list(base)
    seen = set()
    for split, bucket, count in slots:
        require(split not in seen, "two copies of a physical start in one split")
        seen.add(split)
        width = SIZES[bucket]
        total = totals[split][bucket]
        after = base[split] + (Fraction(total-count, width-1) - Fraction(total, width)) / 100
        pair[split] = after
        if (base[split] > 0) - (base[split] < 0) != (after > 0) - (after < 0):
            changed.append([SH[split], *ratio(base[split]), *ratio(after)])
    return dict(gap=ratio(sum(pair)/len(pair)), signs=signs(pair), changed=changed)


def coordinate_checks(locations, final, early, guard):
    """Group across splits before any deletion. Never filter paired students."""
    totals = {k: [[0]*5 for _ in SH] for k in ("final", "early")}
    by_start = defaultdict(list)
    for j, name in enumerate(SH):
        guard()
        cells = locations[name]
        require(len(cells) == 355, "incomplete sensitivity grid")
        for (b, _), cell in cells.items():
            for key in totals:
                totals[key][j][b] += cell[key]
            by_start[cell["start"]].append((j, b, cell))
    values = {}
    for key, vector in (("final", final), ("early", early)):
        actual = [sum(Fraction(n, width*100) for n, width in zip(row, SIZES, strict=True))
                  for row in totals[key]]
        require(actual == [Fraction(x, DEN // 36) for x in vector], "coordinate sum " + key)
        values[key] = actual
    rows = []
    for i, (origin, members) in enumerate(by_start.items()):
        if not i % 64:
            guard()
        row = dict(start=list(origin), copies=len(members), slots=len(members)*20,
                   buckets=sorted({b+1 for _, b, _ in members}))
        for key in values:
            subset = [(j, b, cell[key]) for j, b, cell in members]
            row[key] = {"net": sum(v for _, _, v in subset),
                        **omission(values[key], subset, totals[key])}
        rows.append(row)
    require(sum(r["slots"] for r in rows) == PEOPLE*355, "incomplete coordinate coverage")
    return rows


def describe_omissions(rows, focus):
    output = {"count": len(rows), "focus": next(r for r in rows if r["start"] == focus)}
    for label in ("final", "early"):
        gaps = [Fraction(*r[label]["gap"]) for r in rows]
        wins = [r[label]["signs"][0] for r in rows]
        output[label] = dict(low=rows[gaps.index(min(gaps))], high=rows[gaps.index(max(gaps))],
                             min_wins=min(wins), max_wins=max(wins), gap_signs=signs(gaps),
                             first_min_wins=rows[wins.index(min(wins))])
    return output


def sparse(locations, spec, guard):
    """Nested subsets from the same permutation for every arm and student."""
    rng = Random(spec["seed"])
    widths = spec["widths"]
    require(min(widths) > 0 and max(widths) <= min(SIZES), "invalid sparse width")
    table = [[[locations[name][b, i]["final"] for i in range(width)]
              for b, width in enumerate(SIZES)] for name in SH]
    draws = []
    for j in range(spec["draws"]):
        guard()
        values = {n: [] for n in widths}
        for block in table:
            totals = dict.fromkeys(widths, 0)
            for bucket in block:
                ix = rng.sample(range(len(bucket)), len(bucket))
                for n in widths:
                    totals[n] += sum(bucket[k] for k in ix[:n])
            for n in widths:
                values[n].append(totals[n])
        for n in widths:
            draws.append(dict(draw=j, width=n, delta=sum(values[n]), denominator=PEOPLE*5*n,
                              signs=signs(values[n])))
    summaries = []
    for n in widths:
        group = [r for r in draws if r["width"] == n]
        nums = [r["delta"] for r in group]
        wins = [r["signs"][0] for r in group]
        summaries.append(dict(width=n, draws=len(nums), denominator=PEOPLE*5*n, low=min(nums),
                              high=max(nums), signs=signs(nums), min_wins=min(wins), max_wins=max(wins)))
    return summaries, draws


def concentration(values, keys):
    """Fractions of each side's unsigned mass, ranked independently."""
    require(len(values) == len(keys) and len(set(map(str, keys))) == len(keys), "contribution addresses")
    out = dict(signs=signs(values), total=sum(values))
    for sign, key in ((1, "positive"), (-1, "negative")):
        ranking = [j for j in range(len(values)) if sign * values[j] > 0]
        ranking.sort(key=lambda i: -sign * values[i])
        magnitudes = [sign * values[j] for j in ranking]
        out[key] = dict(mass=sum(magnitudes), count=len(ranking),
                        top=sum(magnitudes[:5]), extreme=magnitudes[0] if ranking else 0,
                        first=keys[ranking[0]] if ranking else None,
                        leaders=[keys[j] for j in ranking[:5]])
    require(out["positive"]["mass"]-out["negative"]["mass"] == out["total"],
            "signed contribution balance")
    return out
