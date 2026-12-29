"""Exploratory 40k deletion intervals. Keep the new and historical panels separate.

Read the original 032 misses here. New observations must pass the complete
ordered replay in replication_languages.py before being reduced in memory.
An omission never modifies training, a raw observation or the main analysis.
"""
import argparse
from csv import DictReader
from fractions import Fraction
import gzip
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
from random import Random
import subprocess
import sys
from time import monotonic
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import atomic
from autocurriculum.replication.enrollment import materialize
from autocurriculum.replication.protocol import Budget, plain
from autocurriculum.runtime import Pause, exclusive, working_set_peak
from tools.replication_endpoint import (FULL, NH, OLD, UNIT, WIDTHS, baseline_inventory, canonical,
                                        ensure, integer, signs, verified)
from tools.replication_node import command, environment, packet_batch

PLAN = "configs/replication-rechecks.json"
DIGEST = "ad29312a6c2bd17d47cf0eed309e38c7dad383f19f963da1ae6959a766442b47"
ARMS = "live", "peer"
PERSON = UNIT//20
WEIGHTS = [PERSON//(5*n) for n in WIDTHS]


def table(content):
    return list(DictReader(StringIO(content.decode("utf8"), newline="")))


def section(name, seeds, groups, counts, by_start, students):
    """Reconcile two projections of the same endpoint before any resampling."""
    ensure(tuple(map(len, groups)) == WIDTHS and len({tuple(p) for g in groups for p in g}) == 355,
           "invalid assignment")
    ensure(len(by_start) == 2 and all(len(hits) == 355 for hits in by_start)
           and all(type(x) is int and 0 <= x <= 20 for hits in by_start for x in hits), "launch tally")
    ensure(len(seeds) == len(counts) == len(students) == len(set(seeds)) == 20, "incomplete pairing")
    cells, offset = [], 0
    for b, group in enumerate(groups):
        end = offset+len(group)
        for arm, values in enumerate(by_start):
            ensure(sum(row[b][arm] for row in counts) == sum(values[offset:end]), "bucket totals")
        cells.append([[*p, by_start[0][i]-by_start[1][i]] for i, p in enumerate(group, offset)])
        offset = end
    people = []
    for i, (seed, hits, row) in enumerate(zip(seeds, counts, students, strict=True)):
        ensure(row["split"] == name and seed == int(row["seed"]) and int(row["denominator"]) == PERSON,
               "student identity or unit")
        ensure(len(hits) == 5 and all(len(cell) == 2 and
               all(type(x) is int and 0 <= x <= WIDTHS[j] for x in cell) for j, cell in enumerate(hits)),
               "student counts")
        values = [sum(w*cell[a] for w, cell in zip(WEIGHTS, hits, strict=True)) for a in range(2)]
        suffix = "" if name in OLD else "_final"
        ensure(values == [int(row[arm+suffix]) for arm in ARMS], "student projection mismatch")
        if name in NH:
            ensure(int(row["dyad"]) == i//2+1 and int(row["partner"]) == seeds[i ^ 1], "partner mismatch")
        people.append(values[0]-values[1])
    return dict(groups=cells, people=people)


def from_misses(info):
    """Count six-order failures from the 1148 sparse 16-bit complement."""
    counts = [[[n, n] for n in WIDTHS] for _ in range(20)]
    hits = [[20]*355 for _ in range(2)]
    for a, arm in enumerate(ARMS):
        seen = set()
        ensure(info[arm]["checks"]["flights"] == 7100, "incomplete SH history")
        for index, word in info[arm]["misses"]:
            ensure(type(index) is int and index not in seen and 0 <= index < 7100
                   and type(word) is int and 1 <= word <= 65535, "invalid miss")
            seen.add(index)
            if word & 0xf801:
                i, s = divmod(index, 355)
                b = sum(mark <= s for mark in (107, 196, 267, 320))
                counts[i][b][a] -= 1
                hits[a][s] -= 1
    return counts, hits


def vectors(sections, guard):
    """Slow direct arithmetic, keeping all 36 splits and dividing retained totals anew."""
    groups = [[{(h, v, f): d for h, v, f, d in block} for block in s["groups"]] for s in sections]
    locations = sorted({key for split in groups for block in split for key in block})
    ensure(len(sections) == 36 and all(tuple(map(len, row)) == WIDTHS for row in groups),
           "missing split or start")
    for k, key in enumerate(locations):
        if k % 32 == 0:
            guard()
        series = []
        bucket = None
        for row in groups:
            value = 0
            for j, g in enumerate(row):
                if key in g:
                    ensure(bucket is None or bucket == j, "changed bucket")
                    bucket = j
                value += Fraction(sum(g.values())-g.get(key, 0), 100*(len(g)-int(key in g)))
            series.append(value)
        yield "coordinates", key, series
    for j, s in enumerate(sections):
        guard()
        for p in range(10):
            kept = tuple(i for i in range(20) if i//2 != p)
            series = [Fraction(sum(r["people"]), UNIT) for r in sections]
            series[j] = Fraction(sum(s["people"][i] for i in kept), 18*PERSON)
            yield "dyads", (j+1, p+1), series


def check_row(labels, base, series, node, exported, prefix):
    """Use exact fractions both for signs and for the published reduced ratio."""
    tally = signs(series)
    changed = [j for j, (v, x) in enumerate(zip(series, base, strict=True))
               if (v > 0, v < 0) != (x > 0, x < 0)]
    unscaled = sum(series)/36
    factor = node["factor"]
    ensure(type(factor) is int and 0 < factor <= 106 and node["signs"] == tally
           and changed == node["changed"] and node["net"] == integer(unscaled, FULL*factor),
           "deletion disagreement")
    lo, hi = node["interval"]
    ensure(type(lo) is type(hi) is int and -FULL*factor <= lo <= hi <= FULL*factor, "interval bounds")
    if exported is not None:
        r = exported
        actual = Fraction(int(r[prefix+"remaining_delta"]), int(r[prefix+"denominator"]))
        ensure(actual == unscaled and tally == [int(r[prefix+k]) for k in ("wins", "ties", "losses")],
               "published omission mismatch")
        if prefix+"changed_splits" in r:
            ensure(r[prefix+"changed_splits"].split() == [labels[j] for j in changed],
                   "changed sign disagreement")
    return [integer(x, UNIT*factor) for x in series]


def witnesses(rows, prior):
    """Select first tied extrema by physical coordinate or by split and pair number."""
    result = {}
    for key, get in (("gap", lambda r: r["net"]), ("lower", lambda r: r["interval"][0]),
                     ("upper", lambda r: r["interval"][1]), ("wins", lambda r: r["signs"][0])):
        for name, fn in (("min", min), ("max", max)):
            row = fn(rows, key=lambda r: Fraction(get(r), 1 if key == "wins" else r["factor"]))
            result[name+"_"+key] = row["key"]
    for j, key in enumerate(prior, 1):
        ensure(any(row["key"] == key for row in rows), "missing prior coordinate")
        result["prior_"+str(j)] = key
    return result


def sample(examples, guard):
    """Replay the endpoint draws directly without frequency columns or adjustment terms."""
    rng = Random(2612281149)
    tally = [[] for _ in examples]
    for j in range(64000):
        if j % 256 == 0:
            guard()
        ids = rng.choices(range(36), k=36)
        for dest, (values, _) in zip(tally, examples, strict=True):
            dest.append(sum(values[i] for i in ids))
    for values, (_, bounds) in zip(tally, examples, strict=True):
        values.sort()
        ensure([values[1599], values[62400]] == bounds, "independent bootstrap disagreement")


def reduce_group(labels, rows, selected):
    def detail(r):
        return dict(key=r["key"], denominator=r["factor"]*FULL, net=r["net"], interval=r["interval"],
                    signs=r["signs"], changed=[labels[j] for j in r["changed"]])
    positive = [r["interval"][0] > 0 for r in rows]
    wide = [r["signs"][0] >= 27 for r in rows]
    return dict(n=len(rows), positive=sum(r["net"] > 0 for r in rows), positive_lower=sum(positive),
                at_least_27=sum(wide), joint=sum(a and b for a, b in zip(positive, wide, strict=True)),
                changes=sum(bool(r["changed"]) for r in rows), lookup=selected,
                witnesses=[detail(r) for r in rows if r["key"] in selected.values()],
                digest=sha256(canonical(rows)).hexdigest())


def exported_coords(rows):
    out = {tuple(int(r[k]) for k in ("height", "velocity", "fuel")): r for r in rows}
    ensure(len(out) == len(rows), "duplicate coordinate in export")
    return out


def node(timer, sections, pairs=False):
    def read():
        packet = canonical(dict(sections=sections, pairs=pairs))
        timeout = min(timer.end-monotonic()-3, 138)
        if timeout < 5:
            raise Pause("too little time to check the deletion panel")
        status = subprocess.run(command("replication_deletions.js"), env=environment(timeout-2),
                                cwd=ROOT, capture_output=True, timeout=timeout, input=packet,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        timer.check()
        ensure(status.returncode == 0, status.stderr.decode("utf8", "replace"))
        return json.loads(status.stdout)

    return packet_batch(timer, "Node deletions" if not pairs else "Node paired deletions", 0, read)


def inspect(timer, labels, sections, base, original, coords, pairs, paired):
    results = node(timer, sections)
    with timer.batch():
        spec = json.loads(verified(ROOT, PLAN, DIGEST))
        ensure(results["base"] == base == [sum(s["people"]) for s in sections]
               and results["original"] == original, "endpoint mismatch")
        selected = {k: witnesses(results[k], spec["prior"] if k == "coordinates" else [])
                    for k in ("coordinates", "dyads")}
        samples = [(base, original)]
        indices = dict(coordinates=0, dyads=0)
        for name, key, series in vectors(sections, timer.check):
            item = results[name][indices[name]]
            indices[name] += 1
            ensure(item["key"] == list(key), "order disagreement")
            if name == "coordinates":
                exported = coords[key]
                prefix = "final_" if labels == NH else ""
            else:
                exported = pairs[key] if labels == NH else None
                prefix = ""
            units = check_row(labels, base, series, item, exported, prefix)
            if item["key"] in selected[name].values():
                samples.append((units, item["interval"]))
        ensure(indices == dict(coordinates=len(coords), dyads=360)
               and (labels == OLD or len(pairs) == 360)
               and all(len(results[k]) == n for k, n in indices.items()), "incomplete deletions")
        data = dict(schema=1, panel=labels[0][:2], exploratory=True, plan=DIGEST,
                    source=sha256(canonical(sections)).hexdigest(), draws=spec["draws"],
                    original=dict(net=sum(base), denominator=FULL, interval=original, signs=signs(base)),
                    checked_intervals=len(samples))
        for k in selected:
            data[k] = reduce_group(labels, results[k], selected[k])
    with timer.batch():
        sample(samples, timer.check)
    if labels == NH:
        census = node(timer, sections, pairs=True)
        ensure(set(census) == {"n", "nonpositive", "below_27", "histogram", "digest"}
               and all(paired[key] == value for key, value in census.items()), "joint deletion mismatch")
        data["coordinate_pairs"] = census
    return data


def publish(timer, data, mode):
    with timer.batch():
        path = ROOT / "docs" / ("replication-deletions-"+data["panel"].lower()+".json")
        tmp = path.with_name("."+path.name+".tmp")
        ensure(mode in ("write", "check") and all(map(plain, (path.parent, path, tmp)))
               and not tmp.exists(), "unsafe destination")
        body = (json.dumps(data, ensure_ascii=True, sort_keys=True, indent=2)+"\n").encode("ascii")
        if mode == "write" and not path.exists():
            timer.check()
            atomic(path, body)
        ensure(path.read_bytes() == body, "receipt differs")
        for k in ("coordinates", "dyads"):
            r = data[k]
            print(k, r["n"], "positive lower", r["positive_lower"], "27 wins or more",
                  r["at_least_27"], "both", r["joint"], "changes", r["changes"])
        print("Checked", data["checked_intervals"], "direct intervals.", path.name, len(body),
              "bytes", sha256(body).hexdigest())


def archived_sections(timer):
    with timer.batch():
        manifest = baseline_inventory(ROOT)

        def read(key):
            return verified(ROOT, key, manifest["records" if key.startswith("runs/") else "outputs"][key])

        panel = json.loads(read("runs/1142/config.json"))["splits"]
        expected = json.loads(read("report/retention.json"))["summary"]["primary"]
        students = table(read("report/retention_students.csv"))
        coords = exported_coords([r for r in table(read("report/retention_omissions.csv"))
                                  if r["steps"] == "40000"])
        ensure(len(students) == 720 and len(coords) == 1782, "missing SH data")
    sections = []
    for j, name in enumerate(OLD):
        with timer.batch():
            groups = json.loads(gzip.decompress(read("runs/1100/"+name+"/sealed.json.gz")))
            header, body = read("runs/1148/replay/"+name+".bin").split(b"\n", 1)
            decoded = zlib.decompress(body)
            ensure(sha256(decoded).hexdigest() == json.loads(header)["sha"], "SH miss digest")
            counts, hits = from_misses(json.loads(decoded))
            sections.append(section(name, panel[name], groups, counts, hits, students[20*j:20*j+20]))
    return sections, expected, coords


def historical(timer, mode):
    sections, expected, coords = archived_sections(timer)
    data = inspect(timer, OLD, sections, expected["split"], expected["interval"], coords, {}, None)
    first = next(r for r in data["coordinates"]["witnesses"] if r["key"] == [15, 1, 6])
    ensure(first["signs"] == [25, 4, 7] and first["changed"] == ["SH11", "SH26"], "SH witness")
    publish(timer, data, mode)


def new_panel(timer, store, rows, released, mode):
    from tools.replication_reweight import compare

    with timer.batch():
        def csv(name):
            return table((ROOT / "report" / ("replication_"+name+".csv")).read_bytes())

        students = csv("students")
        coords = exported_coords(csv("coordinates"))
        dyads = [r for r in csv("omissions") if r["omitted"] == "dyad" and r["measure"] == "final"]
        pairs = {(NH.index(r["split"])+1, int(r["dyad"])): r for r in dyads}
        ensure(len(students) == 720 and len(coords) == released["overlap"]["distinct"]
               and len(pairs) == len(dyads) == 360, "incomplete NH tables")
        sections = []
        for j, (name, row) in enumerate(zip(NH, rows, strict=True)):
            timer.check()
            entry = store.study.panel[name]
            digest, counts = store.outcome(name)
            ensure(row["name"] == name and row["digest"] == digest.hex(), "unverified flight batch")
            hits = [row["stats"][arm]["byStart"] for arm in ARMS]
            sections.append(section(name, entry["seeds"], materialize(entry, "sealed"), counts, hits,
                                    students[20*j:20*j+20]))
        primary = released["primary"]
        base = [r["delta"] for r in primary["rows"]]
        roster = [(label, store.study.panel[label]["seeds"]) for label in NH]
    old, _, _ = archived_sections(timer)
    compare(timer, old, sections, roster, store.study.plan["secondary"]["prior_coordinates"], released)
    data = inspect(timer, NH, sections, base, primary["bootstrap"]["interval"], coords, pairs,
                   released["coordinate_pairs"])
    with timer.batch():
        store.unchanged()
    publish(timer, data, mode)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--historical", action="store_true", required=True)
    parser.add_argument("--receipt", choices=("write", "check"), default="check")
    parser.add_argument("--minutes", type=float, default=10)
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(args.minutes, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        historical(timer, args.receipt)
    print("Elapsed", round(monotonic()-start, 3), "s. Longest", round(timer.max_elapsed, 3),
          "s. Batches", timer.batches, "parent peak", working_set_peak())


if __name__ == "__main__":
    try:
        main()
    except Pause as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(75)
