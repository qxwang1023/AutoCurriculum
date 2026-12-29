"""Check the final cross-panel decomposition and grouped sensitivity from split totals.

Inputs are sparse historical failures and independently evaluated NH launch
counts. There is no pairing between an SH and an NH student.
"""
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import accumulate
from math import lcm

from tools.replication_endpoint import ensure


WIDTHS = (107, 89, 71, 53, 35)
UNIT = lcm(*WIDTHS)
DEN = 36*100*UNIT


def vector(q):
    return [q.numerator, q.denominator]


def signs(xs):
    return [sum(x > 0 for x in xs), sum(x == 0 for x in xs), sum(x < 0 for x in xs)]


def unpack(sections):
    """Reconstruct appearance counts and signed contributions for every coordinate."""
    ensure(len(sections) == 36, "wrong number of splits")
    totals, weights = Counter(), Counter()
    buckets = {}
    for section in sections:
        groups = section["groups"]
        ensure(tuple(map(len, groups)) == WIDTHS, "missing bucket")
        seen = set()
        check = 0
        for b, g in enumerate(groups):
            for h, v, f, net in g:
                key = (h, v, f)
                ensure(key not in seen and buckets.setdefault(key, b) == b and type(net) is int
                       and -20 <= net <= 20, "invalid launch")
                seen.add(key)
                totals[key] += net
                weights[key] += 1
                check += net*(UNIT//WIDTHS[b])
        ensure(check == sum(section["people"]), "nonconservation across projections")
    return {k: (buckets[k], weights[k], totals[k]) for k in sorted(buckets)}


def cross(first, second):
    """Evaluate each observed conditional rate under both observed weights on common support."""
    shared = first.keys() & second.keys()
    ensure(all(first[key][0] == second[key][0] for key in shared), "bucket reassignment")

    def mass(cell):
        group, count, _ = cell
        return Fraction(20*count*(UNIT//WIDTHS[group]), DEN)

    def rate(cell):
        return Fraction(cell[2], 20*cell[1])

    def standardized(weights, rates):
        return sum((mass(weights[k])*rate(rates[k]) for k in shared), Fraction())

    aa, ab, ba, bb = [standardized(a, b) for a in (first, second) for b in (first, second)]
    frequency = ((ba-aa)+(bb-ab))/2
    conditional = ((ab-aa)+(bb-ba))/2
    original, recent = [sum(mass(v)*rate(v) for v in row.values()) for row in (first, second)]
    outside = (recent-bb)-(original-aa)
    ensure(frequency+conditional+outside == recent-original, "unbalanced difference")
    ensure(all(sum(map(mass, row.values())) == 1 for row in (first, second)), "missing weight")
    rows = []
    for label, test in (("positive", lambda x: x > 0), ("negative", lambda x: x < 0),
                        ("zero", lambda x: x == 0), ("unseen", None)):
        keys = ({k for k in first if test(first[k][2])} if test else second.keys()-first.keys())
        item = dict(label=label)
        for panel, points in (("SH", first), ("NH", second)):
            subset = [points[k] for k in keys if k in points]
            item[panel+"_coordinates"] = len(subset)
            item[panel+"_copies"] = sum(c for _, c, _ in subset)
            item[panel+"_units"] = sum((UNIT//WIDTHS[b])*d for b, _, d in subset)
            item[panel+"_weight"] = sum((UNIT//WIDTHS[b])*n*20 for b, n, _ in subset)
            if panel == "NH":
                item["NH_positive"], item["NH_zero"], item["NH_negative"] = signs([d for _, _, d in subset])
        rows.append(item)
    return dict(SH=vector(original), NH=vector(recent), difference=vector(recent-original),
                frequency=vector(frequency), conditional=vector(conditional), unshared=vector(outside),
                common=len(shared), only_SH=sorted(map(list, first.keys()-shared)),
                only_NH=sorted(map(list, second.keys()-shared)), denominator=DEN, by_old_sign=rows)


def remove(groups, excluded, labels, dropped=None):
    """Subtract aggregate removed counts and mass per bucket, preserving all split weights."""
    changed, empty, gaps = [], [], []
    occurrences = 0
    for row, label in zip(groups, labels, strict=True):
        terms = []
        for b, (n, values) in enumerate(zip(WIDTHS, row["groups"], strict=True)):
            if dropped == b:
                occurrences += n
                continue
            removed = [d for h, v, f, d in values if (h, v, f) in excluded]
            occurrences += len(removed)
            if len(removed) == n:
                empty.append([label, b+1])
                continue
            net = sum(p[-1] for p in values)-sum(removed)
            terms.append(Fraction(net, 20*(n-len(removed))))
        if empty:
            continue
        value = sum(terms)/len(terms)
        if signs([value]) != signs([sum(row["people"])]):
            changed.append(label)
        gaps.append(value)
    if empty:
        return dict(empty=empty)
    result = dict(value=vector(sum(gaps)/len(gaps)), signs=signs(gaps), occurrences=occurrences)
    if dropped is None:
        result["changed"] = changed
    return result


def rollup(entries):
    units = [x for _, x in entries]
    item = dict(signs=signs(units), total=sum(units))
    for label, positive in (("positive", True), ("negative", False)):
        ordered = sorted(((k, abs(x)) for k, x in entries if x and (x > 0) == positive),
                         key=lambda p: p[1], reverse=True)
        partial = list(accumulate(n for _, n in ordered))
        mass = partial[-1] if partial else 0
        top = [[k, n] for k, n in ordered[:5]]
        item[label] = dict(mass=mass, units=len(ordered), leaders=top,
                           top_five=sum(n for _, n in top),
                           half=1+sum(2*x < mass for x in partial) if partial else 0)
    return item


def concentration(sections, census, roster):
    people, pairs, splits = [], [], []
    for (name, seeds), row in zip(roster, sections, strict=True):
        entries = row["people"]
        ensure(len(entries) == len(seeds) == 20, "student counts")
        people.extend(zip(seeds, entries, strict=True))
        splits.append((name, sum(entries)))
        pairs.extend(([name, j+1], sum(entries[2*j:2*j+2])) for j in range(10))
    points = [(list(k), (UNIT//WIDTHS[b])*net) for k, (b, _, net) in sorted(census.items())]
    pools = [(j+1, sum(d*(UNIT//WIDTHS[b]) for b, _, d in census.values() if b == j))
             for j in range(5)]
    return dict(split=rollup(splits), dyad=rollup(pairs), student=rollup(people),
                bucket=rollup(pools), coordinate=rollup(points))


def compare(timer, old, new, roster, prior, published):
    labels = [name for name, _ in roster]
    with timer.batch():
        first, recent = unpack(old), unpack(new)
        ensure(cross(first, recent) == published["geography"], "different decomposition")
        focus = set(map(tuple, prior))
        claim = published["concentration"]["final"]
        ensure(claim["denominator"] == DEN and len(focus) == 3 and focus <= recent.keys()
               and claim["concentration"] == concentration(new, recent, roster)
               and claim["prior_together"] == remove(new, focus, labels), "concentration differs")
    count = 0
    for kind, fields in (("height", (0,)), ("speed", (1,)), ("height_speed", (0, 1))):
        with timer.batch():
            groups = defaultdict(set)
            for point in recent:
                groups[tuple(point[i] for i in fields)].add(point)
            expected = published["grouped"][kind]
            for (key, deleted), record in zip(sorted(groups.items()), expected, strict=True):
                timer.check()
                row = remove(new, deleted, labels)
                ensure(record == dict(key=list(key), coordinates=len(deleted),
                                      available="empty" not in row, **row), "group omission "+kind)
                count += 1
    with timer.batch():
        for j, (width, record) in enumerate(zip(WIDTHS, published["grouped"]["bucket"], strict=True)):
            ensure(record == dict(key=[j+1], width=width, available=True,
                                  **remove(new, set(), labels, j)), "four-bucket sensitivity")
            count += 1
    print("Cross-panel components, final concentration, prior triple and", count, "group removals agree.")
