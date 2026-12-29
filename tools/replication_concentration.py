"""Read contributions from the student and launch CSVs, independently of the report builder."""
from csv import DictReader
from itertools import accumulate
import json

from tools.replication_endpoint import FULL, NH, WIDTHS, ensure, signs, verified


def ranking(rows, expected):
    """Keep enrollment order for equal magnitudes. The first five units can include a partial tie."""
    ids = [json.dumps(k) for k, n in rows]
    ensure(len(set(ids)) == len(ids), "duplicate contribution")
    values = [n for _, n in rows]
    ensure(all(type(n) is int for n in values) and sum(values) == expected, "lost contribution")
    result = dict(total=expected, signs=signs(values))
    for label, polarity in (("positive", 1), ("negative", -1)):
        side = sorted(([k, abs(v)] for k, v in rows if v*polarity > 0), key=lambda t: -t[1])
        mass = sum(n for _, n in side)
        cumulative = accumulate(n for _, n in side)
        reached = next((j for j, n in enumerate(cumulative, 1) if n >= (mass+1)//2), 0)
        result[label] = dict(units=len(side), mass=mass, leaders=side[:5],
                             top_five=sum(n for _, n in side[:5]), half=reached)
    return result


def launch_totals(points, key):
    """The final difference is also available as two raw counts before weighting."""
    units, buckets = [], [0]*5
    limit = 40 if key.startswith("area_") else 1
    for row in points:
        b = int(row["bucket"])-1
        ensure(0 <= b < 5, "unknown bucket")
        address = [int(row[k]) for k in ("height", "velocity", "fuel")]
        weight = FULL//(720*5*WIDTHS[b])
        gross = int(row[key+"_contribution"])
        difference, remainder = divmod(gross, weight)
        slots = 20*int(row["copies"])
        ensure(not remainder and 0 < slots <= 720 and abs(difference) <= slots*limit,
               "nonintegral or out-of-range coordinate contribution")
        if key == "final":
            a, b_only = int(row["live_only"]), int(row["peer_only"])
            ensure(min(a, b_only) >= 0 and a+b_only <= slots and a-b_only == difference,
                   "coordinate discordance")
        buckets[b] += gross
        units.append((address, gross))
    ensure(units == sorted(units), "coordinate ordering")
    return units, list(enumerate(buckets, 1))


def student_totals(people, roster, key):
    slots, pairs, splits = [], [], []
    limit = FULL//720*(40 if key.startswith("area_") else 1)
    ensure(len(people) == 720 and tuple(roster) == NH, "incomplete enrollment")
    for i, name in enumerate(NH):
        ids = roster[name]["seeds"]
        ensure(len(ids) == 20, "wrong group size")
        for j, seed in enumerate(ids):
            row = people[20*i+j]
            ensure(row["split"] == name and int(row["seed"]) == seed and int(row["member"]) == j+1
                   and int(row["partner"]) == ids[j^1] and int(row["dyad"]) == j//2+1,
                   "different dyad")
            a, b = int(row["live_"+key]), int(row["peer_"+key])
            ensure(0 <= min(a, b) <= max(a, b) <= limit, "out-of-range student result")
            slots.append((seed, a-b))
            if j % 2:
                pairs.append(([name, j//2+1], slots[-2][1]+slots[-1][1]))
        splits.append((name, sum(n for _, n in slots[-20:])))
    return slots, pairs, splits


def final_rates(person, cells):
    """Check endpoint rates before grouping, including the weakest of the five buckets."""
    scale = FULL//720
    ensure(len(cells) == 10 and int(person["denominator"]) == scale and
           int(person["area_denominator"]) == 40*scale, "incomplete student")
    for j, arm in enumerate(("live", "peer")):
        rates = [count*(scale//n) for count, n in zip(cells[j::2], WIDTHS, strict=True)]
        ensure(max(rates) <= scale and
               int(person[arm+"_final"])*5 == sum(rates) and int(person[arm+"_B5"]) == rates[-1]
               and int(person[arm+"_worst"]) == min(rates), "different student rates")


def check(folder, index, data, roster, blocks):
    def load(label, count):
        path = "replication_"+label+".csv"
        body = verified(folder, path, index["outputs"][path]["sha256"])
        reader = DictReader(body.decode("ascii").splitlines(), strict=True)
        rows = list(reader)
        ensure(len(rows) == count and len(set(reader.fieldnames)) == len(reader.fieldnames)
               and all(None not in row and None not in row.values() for row in rows),
               "incomplete "+label+" table")
        return rows

    people = load("students", 720)
    points = load("coordinates", 1780)
    ensure(len(blocks) == 36 and all(len(raw) == 200 for raw in blocks), "incomplete score blocks")
    for i, person in enumerate(people):
        start = 10*(i % 20)
        final_rates(person, blocks[i//20][start:start+10])
    analysis = data["analysis"]
    frames = analysis["curves"]
    measures = dict(early=frames[3]["J"], final=frames[20]["J"],
                    area_J=analysis["areas"]["J"], area_S=analysis["areas"]["S"])
    for key, measure in measures.items():
        students, pairs, splits = student_totals(people, roster, key)
        locations, buckets = launch_totals(points, key)
        ensure([v for _, v in splits] == measure["split"], "split contribution "+key)
        for (b, amount), row, n in zip(buckets, analysis["buckets"], WIDTHS, strict=True):
            ensure(row["bucket"] == b and row["width"] == n
                   and amount*720*5*n == FULL*row[key]["delta"], "bucket contribution "+key)
        parts = dict(student=students, dyad=pairs, split=splits, coordinate=locations, bucket=buckets)
        expected = {label: ranking(rows, measure["delta"]) for label, rows in parts.items()}
        ensure(expected == data["concentration"][key]["concentration"], "concentration mismatch "+key)
