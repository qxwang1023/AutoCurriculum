"""Independent audit from raw bit flags, charged windows and recorded action masks.

Does not invoke a teacher, score a policy, use the path solver or call the primary
analysis. Accepts development records or the two completely scored panels.
"""
import argparse
from base64 import b64decode
from collections import Counter
from fractions import Fraction
from math import isclose, lcm
from pathlib import Path
from random import Random
from statistics import fmean
from struct import unpack
import sys
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.codec import fingerprint, hash_file, read_json
from autocurriculum.runtime import exclusive, working_set_peak


WIDTHS = [107, 89, 71, 53, 35]
DEN = lcm(*WIDTHS)*5*40
FIELDS = ("auc", "end", "firm", "strict", "path", "tie", "unvisited")
TARGETS = [[14, -4, 8], [15, -4, 8]]


def require(value, message):
    if not value:
        raise ValueError(message)


def close(a, b):
    require(isclose(a, b, rel_tol=0, abs_tol=2e-13), f"unequal estimates {a}, {b}")


def certified(path, target=None, field="digest"):
    if target:
        require(hash_file(path) == target, "modified file " + path.name)
    doc = read_json(path)
    if field:
        require(fingerprint({k: v for k, v in doc.items() if k != field}) == doc[field],
                "invalid fingerprint " + path.name)
    return doc


def check_flight(start, masks, landed):
    """Only check the physics of the logged actions. Never plan a trajectory."""
    h, v, f = start
    for tick, digit in enumerate(masks, 1):
        mask = int(digit)
        require(0 <= mask < 2**min(3, f+1), "nonlegal maximizers")
        a = next((j for j in range(3) if mask & (1 << j)), 0)
        f -= a
        h, v = h+v-1+a, v-1+a
        if h < 1 or h > 40 or tick == 24:
            require(tick == len(masks), "extra recorded action after the terminal event")
            require((h < 1 and v >= -1) == bool(landed), "terminal event and flag disagree")
            return
    raise ValueError("incomplete logged trace")


def measures(stored, bucket, stress=False):
    flags, unknown, errors, flights, shifted = stored
    require(len(flags) == 355*21 and not set(flags)-set("01"), "incomplete outcomes")
    rates = Counter({k: 0 for k in FIELDS})
    start = 0
    for b, n in enumerate(WIDTHS):
        value = DEN//(5*n)
        first = flags[start:start+n]
        last = flags[7100+start:7100+start+n]
        samples = sum(flags[t+start:t+start+n].count("1") for t in range(355, 7100, 355))
        rates["auc"] += (value//40)*(first.count("1")+last.count("1")+2*samples)
        rates["end"] += last.count("1")*value
        rates["firm"] += last.count("1")*value
        for x, i, mask in unknown:
            if b == x:
                require(mask in (0, 3, 5, 6, 7), "false launch tie")
                rates["firm"] -= int(last[i])*value
        for x, i, path, pos, point, mask, feasible in errors:
            if x != b:
                continue
            require(last[i] == "0" and int(path[pos-1]) not in feasible, "false error")
            k = "strict" if mask in (1, 2, 4) else "tie" if mask else "unvisited"
            rates[k] += value
        start += n
    require(sum(rates[k] for k in ("strict", "unvisited", "tie", "end")) == DEN,
            "wrong count of disjoint error types")
    require(len(flights) in (1, 21), "incorrect number of B5 observations")
    count = 0
    for t, paths in enumerate(flights, 21-len(flights)):
        bits = flags[t*355+320:(t+1)*355]
        for s, path, hit in zip(bucket, paths, bits, strict=True):
            check_flight(s, path, int(hit))
            count += 1
            if t == 20 and hit == "1" and not set(path)-set("124"):
                rates["path"] += DEN//35
    if stress:
        ix = [bucket.index(s) for s in TARGETS]
        rates["both"] = DEN*int(all(flags[-35+i] == "1" and flights[-1][i][0] in "124" for i in ix))
    return rates, count


def practice(row):
    encoded = zlib.decompress(b64decode(row[1], validate=True))
    data = unpack("<100B80H" if len(encoded) == 260 else "<180H", encoded)
    draws = [data[k:k+5] for k in range(0, 100, 5)]
    steps = [data[k:k+4]+(2000-sum(data[k:k+4]),) for k in range(100, 180, 4)]
    require(all(min(s) >= 0 and sum(s) == 2000 for s in steps), "misallocated interactions")
    vector = []
    n = sum(map(sum, draws))
    for windows in (draws, steps):
        for w in [*windows, list(map(sum, zip(*windows, strict=True)))]:
            vector.extend(d/sum(w) for d in w)
    if len(row) > 7:
        m, tv, tail = row[7]
        vector += [min(m, n)/max(m, n), tv/(2*m*n)]
        require(bool(tail) == (n > m), "bad tail")
    return vector


def match(left, right, expected):
    a = [fmean(col) for col in zip(*left, strict=True)]
    b = [fmean(col) for col in zip(*right, strict=True)]
    ok = True
    for part, first in (("draw", 0), ("step", 105)):
        gaps = [abs(a[i]-b[i]) for i in range(first, first+105)]
        distance = sum(gaps[:100])/40
        maximum = max(gaps[100:])
        ok = ok and distance <= .03 and maximum <= .015
        close(expected[part]["mean_tv"], distance)
        close(expected[part]["max_gap"], maximum)
    if "peer" in expected:
        require(len(b) == 212, "no exchange data")
        close(expected["peer"]["overlap"], b[-2])
        close(expected["peer"]["task_tv"], b[-1])
        ok = ok and b[-2] >= .97 and b[-1] <= .03
    require(ok == expected["adequate"], "independent exposure check differs")


def check_duration(left, right, target):
    """Swap one factor at a time in both orders using independently decoded fractions."""
    require(len(left) == len(right) and len(target) == 5, "unpaired shares")
    for j, bucket in enumerate(target):
        contrasts = []
        empty = 0
        for a, b in zip(left, right, strict=True):
            x, y = a[100+j], b[100+j]
            tx, ty = a[205+j], b[205+j]
            if not x or not y:
                empty += 1
                contrasts.append([x-y, tx-ty, tx-ty, 0.])
                continue
            # Replace the draw share on B's history, and separately on A's history.
            b_with_a = ty*x/y
            a_with_b = tx*y/x
            contrasts.append([x-y, tx-ty, ((b_with_a-ty)+(tx-a_with_b))/2,
                              ((a_with_b-ty)+(tx-b_with_a))/2])
        require(empty == bucket["empty_pairs"], "wrong number of missing practice rates")
        for key, entries in zip(("draw_gap", "step_gap", "draw_contribution", "length_contribution"),
                                zip(*contrasts, strict=True), strict=True):
            close(bucket[key], fmean(entries))


def read_panel(timer, number, study=None):
    folder = timer.root/"runs"/number
    registry = timer.root/"runs/1100"
    enrollment = certified(registry/"manifest.json", field="identity")
    manifest = certified(folder/"manifest.json", field="identity")
    cfg = certified(folder/"config.json", manifest["config"], None)
    lock = certified(folder/"lock.json")
    require(lock["manifest"] == hash_file(folder/"manifest.json"), "wrong lock")
    sealed = cfg["panel"] in ("SH", "SC")
    require(sealed == (study is not None), "wrong panel")
    if sealed:
        for other in ("1142", "1143"):
            require((timer.root/"runs"/other/"scores.json").is_file(), "no interim verification")
        scores = certified(folder/"scores.json")
        require(scores["locks"] == {x: hash_file(timer.root/"runs"/x/"lock.json")
                                    for x in ("1142", "1143")}, "incorrect pair of locks")
        require(set(scores["files"]) == set(manifest["jobs"]), "missing observations")
        for stem, value in study["source"].items():
            require(hash_file(folder/(stem+".json")) == value, "unbound analysis")
        stats = study["fractions"]
    else:
        stats = certified(folder/"results.json")["statistics"]
    table = {m: {} for m in cfg["order"]}
    shares = {m: [] for m in cfg["order"]}
    students = paths = 0
    jobs = []
    for s, seeds in cfg["splits"].items():
        timer.between()
        role = "sealed" if sealed else "dev"
        bucket = certified(registry/s/(role+".json.gz"), enrollment["splits"][s]["archives"][role], None)[4]
        for i in range(0, len(seeds), 2):
            timer.between()
            key = "-".join([s, *map(str, seeds[i:i+2])])
            jobs.append(key)
            receipt = certified(folder/"receipts"/(key+".json"), lock["files"][key], None)
            data = certified(folder/"batches"/(key+".json.gz"), receipt["hash"], None)
            require(receipt["steps"] == 40000*len(data["rows"]) and receipt["extra_steps"] == 0
                    and receipt["key"] == key == data["key"]
                    and data["identity"] == receipt["identity"] == manifest["identity"], "batch mismatch")
            if sealed:
                output = certified(folder/"sealed"/(key+".json.gz"), scores["files"][key])
                require(output["locks"] == scores["locks"] and output["key"] == key, "unbound scores")
                results = output["results"]
            else:
                results = data["dev"]
            identities = [(m, seed) for m in cfg["order"] for seed in seeds[i:i+2]]
            for (m, seed), row, result in zip(identities, data["rows"], results, strict=True):
                rates, events = measures(result, bucket, cfg["panel"] == "SC")
                table[m].setdefault(s, {})[seed] = rates
                shares[m].append(practice(row))
                students += 1
                paths += events
        for m, values in table.items():
            require(list(values[s]) == seeds, "unpaired split")
            for metric, fact in stats[m][s].items():
                actual = Fraction(sum(x[metric] for x in values[s].values()), DEN*len(seeds))
                require(actual == Fraction(fact), f"independent fraction differs {m} {s} {metric}")
    require(jobs == manifest["jobs"] and len(jobs) == len(lock["files"])
            and students == lock["students"] and students*40000 == lock["steps"], "roster changed")
    if sealed:
        for pair, overall in study["match"].items():
            a, b = pair.split("-")
            match(shares[a], shares[b], overall)
            check_duration(shares[a], shares[b], study["diagnostics"]["comparisons"][pair]["buckets"])
            pos = 0
            for name, members in cfg["splits"].items():
                after = pos+len(members)
                match(shares[a][pos:after], shares[b][pos:after], overall["by_split"][name])
                pos = after
    print(number, "raw observations", students, "charged", students*40000,
          "recorded trajectories", paths, "exact fractions identical", flush=True)
    return table


def resample(timer, table, panel, study):
    if panel == "SH":
        reps, seed, lo, count, positive = 64000, 2612261142, 100, 16, 27
    elif panel == "SC":
        reps, seed, lo, count, positive = 32000, 2612261143, 200, 4, 12
    else:
        raise ValueError("not a confirmation family")
    require(len(study["tests"]) == count, "wrong number of primary tests")
    names = sorted(table["clock"])
    size = len(table["clock"][names[0]])
    rng = Random(seed)
    order = [rng.choices(names, k=len(names)) for _ in range(reps)]
    for left, right, field in study["tests"]:
        timer.between()
        answer = study["effects"][left+"-"+right][field]
        totals, student = {}, []
        for name in names:
            delta = [left_row[field]-table[right][name][key][field]
                     for key, left_row in table[left][name].items()]
            require(len(delta) == size, "wrong student count")
            totals[name] = sum(delta)
            student += delta
        denom = DEN*size*len(names)
        require(Fraction(answer["exact_mean"]) == Fraction(sum(totals.values()), denom),
                "paired effect changed")
        dist = sorted(sum(map(totals.__getitem__, indices)) for indices in order)
        for idx, metric in [(lo, "adjusted_low"), (reps-lo, "adjusted_high"),
                            (reps//40, "low"), (reps-reps//40, "high")]:
            close(dist[idx]/denom, answer[metric])
        for prefix, values in [("", list(totals.values())), ("pair_", student)]:
            require((sum(x > 0 for x in values), values.count(0), sum(x < 0 for x in values)) ==
                    tuple(answer[prefix+k] for k in ("positive", "ties", "negative")), "paired signs")
        direction = "unresolved"
        if dist[lo] > 0 and answer["positive"] >= positive:
            direction = "gain"
        if dist[reps-lo] < 0 and answer["negative"] >= positive:
            direction = "loss"
        require(answer["verdict"] == direction, "direction changed")
    print(panel, count, "tests independently reproduced using", reps, "whole-split draws", flush=True)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--development", nargs="+", help="verify the named SD, SF or ST observations only")
    parser.add_argument("--minutes", type=float, default=12)
    args = parser.parse_args(argv)
    timer = SeriesBudget(args.minutes, ROOT, allow_acceptance=True)
    with exclusive(ROOT):
        timer.between()
        if args.development:
            for number in args.development:
                require(len(number) == 4 and number.isascii() and number.isdecimal()
                        and 1101 <= int(number) <= 1141, "choose development only")
                read_panel(timer, number)
        else:
            bindings = {n: hash_file(ROOT/"runs"/n/"lock.json") for n in ("1142", "1143")}
            for n in bindings:
                lock = certified(ROOT/"runs"/n/"lock.json")
                scores = certified(ROOT/"runs"/n/"scores.json")
                require(scores["locks"] == bindings and set(lock["files"]) == set(scores["files"]),
                        "both panels must have complete sealed observations")
            ready = certified(ROOT/"report/support_ready.json")
            data = certified(ROOT/"report/support.json", ready["files"]["support.json"])
            for n, p in [("1142", "SH"), ("1143", "SC")]:
                study = data["panels"][p]
                require(study["panel"] == p, "wrong summary")
                rows = read_panel(timer, n, study)
                resample(timer, rows, p, study)
        print("Independent audit complete. Peak bytes", working_set_peak())


if __name__ == "__main__":
    main(sys.argv[1:])
