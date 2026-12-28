"""Exact bucket weights, paired split signs, and the one registered decision."""
from hashlib import sha256
from random import Random
from struct import Struct

from ..codec import fingerprint, read_json
from ..orders.flight import ORDERS
from ..orders.paired import SCALE, WEIGHTS, signs
from .protocol import ARMS, FRAMES, MECHANISM, SC, SH, SIZES, require
from .receipt import EVENTS, SC_FIELDS, SH_FIELDS

PEOPLE = len(SH) * 20
DEN = PEOPLE * SCALE
AREA_FACTOR = 2 * (len(FRAMES) - 1)
# The overlap columns count simultaneous successes of the two paired arms.
PAIRS = {"J": (0, 1, 6), "S": (3, 4, 7), "clock_J": (0, 2, 8), "clock_S": (3, 5, 9)}


def column_totals(rows):
    return [sum(c) for c in zip(*rows, strict=True)]


def weighted(buckets):
    return column_totals([[weight*x for x in row] for weight, row in zip(WEIGHTS, buckets, strict=True)])


def paired(rows, fields, denominator):
    left, right, _ = fields
    a, b, same = (sum(row[k] for row in rows) for k in fields)
    differences = [row[left] - row[right] for row in rows]
    require(sum(differences) == a-b and max(0, a+b-denominator) <= same <= min(a, b),
            "unpaired margins or overlap")
    return {"a": a, "b": b, "denominator": denominator, "delta": a-b,
            "a_only": a-same, "b_only": b-same, "both": same, "neither": denominator-a-b+same,
            "signs": signs(differences), "split": differences}


def point(rows, denominator):
    return {k: paired(rows, fields, denominator) for k, fields in PAIRS.items()}


def integrated(rows):
    """Twice the sum of adjacent trapezoid areas, in frame units."""
    return [2*sum(column) - column[0] - column[-1] for column in zip(*rows, strict=True)]


def bootstrap(endpoint, area, spec, guard):
    size = spec["size"]
    require(len(endpoint) == len(area) == size == len(SH), "bootstrap needs all 36 pairs")
    rng = Random(spec["seed"])
    indices, vectors = sha256(), sha256()
    pack = Struct(">qq").pack
    end, coverage = [], []
    for j in range(spec["draws"]):
        if j % 512 == 0:
            guard()
        ix = rng.choices(range(size), k=size)
        indices.update(bytes(ix))
        u = sum(map(endpoint.__getitem__, ix))
        v = sum(map(area.__getitem__, ix))
        end.append(u)
        coverage.append(v)
        vectors.update(pack(u, v))
    low, high = spec["ranks_zero_based"]
    require(0 <= low < high < len(end), "invalid interval ranks")
    end.sort()
    coverage.sort()
    return {**spec, "indices": indices.hexdigest(), "vectors": vectors.hexdigest(),
            "endpoint": [end[low], end[high]], "area_S": [coverage[low], coverage[high]]}


def decision(interval, wins, practice, threshold):
    if practice and interval[0] > 0 and wins[0] >= threshold:
        return "gain"
    if practice and interval[1] < 0 and wins[2] >= threshold:
        return "loss"
    return "unresolved"


def margins(previous, curves):
    """Use separate arm bounds. Their difference has no directional implication."""
    compare = previous["analysis"]["effects"]["live-peer"]["both"]["rows"]
    grid = previous["secondary"]["curves"]
    output = []
    for t, point_data in enumerate(curves):
        joint = point_data["J"]
        ordered = [[grid[arm][j][t] for j in range(6)] for arm in ARMS["SH"]]
        minima = list(map(min, ordered))
        require(all(x <= upper for x, upper in
                    zip((joint["a"], joint["b"], point_data["clock_J"]["b"]), minima, strict=True)),
                "an intersection exceeds an arm marginal")
        gaps = [a-b for a, b in zip(ordered[0], ordered[1], strict=True)]
        output.append(dict(steps=FRAMES[t], ordered=ordered, minima=minima, deltas=gaps,
                           min_paired=min(gaps), minima_delta=minima[0]-minima[1]))
    for j, (order, item) in enumerate(zip(ORDERS, compare, strict=True)):
        require(item["order"] == order and item["delta"] == output[-1]["deltas"][j]
                and item["signs"] == signs(item["split"]), "031 endpoint mismatch")
    old = [{k: row[k] for k in ("order", "a", "b", "delta", "signs", "interval")}
           for row in compare]
    return output, old


def mechanism(records, curves, baseline):
    rows = []
    for i, t in enumerate(MECHANISM):
        base = baseline[t]["deltas"][0]
        joint = curves[t]["J"]["delta"]
        changes = {}
        for col, scope in enumerate(("empty", "tie")):
            values = []
            for record in records:
                left, right = record.mechanisms[i]
                values.append(sum(w*(a[col]-b[col]) for w, a, b in
                                  zip(WEIGHTS, left, right, strict=True)))
            changes[scope] = dict(delta=sum(values), split=values, signs=signs(values))
        e, tie = (changes[k]["delta"] for k in ("empty", "tie"))
        rows.append(dict(steps=FRAMES[t], original=base, joint=joint, single=changes,
                         change=joint-base, empty=e-base, tie=tie-base,
                         interaction=joint-e-tie+base, denominator=DEN))
    return rows


def events(records):
    result = {}
    for i, arm in enumerate(ARMS["SH"]):
        data = [column_totals([record.events[i][b] for record in records]) for b in range(5)]
        final = [sum(record.frames[-1][b][i] for record in records) for b in range(5)]
        rows = []
        for width, (ever, lost, recovered, again), last in zip(SIZES, data, final, strict=True):
            n = width * PEOPLE
            rows.append([ever, lost, recovered, again, n-ever, n-last, lost-recovered,
                         ever-last-lost+recovered])
        names = [*EVENTS, "never", "unattained", "lost_no_recovery", "recovered_then_failed"]
        result[arm] = {k: dict(total=sum(col), units=sum(w*v for w, v in zip(WEIGHTS, col, strict=True)),
                               by_bucket=list(col))
                       for k, col in zip(names, zip(*rows, strict=True), strict=True)}
    return result


def summary(archive, store):
    """Infer only after sealing. All positions stay in denominators, including final misses."""
    timer = archive.timer
    with timer.batch():
        records = store.all()
        old = read_json(archive.output("orders.json"))
        require(fingerprint(old["analysis"]) == old["digest"]
                and old["analysis"]["denominator"] == DEN, "historical analysis changed")
        gate = old["analysis"]["practice"]
        raw = [records[k] for k in SH]
        for item in raw:
            item.validate()
        per_split = [[weighted(frame) for frame in item.frames] for item in raw]
        curves = [dict(steps=FRAMES[t], **point(group, DEN))
                  for t, group in enumerate(zip(*per_split, strict=True))]
        areas = point([integrated(rows) for rows in per_split], DEN * AREA_FACTOR)
        require(curves[-1]["J"] == curves[-1]["S"] and curves[-1]["clock_J"] == curves[-1]["clock_S"],
                "endpoint identity failed")
        buckets = [point([r.frames[-1][b] for r in raw], n*PEOPLE) for b, n in enumerate(SIZES)]
        counts = point([column_totals(r.frames[-1]) for r in raw], sum(SIZES)*PEOPLE)
        baseline, old_rows = margins(old, curves)
        interventions = mechanism(raw, curves, baseline)
        event = events(raw)
        for arm in ("live", "peer", "clock"):
            result = event[arm]
            require(result["unattained"]["total"] == result["never"]["total"] +
                    result["lost_no_recovery"]["total"] + result["recovered_then_failed"]["total"],
                    "unattained cases not exhausted")
        stress = [dict(steps=FRAMES[t], **dict(zip(SC_FIELDS, column_totals(group), strict=True)))
                  for t, group in enumerate(zip(*(records[k].frames for k in SC), strict=True))]
    with timer.batch():
        plan = archive.plan
        primary = curves[-1]["J"]
        intervals = bootstrap(primary["split"], areas["S"]["split"], plan["bootstrap"], timer.check)
        practice = gate["live-peer"]
        threshold = plan["primary"]["minimum_directional_splits"]
        passed = practice["adequate"]
        verdict = decision(intervals["endpoint"], primary["signs"], passed, threshold)
        return dict(study=plan["number"], denominator=DEN, arms=list(ARMS["SH"]), orders=list(ORDERS),
                    evidence=store.summary(), primary={**primary, "interval": intervals["endpoint"],
                    "practice": passed, "threshold": threshold, "decision": verdict},
                    practice={k: gate[k] for k in ("live-peer", "live-clock")}, curves=curves,
                    areas=areas, buckets=buckets, unweighted_counts=counts, old_endpoint=old_rows,
                    margins=baseline, mechanisms=interventions, events=event, bootstrap=intervals,
                    sc=dict(denominator=6*len(SC), curves=stress),
                    split_fields=list(SH_FIELDS), splits=dict(zip(SH, per_split, strict=True)))
