"""Independent checks of the released tables using the sealed integer counts.

No import of the report generator, flight scorer, estimator or resampling code
from autocurriculum.orders. This tool can be used without a browser.
"""
import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction as Q
from hashlib import sha256
import json
from math import lcm
import os
from pathlib import Path
import sys
from time import monotonic
import zlib

START = monotonic()
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import hash_file, read_json
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import exclusive, working_set_peak
from tools.orders_reference import ensure
from tools.orders_resample import bootstrap_columns, draw_counts, enumerate_bootstrap

ORDERS = ["012", "021", "102", "120", "201", "210"]
TAGS = ["empty", "tie", "both"]
SH = [f"SH{i:02}" for i in range(1, 37)]
SC = [f"SC{i:02}" for i in range(1, 17)]
PAIRS = [("live", "peer"), ("live", "prior"), ("live", "clock"), ("joint", "live")]
METRICS = ["h14", "h15", "both", "firm"]
WIDTHS = (107, 89, 71, 53, 35)
MASS = 5*lcm(*WIDTHS)
MAPPING = [b for b, n in enumerate(WIDTHS) for _ in range(n)]


def equal(a, b, label):
    if a != b:
        raise ValueError(f"{label}: {a!r} differs from {b!r}")


def decimal(field, expected):
    ensure(abs(Q(field)-expected) <= Q(1, 10**12), "incorrect rounded percentage " + str(field))


def read_record(stage, key):
    path = ROOT / "runs/1148" / stage / (key + ".bin")
    header, body = path.read_bytes().split(b"\n", 1)
    h = json.loads(header)
    plain = zlib.decompress(body)
    equal(sha256(plain).hexdigest(), h["sha"], "record digest")
    equal(h["split"], key, "record key")
    return json.loads(plain)


def counts(values):
    tally = Counter((x > 0) - (x < 0) for x in values)
    return [tally[1], tally[0], tally[-1]]


def get_table(folder, key):
    with (folder / f"orders_{key}.csv").open(encoding="utf-8", newline="") as stream:
        yield from csv.DictReader(stream)


def index(folder, filename, keys):
    out = {}
    for row in get_table(folder, filename):
        key = tuple(row[k] for k in keys.split())
        ensure(key not in out and None not in row, "duplicate " + filename)
        out[key] = row
    return out


def original_scores(timer, parts):
    """Compute each paired score by deducting individual non-landings."""
    cube = {}
    for split, arms in parts.items():
        timer.check()
        group = cube[split] = {}
        for name, data in arms.items():
            if split.startswith("SC"):
                lookup = dict(data["misses"])
                scores = [[] for _ in range(16)]
                for j in range(16):
                    for i in range(6):
                        a, b = [int(not lookup.get(2*i+x, 0) & (1 << j)) for x in range(2)]
                        scores[j].append([a, b, a*b, a*b*data["firm"][i]])
                    equal([sum(col) for col in zip(*scores[j])], data["hits"][j], "stress counts")
            else:
                scores = [[MASS]*20 for _ in range(16)]
                for position, fail in data["misses"]:
                    person, launch = divmod(position, 355)
                    debit = MASS // (5 * WIDTHS[MAPPING[launch]])
                    for j in range(16):
                        if fail & (1 << j):
                            scores[j][person] -= debit
                for j, row in enumerate(data["hits"]):
                    total = sum(Q(x, 5*n) for x, n in zip(row, WIDTHS, strict=True))
                    equal(sum(scores[j]), total*MASS, "macro total")
            group[name] = scores
    return cube


def compare(timer, folder, main, cube):
    def families():
        for a, b in PAIRS:
            yield "SH", a, b, "landing", main["effects"][a + "-" + b]
        for k in METRICS:
            yield "SC", "joint", "live", k, main["pressure"][k]
    keys = "panel A B metric scope order"
    with timer.batch():
        split_csv = index(folder, "splits", keys + " split")
        overall_csv = index(folder, "effects", keys)
        equal(len(overall_csv), 144, "panel contrasts")
        equal(len(split_csv), 3744, "split contrasts")
    cols = {}
    for panel, a, b, metric, analyses in families():
        names = SH if panel == "SH" else SC
        scale = MASS*20 if names == SH else 6
        n = scale*len(names)
        with timer.batch():
            for scope_index, scope in enumerate(TAGS):
                observed = []
                for order_index, order in enumerate(ORDERS):
                    k = panel, a, b, metric, scope, order
                    j = 5*scope_index+order_index if order_index else 0
                    item = analyses[scope]["rows"][order_index]
                    row = overall_csv.pop(k)
                    sub = []
                    left = right = 0
                    for split in names:
                        def persons(arm):
                            data = cube[split][arm][j]
                            if names == SC:
                                return [z[METRICS.index(metric)] for z in data]
                            return data
                        u, v = persons(a), persons(b)
                        sub.append([x-y for x, y in zip(u, v, strict=True)])
                        la, rb = sum(u), sum(v)
                        left += la
                        right += rb
                        line = split_csv.pop((*k, split))
                        equal([int(line[t]) for t in ("A_units", "B_units", "denominator", "delta_units")],
                              [la, rb, scale, la-rb], "individual partition " + str(k))
                        decimal(line["delta_pp"], Q((la-rb)*100, scale))
                    differences = list(map(sum, sub))
                    delta = sum(differences)
                    observed.append(delta)
                    equal(item["split"], differences, "paired splits")
                    equal(item["signs"], counts(differences), "split signs")
                    equal(item["students"], counts(x for vals in sub for x in vals), "student signs")
                    equal((item["a"], item["b"], item["delta"]), (left, right, left-right), "margins")
                    equal([int(row[t]) for t in ("A_units", "B_units", "denominator", "delta_units")],
                          [left, right, n, delta], "effect table")
                    for unit, nums in (("student", item["students"]), ("split", item["signs"])):
                        equal([int(row[unit+"_"+t]) for t in ("wins", "ties", "losses")],
                              nums, "table signs")
                    decimal(row["delta_pp"], Q(100*delta, n))
                    if scope == "both":
                        terms = [analyses[x]["rows"][order_index]["delta"] for x in ("empty", "tie")]
                        residual = delta+observed[0]-sum(terms)
                        equal(item["interaction"], residual, "interaction")
                        decimal(row["interaction_pp"], Q(100*residual, n))
                    if scope == "both" and names == SH:
                        cols.setdefault(a+"-"+b, []).append(differences)
                        for key, bound in zip(("low_pp", "high_pp"), item["interval"], strict=True):
                            decimal(row[key], Q(100*bound, n))
                    else:
                        equal((row["low_pp"], row["high_pp"]), ("", ""), "unregistered intervals")
                rule = analyses[scope]
                d0, low, high = observed[0], min(observed), max(observed)
                equal([rule[t] for t in ("d0", "minimum", "maximum", "movement")],
                      [d0, low, high, max(abs(x-d0) for x in observed)], "paired envelope")
                pairs = list(zip(ORDERS, observed))
                equal(rule["worst"], [o for o, x in pairs if x == low], "all minima")
                equal(rule["reversals"], [o for o, x in pairs if x*d0 < 0], "reversals")
                equal(rule["zero"], [o for o, x in pairs if not x], "ties")
                if d0 > 0 >= low:
                    equal(Q(*rule["epsilon"]), Q(d0, d0-low), "deployment threshold")
                else:
                    equal(rule["epsilon"], None, "inapplicable threshold")
    ensure(not overall_csv and not split_csv, "unread splits")
    print("Checked 144 contrasts across 3,744 split rows and every paired student sign", flush=True)
    return cols


def quantiles(timer, report, columns, exact):
    main = report["analysis"]
    with timer.batch():
        key, samples = draw_counts(64000, timer.check)
        equal(key, main["bootstrap"]["index_sha256"], "joint draws")
    for name, grid in columns.items():
        method = main["effects"][name]["both"]
        with timer.batch():
            bounds, signature = bootstrap_columns(grid, samples, timer.check)
            equal(bounds, [r["interval"] for r in method["rows"]], "joint exact ranks")
            equal(signature, method["joint"], "joint sum records")
            decision = min(lo for lo, _ in bounds) > 0 and all(counts(v)[0] >= 27 for v in grid)
            equal(decision and main["practice"][name]["adequate"], method["all_supported"], "decision")
            print("Intervals and joint vector", name, "OK", flush=True)
        if name == "live-peer" and exact:
            for i, column in enumerate(grid):
                with timer.batch():
                    values = enumerate_bootstrap(column, timer.check, limit=200000)
                    equal(values, report["numerical"]["rows"][i]["endpoints"], "marginal quantile")
                    print("Exact empirical bootstrap via sparse integer convolution", ORDERS[i],
                          values, flush=True)


def follow_paths(timer, folder, main):
    """Rebuild each first-event and override decomposition from the long cases file."""
    events = defaultdict(Counter)
    identities = set()
    with timer.batch():
        for idx, row in enumerate(get_table(folder, "cases")):
            if idx % 256 == 0:
                timer.check()
            origin = [row[x] for x in ("split", "arm", "seed", "bucket", "index0", "scope", "order")]
            key = tuple(origin)
            ensure(key not in identities, "duplicate case")
            identities.add(key)
            panel = row["split"][:2]
            count = events[panel, row["arm"], row["scope"], row["order"]]
            x, y, z = [int(row[k] == "soft") for k in ("original", "changed", "once")]
            tick = int(row["tick1"])
            for stage in ("original", "changed", "once"):
                loss = row[stage+"_lost1"]
                equal(not loss, row[stage] == "soft", "irreversible event")
            if row["original_lost1"] and int(row["original_lost1"]) < tick:
                equal(row["original_lost1"], row["changed_lost1"], "earlier loss cannot move")
            f, m = int(row["fuel_before"]), int(row["mask"])
            choices = [a for a in range(min(f, 2)+1) if not m or m & (1 << a)]
            equal(row["legal"], " ".join(map(str, range(min(f, 2)+1))), "legal actions")
            equal(row["eligible"], " ".join(map(str, choices)), "eligible actions")
            ensure(len(choices) >= 2 and row["order"] != "012", "spurious departure")
            equal(row["kind"], "tie" if m else "empty", "first cause")
            equal(int(row["original_thrust"]), min(choices), "old thrust")
            equal(int(row["changed_thrust"]), min(choices, key=lambda x: row["order"].index(str(x))),
                  "new thrust")
            count["depart"] += 1
            cause = row["kind"]
            count[cause] += 1
            if x != y:
                label = "gain" if y else "loss"
                count[label] += 1
                count[cause+"_"+label] += 1
                count["one_suffices" if y == z else "only_later"] += 1
                ensure(int(row["minimum_overrides_for_flip"]) > 0, "missing witness")
                if x:
                    count["immediate_loss" if tick == int(row["changed_lost1"]) else "delayed_loss"] += 1
            elif x != z:
                count["cancelled"] += 1
            count["already_lost"] += int(bool(row["original_lost1"]) and int(row["original_lost1"]) < tick)
            weight = 1 if panel == "SC" else MASS//(5*WIDTHS[int(row["bucket"])-1])
            for term, move in ((cause, y-x), ("once", z-x), ("later", y-z), ("change", y-x)):
                count[term+"_units"] += weight*move
        census = index(folder, "mechanism", "panel arm scope order")
        equal(len(census), 112, "mechanism table")
        for k, row in census.items():
            panel, arm, scope, order = k
            j = main["rules"].index([scope, order])
            flow = main["flow"][panel+"-"+arm][j]
            equal(Counter(flow), events[k], "mechanism counts")
            for field in list(row)[5:]:
                equal(int(row[field]), events[k][field], "mechanism export "+field)
        for a, b in PAIRS:
            for row in main["effects"][a+"-"+b]["both"]["rows"]:
                k = row["order"]
                for kind, observed in row["mechanism"].items():
                    l = events["SH", a, "both", k][kind+"_units"]
                    r = events["SH", b, "both", k][kind+"_units"]
                    equal(l-r, observed, "first cause")
        equal(len(identities), sum(x.get("branches", 0) for x in main["controls"].values()),
              "missing changes")
    print("Event ledger and net components", len(identities), "changed flights", flush=True)


def uniform(timer, folder, report):
    proof = report["uniform"]
    with timer.batch():
        raw = {s: read_record("uniform", s)["arms"] for s in SH+SC}
        table = index(folder, "uniform", "panel A B metric")
        equal(len(table), 8, "probability table length")
    for p, group in (("SH", SH), ("SC", SC)):
        with timer.batch():
            panel = proof[p]
            for name, row in panel.items():
                if p == "SC":
                    k = METRICS.index(name)
                    a, b = "joint", "live"
                    denom = 6**48
                    ordinary = report["analysis"]["pressure"][name]
                    per = 6
                else:
                    k, (a, b) = 0, name.split("-")
                    denom = MASS*(6**24)
                    ordinary = report["analysis"]["effects"][name]
                    per = 20*MASS
                rate = []
                for arm in (a, b):
                    q = [Q(raw[s][arm]["scores"][k], raw[s][arm]["n"] * denom) for s in group]
                    rate.append(q)
                delta = [x-y for x, y in zip(*rate)]
                left, right = [sum(x)/len(x) for x in rate]
                common = sum(Q(r["delta"], per*len(group)*6) for r in ordinary["both"]["rows"])
                equal(row["signs"], counts(delta), "uniform partition signs")
                line = table.pop((p, a, b, name if p == "SC" else "landing"))
                for field, key, number in (("a", "A_per_step", left), ("b", "B_per_step", right),
                                           ("delta", "delta_per_step", left-right),
                                           ("global_mean", "delta_uniform_order", common)):
                    equal(Q(row[field]), number, "uniform aggregation")
                    equal(Q(line[key]), number, "uniform export")
                decimal(line["difference_pp"], 100*(left-right-common))
    print("Eight fresh-vs-whole-order summaries verified as rational probabilities", flush=True)


def random_paths(timer, folder, report):
    """Check index completeness from the independent event list, including zeros."""
    with timer.batch():
        rows = index(folder, "random_paths", "split arm seed bucket index0")
        keys = {tuple(r[k] for k in ("split", "arm", "seed", "bucket", "index0"))
                for r in get_table(folder, "cases")}
        equal(keys, set(rows), "flexible flight coverage")
    counts_by_key = defaultdict(Counter)
    stats = defaultdict(Counter)
    labels = ("EE", "ET", "TE", "TT")
    with timer.batch():
        for i, row in enumerate(rows.values()):
            if not i % 128:
                timer.check()
            stress = row["panel"] == "SC"
            key = row["panel"]+"-"+row["arm"]+("-h"+row["h"] if stress else "")
            den = 96 if stress else 720*5*WIDTHS[int(row["bucket"])-1]
            hits = list(map(int,row["hits_by_order"].split()))
            free = list(map(int,row["n_flexible_by_order"].split()))
            ensure(len(hits) == len(free) == 6 and min(free) >= 1, "global orders")
            ensure(set(hits) <= {0,1}, "invalid success")
            fresh, whole, gap = (Q(row[k]) for k in ("fresh","whole","gap"))
            ensure(0 <= fresh <= 1 and whole == Q(sum(hits),6), "invalid exact probability")
            equal(fresh-whole, gap, "single-launch difference")
            equal(sum(Q(row[k]) for k in labels), gap, "step contributions")
            ensure(not gap or max(free) >= 2, "only one flexible decision")
            for label in labels:
                if row["first_type"] != label[0]:
                    equal(Q(row[label]), 0, "wrong first type")
                stats[key][label] += Q(row[label])/den
            c = counts_by_key[key]
            c["flexible"] += 1
            c["repeated"] += int(max(free) >= 2)
            c["positive"] += int(gap>0)
            c["negative"] += int(gap<0)
            c["zero"] += int(not gap)
        equal(dict(counts_by_key), report["randomness"]["counts"], "randomization counts")
        for name, cells in report["randomness"]["terms"].items():
            if name.startswith("h"):
                panel, left, right = "SC", "SC-joint-"+name, "SC-live-"+name
            else:
                panel = "SH"
                left, right = ("SH-"+arm for arm in name.split("-"))
            for tag in labels:
                equal(stats[left][tag]-stats[right][tag], Q(cells[tag]), "probability attribution")
            equal(sum(Q(v) for v in cells.values()), Q(report["uniform"][panel][name]["difference"]),
                  "marginal randomization difference")
    print(len(rows), "flexible launches, all probabilities and event positions checked")


def extend(timer, folder, report):
    proof = report["secondary"]
    with timer.batch():
        curves = index(folder, "curves", "arm order steps")
        records = [read_record("extension", key) for key in SH]
        tests = index(folder, "diagnostics", "A B metric order")
        equal(len(curves), 630, "curve length")
        equal(len(tests), 168, "diagnostics length")
        previous = (40000-max(x["max_tail"] for x in records))//2000
        equal(proof["before_step"], previous*2000, "before schedule tail")
    for j, order in enumerate(ORDERS):
        with timer.batch():
            arms = {}
            for a in proof["curves"]:
                def frac(group):
                    return sum(Q(cell[j], 5*20*width)
                               for cell, width in zip(group, WIDTHS, strict=True))
                members = []
                for r in records:
                    path = [frac(rows) for rows in r["curves"][a]]
                    area = sum((x+y)/40 for x, y in zip(path, path[1:]))
                    lower, higher = map(frac, r["shift"][a])
                    members.append(dict(path=path, auc=area, lower=lower, higher=higher,
                                        worst=Q(r["worst"][a][j], 20*MASS),
                                        end=path[-1], before=path[previous], first=path[0]))
                arms[a] = members
                for tick in range(21):
                    rate = sum(v["path"][tick] for v in members)/36
                    sample = curves.pop((a, order, str(tick*2000)))
                    equal(Q(int(sample["landing_units"]), int(sample["denominator"])), rate, "learning curve")
                    decimal(sample["rate_pct"], 100*rate)
                    equal(rate*MASS*720, proof["curves"][a][j][tick], "curve totals")
            for a, b in PAIRS:
                for metric, grid in proof["effects"][a+"-"+b].items():
                    values = [x[metric]-y[metric] for x,y in zip(arms[a], arms[b], strict=True)]
                    row = grid["rows"][j]
                    equal(sum(values)/36, Q(row["delta"], grid["denominator"]), "diagnostic value")
                    equal(counts(values), row["signs"], "diagnostic signs")
                    decimal(tests.pop((a,b,metric,order))["delta_pp"], sum(values)*100/36)
    ensure(not curves and not tests, "diagnostic coverage")
    print("630 curve points, 168 diagnostics and split signs agree with rational integration", flush=True)


def crossings(timer, report, cube, parts):
    """Check all student sign changes and each contributing launch in the viewer."""
    with timer.batch():
        roster = read_json(ROOT/"runs/1142/config.json")["splits"]
        seen = 0
        for a, b in PAIRS:
            family = a+"-"+b
            signs, splits = Counter(), defaultdict(set)
            profile = Counter()
            def label(symbols):
                return {"-":"negative", "+":"positive", "0":"tied", "-0":"with_losses",
                        "+0":"with_wins", "+-":"mixed", "+-0":"mixed"}["".join(sorted(set(symbols)))]
            def tokens(r):
                return "".join(("+" if x>0 else "-" if x<0 else "0") for x in r)
            blocks = []
            for name in SH:
                people = [[cube[name][a][k][p] - cube[name][b][k][p]
                           for k in (0,11,12,13,14,15)] for p in range(20)]
                block = list(map(sum,zip(*people)))
                blocks.append(block)
                splits[label(tokens(block))].add(name)
                for row in people:
                    profile[tokens(row)] += 1
                    signs[label(tokens(row))] += 1
            observed = report["overlap"][family]
            for name, losers in observed["partitions"].items():
                equal(set(losers),splits[name],"common partitions")
                equal(observed["students"][name],signs[name],"student category")
            equal(dict(profile), observed["patterns"], "six-rule profiles")
            for i, info in enumerate(observed["omission"]):
                scores = [Q(sum(row[i] for k,row in enumerate(blocks) if k != omit),35*20*MASS)
                          for omit in range(36)]
                total = sum(row[i] for row in blocks)
                equal([Q(info["minimum"]),Q(info["maximum"])],[min(scores),max(scores)],"omission range")
                equal(info["reversals"],[name for name,x in zip(SH,scores) if total*x < 0],"reversals")
                equal(info["ties"],[name for name,x in zip(SH,scores) if x == 0],"ties")
            for i, line in enumerate(report["individual"][a+"-"+b]):
                j = 10+i if i else 0
                expected = []
                for name in SH:
                    timer.check()
                    left, right = [cube[name][arm] for arm in (a,b)]
                    for p, seed in enumerate(roster[name]):
                        base = left[0][p]-right[0][p]
                        after = left[j][p]-right[j][p]
                        if base*after < 0:
                            expected.append((name, seed, base, after))
                rows = line["crossings"]
                equal([(r["split"],r["seed"],r["before"],r["after"]) for r in rows],
                      expected, "individual sign changes")
                for r in rows:
                    name = r["split"]
                    origin = sum(WIDTHS[:r["bucket"]-1]) + r["index"]
                    k = 355*roster[name].index(r["seed"]) + origin
                    def hit(arm, cond):
                        return int(dict(parts[name][arm]["misses"]).get(k, 0) & (1 << cond) == 0)
                    difference = (hit(a, j)-hit(b, j)) - (hit(a, 0)-hit(b, 0))
                    ensure(difference*r["after"] > 0 and hit(r["arm"], j) != hit(r["arm"], 0),
                           "irrelevant example")
                    seen += 1
    print(seen, "student-level strict sign reversals checked, with contributing launches", flush=True)


def history(timer, folder, report):
    """Reconstruct post hoc changes from independent bucket fractions and exact lanes."""
    from base64 import b85decode
    with timer.batch():
        section = report["history"]
        ensure(section["post_hoc"] and section["contrast"] == "live-peer", "missing post hoc label")
        grid = index(folder, "history", "steps_or_area order")
        equal(len(grid), 22*6, "history coverage")
        curves = [read_record("extension", key)["curves"] for key in SH]
        raw = [read_record("history", key) for key in SH]
        packed = [b85decode(row["terms"]) for row in raw]
        for k in ("moved", "flipped"):
            equal(section[k], sum(block[k] for block in raw), "departure quantities")
        for i, name in enumerate(SH):
            ensure(len(packed[i]) == 2000, "post hoc lanes in " + name)
    for j, order in enumerate(ORDERS):
        with timer.batch():
            sequence = []
            for tick in range(21):
                data = []
                for c, buf in zip(curves, packed, strict=True):
                    def paired(o):
                        return sum(Q((x[o]-y[o]) * MASS, 5*size)
                                   for x, y, size in zip(c["live"][tick], c["peer"][tick],
                                                        WIDTHS, strict=True))
                    four = [0]*4
                    if j and tick:
                        pos = 100*(tick-1) + 20*(j-1)
                        four = [int.from_bytes(buf[k:k+5], "big", signed=True)
                                for k in range(pos, pos+20, 5)]
                    data.append([paired(j), paired(0), *four])
                sequence.append(data)
            integral = [[sum(sequence[t][i][k] + sequence[t+1][i][k] for t in range(20))
                         for k in range(6)] for i in range(36)]
            for t, block in enumerate(sequence + [integral]):
                n = 720*MASS*(40 if t == 21 else 1)
                actual = (section["area"] if t == 21 else section["frames"][t])["rows"][j]
                line = grid.pop(("auc" if t == 21 else str(t*2000), order))
                equal([line[k] for k in ("panel", "A", "B", "status")],
                      ["SH", "live", "peer", "post_hoc"], "diagnostic label")
                equal(n, int(line["denominator"]), "diagnostic denominator")
                d, base, e, ties, first, local = map(sum, zip(*block, strict=True))
                expected = dict(delta=d, change=d-base, empty=e, tie=ties, interaction=d-base-e-ties,
                                by_empty=first, by_tie=d-base-first, once=local, later=d-base-local)
                for field, value in expected.items():
                    equal(value, actual[field], "mechanism " + field)
                    equal(value, int(line[field+"_units"]), "integer column " + field)
                    decimal(line[field+"_pp"], value*100/n)
                directions = counts([x[0] for x in block])
                equal(actual["signs"], directions, "history signs")
                equal([int(line["split_"+p]) for p in ("wins","ties","losses")], directions,
                      "history sign export")
                for i, scope in enumerate(("empty", "tie"), 2):
                    equal(counts([x[1] + x[i] for x in block]), actual["alone"][scope],
                          "single intervention signs")
    ensure(not grid, "unassigned post hoc observations")
    print("132 post hoc summaries, including all signs and three decompositions", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=15)
    parser.add_argument("--preview", action="store_true", help="local development view")
    parser.add_argument("--exact", action="store_true", help="independent integer convolution")
    args = parser.parse_args()
    timer = ReplayBudget(args.minutes, start=START, allow_acceptance=True)
    folder = ROOT/(".work/round6/preview" if args.preview else "report")
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            index_file = read_json(folder/"orders_index.json")
            equal(len(index_file["outputs"]), 11, "expected eleven report assets plus index")
            for name, entry in index_file["outputs"].items():
                timer.check()
                ensure(name == Path(name).name and name.startswith("orders"), "output file name")
                asset = folder/name
                equal(hash_file(asset), entry["sha256"], "output digest")
                equal(asset.stat().st_size, entry["bytes"], "output size")
            report = read_json(folder/"orders.json")
            analysis = report["analysis"]
            receipt = read_record("analyze", "SH-SC")
            equal(report["digest"], receipt["digest"], "unchanged analysis")
            body = json.dumps(analysis, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                              allow_nan=False).encode("utf-8")
            equal(sha256(body).hexdigest(), receipt["digest"], "actual analysis content")
            parts = {s: read_record("replay", s) for s in SH+SC}
            matrix = original_scores(timer, parts)
        columns = compare(timer, folder, analysis, matrix)
        crossings(timer, report, matrix, parts)
        follow_paths(timer, folder, analysis)
        uniform(timer, folder, report)
        random_paths(timer, folder, report)
        extend(timer, folder, report)
        history(timer, folder, report)
        quantiles(timer, report, columns, args.exact)
    print("All export checks passed", "elapsed", round(monotonic()-START, 3),
          "longest", round(timer.max_elapsed, 3), "peak", working_set_peak())


if __name__ == "__main__":
    main()
