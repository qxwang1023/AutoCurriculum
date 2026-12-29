"""Descriptive influence diagnostics with exact renormalization after every deletion."""
from collections import defaultdict
from fractions import Fraction
from math import gcd

from .blocks import KEYS
from .enrollment import WIDTHS, require
from .patterns import AREA
from .statistics import DEN, WEIGHTS, signs


def denominator(key):
    return DEN * (AREA if key.startswith("area") else 1)


def ratio(n, d):
    require(d > 0, "nonpositive denominator")
    g = gcd(n, d)
    return [n//g, d//g]


def sign(x):
    return int(x > 0)-int(x < 0)


def concentration(rows):
    """Rank the positive and negative contributions separately, after cancellation within a unit."""
    require(len(set(str(key) for key, _ in rows)) == len(rows), "duplicate unit")
    result = dict(total=sum(delta for _, delta in rows), signs=signs([delta for _, delta in rows]))
    for label, polarity in (("positive", 1), ("negative", -1)):
        values = [(key, polarity*delta) for key, delta in rows if polarity*delta > 0]
        values.sort(key=lambda item: -item[1])
        mass = sum(n for _, n in values)
        half = 0
        acc = 0
        for _, n in values:
            half += 1
            acc += n
            if 2*acc >= mass:
                break
        result[label] = dict(mass=mass, units=len(values), half=half, leaders=values[:5],
                             top_five=sum(n for _, n in values[:5]))
    require(result["positive"]["mass"]-result["negative"]["mass"] == result["total"],
            "signed contributions")
    return result


def drop_one(vector, labels, locations, totals, key):
    """For local bucket total D and removed count C, add (D−nC)/(n−1) old slot weights."""
    first = locations[0][1]
    b = first.bucket
    n, w = WIDTHS[b], WEIGHTS[b]
    scaled = [d*(n-1) for d in vector]
    affected, changed = set(), []
    for i, cell in locations:
        require(cell.start == first.start and cell.bucket == b and i not in affected,
                "inconsistent coordinate group")
        affected.add(i)
        scaled[i] += w*(totals[i][b] - n*getattr(cell, key))
        if sign(vector[i]) != sign(scaled[i]):
            changed.append(labels[i])
    return dict(value=ratio(sum(scaled), denominator(key)*(n-1)), signs=signs(scaled),
                changed=changed, contribution=w*sum(getattr(cell, key) for _, cell in locations))


def drop_set(sections, excluded, key):
    """Direct rational calculation, also for dropping the three earlier cases together."""
    results, removed, changed = [], 0, []
    for section in sections:
        counts = [[0, 0] for _ in WIDTHS]
        for cell in section.points:
            if cell.start in excluded:
                removed += 1
            else:
                counts[cell.bucket][0] += getattr(cell, key)
                counts[cell.bucket][1] += 1
        require(all(n > 0 for d, n in counts), "empty bucket after omission")
        value = sum(Fraction(d, n*100) for d, n in counts)
        results.append(value)
        if sign(value) != sign(section.delta(key)):
            changed.append(section.name)
    q = sum(results) / (36*(AREA if key.startswith("area") else 1))
    return dict(value=[q.numerator, q.denominator], signs=signs(results),
                occurrences=removed, changed=changed)


def affected_bucket_sums(section, key):
    row = [0]*5
    for cell in section.points:
        row[cell.bucket] += getattr(cell, key)
    require(sum(n*w for n, w in zip(row, WEIGHTS, strict=True)) == section.delta(key),
            "coordinate totals disagree with students")
    return row


def coordinate_rows(sections, focus, guard):
    by_point = defaultdict(list)
    for i, section in enumerate(sections):
        require(len(section.points) == 355, "incomplete coordinate map")
        for cell in section.points:
            by_point[cell.start].append((i, cell))
            require(cell.final == cell.live_only-cell.peer_only, "incorrect paired count")
    labels = [block.name for block in sections]
    totals = {key: [affected_bucket_sums(block, key) for block in sections] for key in KEYS}
    vectors = {key: [block.delta(key) for block in sections] for key in KEYS}
    rows = []
    for j, (start, instances) in enumerate(sorted(by_point.items())):
        if j % 64 == 0:
            guard()
        first = instances[0][1]
        result = dict(start=list(start), bucket=first.bucket+1, prior=start in focus,
                      splits=[labels[i] for i, _ in instances],
                      live_only=sum(c.live_only for _, c in instances),
                      peer_only=sum(c.peer_only for _, c in instances))
        for key in KEYS:
            result[key] = drop_one(vectors[key], labels, instances, totals[key], key)
            if start in focus:
                direct = drop_set(sections, {start}, key)
                test = result[key]
                require(all(direct[k] == test[k] for k in ("value", "signs", "changed"))
                        and direct["occurrences"] == len(instances), "named omission mismatch")
        rows.append(result)
    for key in KEYS:
        require(sum(r[key]["contribution"] for r in rows) == sum(vectors[key]),
                "incomplete coordinate weight")
    require(sum(len(r["splits"]) for r in rows) == 36*355, "incorrect number of launch assignments")
    return rows


def drop_split(values, i, d):
    kept = values[:i]+values[i+1:]
    return dict(value=ratio(sum(kept), d*35//36), signs=signs(kept))


def drop_dyad(values, i, pair_delta, d):
    """Retain all 36 splits. The 18 remaining students share the weight of this split."""
    updated = [9*x for x in values]
    updated[i] = 10*(values[i]-pair_delta)
    return dict(value=ratio(sum(updated), d*9), signs=signs(updated))


def range_summary(rows, key):
    require(rows, "empty sensitivity")
    low = min(range(len(rows)), key=lambda i: Fraction(*rows[i][key]["value"]))
    high = max(range(len(rows)), key=lambda i: Fraction(*rows[i][key]["value"]))
    few = min(range(len(rows)), key=lambda i: rows[i][key]["signs"][0])
    return dict(n=len(rows), least=rows[low], greatest=rows[high], fewest_wins=rows[few],
                max_wins=max(r[key]["signs"][0] for r in rows),
                nonpositive=sum(row[key]["value"][0] <= 0 for row in rows))


def influences(sections, coords, focus, guard):
    require(len(sections) == len({row.name for row in sections}) == 36, "incomplete splits")
    results, split_rows, dyad_rows = {}, [], []
    for i, row in enumerate(sections):
        split_rows.append(dict(split=row.name))
        for j in range(10):
            students = row.people[2*j:2*j+2]
            require(len(students) == 2 and all(p["dyad"] == j+1 for p in students), "unpaired student")
            dyad_rows.append(dict(split=row.name, dyad=j+1, seeds=[p["seed"] for p in students]))
    for key in KEYS:
        guard()
        d = denominator(key)
        values = [row.delta(key) for row in sections]
        split = [(r.name, v) for r, v in zip(sections, values, strict=True)]
        person = [(p["seed"], p["live"][key]-p["peer"][key]) for r in sections for p in r.people]
        pair = []
        for i, row in enumerate(sections):
            split_rows[i][key] = drop_split(values, i, d)
            for j in range(10):
                m = 10*i+j
                delta = person[2*m][1]+person[2*m+1][1]
                pair.append(([row.name, j+1], delta))
                dyad_rows[m][key] = dict(delta=delta, **drop_dyad(values, i, delta, d))
        grouped = [affected_bucket_sums(r, key) for r in sections]
        bucket = [(b+1, w*sum(row[b] for row in grouped)) for b, w in enumerate(WEIGHTS)]
        location = [(r["start"], r[key]["contribution"]) for r in coords]
        mass = {k: concentration(items) for k, items in dict(split=split, dyad=pair, student=person,
                                                            bucket=bucket, coordinate=location).items()}
        require(all(r["total"] == sum(values) for r in mass.values()), "lost contributions")
        results[key] = dict(denominator=d, concentration=mass, split=range_summary(split_rows, key),
                            dyad=range_summary(dyad_rows, key), coordinate=range_summary(coords, key),
                            prior_together=drop_set(sections, focus, key))
    # Copy only the requested summary measure. A leader does not need all other omissions.
    for key, record in results.items():
        for group in ("split", "dyad", "coordinate"):
            for label in ("least", "greatest", "fewest_wins"):
                r = record[group][label]
                record[group][label] = {k: v for k, v in r.items() if k == key or k not in KEYS}
    return results, split_rows, dyad_rows
