"""Post hoc endpoint audit. Follow a new priority for a prefix, then always use 012."""
import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from autocurriculum.codec import hash_file, read_json
from autocurriculum.runtime import exclusive, working_set_peak
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import panels, ready, replayed
from tools.orders_reference import Archive, ensure, play
from tools.orders_swaps import WIDTHS, BASE, CONTRASTS, NAMES_SH
from tools.orders_verify import FOCUS, NAMES, RULES, TABLES


def decision(mask, fuel, rule):
    """Fresh scan over the digits. Return the two actions on one physical state."""
    n = min(2, fuel)
    ensure(0 <= n <= 2 and type(mask) is int and 0 <= mask < 2 << n, "mask or fuel")
    options = mask or (2 << n)-1
    original = (options & -options).bit_length()-1
    scope, order = RULES[rule]
    if scope != "both" and scope != ("tie" if mask else "empty"):
        return original, original
    return original, next(int(x) for x in order if options & (1 << int(x)))


def row_at(rows, key, state):
    address = key(*state)
    if address not in rows:
        return 0
    observed = rows[address]
    ensure(len(observed) == 21 and observed[20] > 0, "bad final row")
    return observed[20]


def trial(origin, rows, key, rule, stop=0, force=()):
    """Run from launch with cutoff or selected overrides. Return *offered* changes too."""
    ensure(0 <= stop <= 24 and not (stop and force), "cutoff")
    h, v, f = origin
    marks = []
    choices = []
    for t in range(1, 25):
        m = row_at(rows, key, (h, v, f))
        old, alternative = decision(m, f, rule)
        if alternative != old:
            marks.append((t, alternative, m, (h, v, f)))
        if t in force:
            ensure(old != alternative, "not a switch")
        a = alternative if t <= stop or t in force else old
        choices.append(a)
        f -= a
        v += a-1
        h += v
        if h <= 0:
            status = "soft" if v >= -1 else "crash"
            break
        if h > 40:
            status = "escape"
            break
    else:
        status = "timeout"
    ensure(all(1 <= x <= t for x in force), "switch after terminal")
    return status, marks, bytes(choices)


def suffix(state, spent, rows, key):
    """Independent 012 continuation. Keep original clock and check termination first."""
    h, v, f = state
    while True:
        if h < 1:
            return "soft" if v >= -1 else "crash"
        if h > 40:
            return "escape"
        if spent == 24:
            return "timeout"
        table = TABLES[0][min(f, 2)]
        action = table[row_at(rows, key, (h, v, f))]
        h, v, f = h+v-1+action, v-1+action, f-action
        spent += 1


def prefixes(origin, rows, key, rule, base, changed):
    """Prefix scan by marks. Also verify all 25 absolute time cutoffs from launch."""
    h, v, f = origin
    marks, sequence = [], [base[3]]
    for t, (m, a) in enumerate(zip(changed[0], changed[1]), 1):
        before = (h, v, f)
        ensure(m == row_at(rows, key, before), "physical row")
        old = TABLES[0][min(f, 2)][m]
        h, v, f = h+v-1+a, v+a-1, f-a
        if old != a:
            marks.append((t, a, m, before))
            sequence.append(suffix((h, v, f), t, rows, key))
    ensure(marks and sequence[-1] == changed[3], "prefix endpoint")
    index = 0
    for cutoff in range(25):
        end, offered, chosen = trial(origin, rows, key, rule, cutoff)
        if index < len(marks) and marks[index][0] == cutoff:
            index += 1
        ensure(end == sequence[index], "time cutoff and prefix disagree")
        if cutoff in (0, 24):
            ensure(chosen == (changed if cutoff else base)[1], "action stream")
        if cutoff == 24:
            ensure(marks == offered, "all opportunities on changed trajectory")
    return marks, sequence


def shortest(origin, rows, key, rule, target):
    """Every one-switch candidate starts on 012. Every second starts on the new path."""
    initial, offered, _ = trial(origin, rows, key, rule)
    ensure((initial == "soft") != target, "observed change required")
    options = []
    for mark in offered:
        result, after, _ = trial(origin, rows, key, rule, force=(mark[0],))
        options.append((mark, after, result))
    single = [(x,) for x, _, status in options if (status == "soft") == target]
    if single:
        return single
    pairs = []
    for first, following, _ in options:
        for second in following:
            if second[0] <= first[0]:
                continue
            result = trial(origin, rows, key, rule, force=(first[0], second[0]))[0]
            if (result == "soft") == target:
                pairs.append((first, second))
    ensure(pairs, "requires more than two changes")
    return pairs


def bits(values):
    return tuple(int(x == "soft") for x in values)


def path_shape(values):
    jumps = [j for j in range(1, len(values)) if values[j] != values[j-1]]
    if not jumps:
        return "constant", jumps
    if values[0] == values[-1]:
        return "temporary", jumps
    if len(jumps) >= 3:
        return "oscillating", jumps
    return ("first" if jumps[0] == 1 else "later"), jumps


def load_events(timer, folder):
    with timer.batch():
        index = read_json(folder/"orders_index.json")
        source = folder/"orders_cases.csv"
        ensure(index["study"] == "1148" and hash_file(source) == index["outputs"][source.name]["sha256"],
               "damaged event list")
        entries = defaultdict(lambda: defaultdict(dict))
        with source.open(encoding="utf-8-sig", newline="") as stream:
            for n, row in enumerate(csv.DictReader(stream)):
                if n % 256 == 0:
                    timer.check()
                k = row["arm"], int(row["seed"]), int(row["bucket"])-1, int(row["index0"])
                job = RULES.index((row["scope"], row["order"]))
                dest = entries[row["split"]][k]
                ensure(job and job not in dest, "duplicate departure")
                dest[job] = row
        ensure(set(entries) <= set(NAMES), "unregistered partition")
        return entries


def difference(k, m):
    return sum((x[m] != TABLES[0][k][m]) << r for r, x in
               enumerate(table[k] for table in TABLES))


OPPORTUNITY = [[difference(k, m) for m in range(2 << k)] for k in range(3)]


def available(base, fuel):
    records = 0
    for m, a in zip(base[0], base[1]):
        records |= OPPORTUNITY[min(2, fuel)][m]
        fuel -= a
    return records


class Findings:
    def __init__(self):
        self.shapes = Counter()
        self.summary = Counter()
        self.witness = Counter()
        self.examples = {}
        self.receipts = {}
        self.values = Counter()
        self.marks = Counter()

    def event(self, rule, row, origin, rows, key, original):
        changed = play(origin, rows, key, 20, TABLES[rule])
        marks, results = prefixes(origin, rows, key, rule, original, changed)
        key0 = row["split"], row["arm"], row["seed"], row["bucket"], row["index0"]
        ensure(origin == tuple(int(row[k]) for k in ("h", "v", "fuel")), "wrong launch")
        ensure((marks[0][0], marks[0][1], marks[0][2]) ==
               tuple(int(row[k]) for k in ("tick1", "changed_thrust", "mask")), "changed action")
        ensure(marks[0][3] == tuple(int(row[k]) for k in
               ("height_before", "velocity_before", "fuel_before")), "first changed state")
        ensure((results[0], results[1], results[-1]) ==
               (row["original"], row["once"], row["changed"]), "outcomes")
        success = bits(results)
        shape, jumps = path_shape(success)
        link = row["link"]
        ensure(link not in self.receipts, "duplicate location")
        self.receipts[link] = [(t, m, s, TABLES[0][min(2, s[2])][m], a, end)
                                for (t, a, m, s), end in zip(marks, results[1:], strict=True)]
        reason = lambda j: "tie" if marks[j-1][2] else "empty"
        identity = (key0[0][:2], key0[1], rule)
        self.shapes[identity, shape] += 1
        self.summary["departure"] += 1
        self.summary["marks"] += len(marks)
        self.summary["multiple"] += len(marks) > 1
        self.summary[shape] += 1
        self.marks[identity, len(marks)] += 1
        self.examples.setdefault((shape, len(marks)), (row["link"], results, marks))
        if jumps:
            self.summary["gain_steps"] += sum(success[j] > success[j-1] for j in jumps)
            self.summary["loss_steps"] += sum(success[j] < success[j-1] for j in jumps)
            self.summary["different_row_kind"] += reason(1) != reason(jumps[-1])
            self.summary["first_jump_"+str(jumps[0])] += 1
            self.summary["last_jump_"+str(jumps[-1])] += 1
        if success[0] != success[-1]:
            options = shortest(origin, rows, key, rule, bool(success[-1]))
            first = options[0]
            witness = tuple(tuple(map(int, q.split("="))) for q in row["ticks_actions"].split())
            ensure(witness == tuple(m[:2] for m in first), "shortest certificate")
            ensure(len(witness) == int(row["minimum_overrides_for_flip"]), "witness size")
            essential = all(item[0] == marks[0] for item in options)
            self.summary["flips"] += 1
            self.summary["min"+str(len(first))] += 1
            self.summary["unique_witness"] += len(options) == 1
            self.summary["necessary_first"] += essential
            self.summary["shorter_than_prefix"] += len(first) < jumps[0]
            self.summary["improvement"] += success[-1]
            label = (len(first), len(options), essential, "".join("T" if m[2] else "E" for m in first))
            self.witness[identity, label] += 1
            self.examples.setdefault(("witness", label), (row["link"], first, results))
        else:
            ensure(not row["ticks_actions"] and row["minimum_overrides_for_flip"] in ("0", ""),
                   "spurious witness")
        return success

    def reduce(self, label, arm, r, series, weight):
        self.values[label, arm, r, "base"] += series[0]*weight
        self.values[label, arm, r, "end"] += series[-1]*weight
        for j in range(1, len(series)):
            self.values[label, arm, r, j] += (series[j]-series[j-1])*weight


def together(a, b, firm=1):
    return tuple(firm*a[min(k, len(a)-1)]*b[min(k, len(b)-1)]
                 for k in range(max(len(a), len(b))))


def check_split(timer, archive, name, reference, entries, finding, pilot):
    started = monotonic()
    sc = name.startswith("SC")
    with timer.batch():
        seeds = archive.cfg["splits"][name]
        starts = [[tuple(p) for p in group] for group in archive.starts(name)]
        ensure(tuple(map(len, starts)) == WIDTHS, "buckets")
        launches = [(b, i, origin) for b, group in enumerate(starts) for i, origin in enumerate(group)]
        if sc:
            launches = [(4, starts[4].index(p), p) for p in FOCUS]
        arms = ("live", "joint") if sc else NAMES_SH
        ensure(set(reference) == set(arms), "arm coverage")
        missed = {arm: dict(reference[arm]["misses"]) for arm in arms}
        seen = {arm: [] for arm in arms}
        counts = {arm: [[0]*(4 if sc else 5) for _ in RULES] for arm in arms}
        n = 1 if pilot else len(seeds)//2
    for pair in range(n):
        with timer.batch():
            for arm, seed, rows, observations in archive.pair(name, pair):
                timer.check()
                if arm not in arms:
                    continue
                who = len(seen[arm])
                ensure(seeds[who] == seed, "student order")
                seen[arm].append(seed)
                key = archive.keys[arm]
                histories = []
                firm = 1
                constant = [0]*5
                for j, (b, i, origin) in enumerate(launches):
                    if j % 64 == 0:
                        timer.check()
                    finding.summary["launches"] += 1
                    base = play(origin, rows, key, 20, TABLES[0])
                    ok = int(base[3] == "soft")
                    ensure(str(ok) == observations[0][7100+sum(WIDTHS[:b])+i], "baseline")
                    events = entries.pop((arm, seed, b, i), {})
                    ensure(available(base, origin[2]) == sum(1 << r for r in events),
                           "absent or extra departure")
                    expected = missed[arm].get(who*len(launches)+j, 0)
                    if not sc and not events:
                        ensure(expected == ((1 << len(RULES))-1)*(1-ok), "unchanged flight")
                        constant[b] += ok
                        continue
                    series = [(ok,)] * len(RULES)
                    for r, row in events.items():
                        timer.check()
                        series[r] = finding.event(r, row, origin, rows, key, base)
                    ensure(expected == sum((1-s[-1]) << r for r, s in enumerate(series)),
                           "incorrect final results")
                    if sc:
                        histories.append(series)
                        firm *= int(base[0][0] in (1, 2, 4))
                    else:
                        for r, values in enumerate(series):
                            counts[arm][r][b] += values[-1]
                            finding.reduce("SH", arm, r, values, BASE//WIDTHS[b])
                if sc:
                    ensure(firm == reference[arm]["firm"][who], "uniqueness")
                    for r, (left, right) in enumerate(zip(*histories)):
                        bundle = (left, right, together(left, right), together(left, right, firm))
                        for idx, (metric, values) in enumerate(zip(("14", "15", "both", "firm"), bundle)):
                            counts[arm][r][idx] += values[-1]
                            finding.reduce("SC-"+metric, arm, r, values, 1)
                else:
                    for r in range(len(RULES)):
                        for b, quantity in enumerate(constant):
                            counts[arm][r][b] += quantity
                            finding.reduce("SH", arm, r, (quantity,), BASE//WIDTHS[b])
    with timer.batch():
        for arm in arms:
            ensure(seen[arm] == seeds[:2*n], "missing students")
            if not pilot:
                ensure(counts[arm] == reference[arm]["hits"], "incorrect split hits")
        if not pilot:
            ensure(not entries, "unvisited departure")
    print("timing only" if pilot else "verified", name, "prefixes", round(monotonic()-started, 3))


def summarize(finding, detail):
    totals = finding.summary
    ensure(totals["launches"] == 1278384, "population")
    ensure(sum(finding.shapes.values()) == totals["departure"], "departures")
    ensure(sum(finding.witness.values()) == totals["flips"], "flips")
    ensure(len(finding.receipts) == totals["departure"], "prefix count")
    proof = sha256(json.dumps(sorted(finding.receipts.items()), separators=(",", ":")).encode("ascii"))
    print("Prefix audit", len(finding.receipts), "departures", totals["marks"], "marks", proof.hexdigest())
    print("Counts", dict(sorted(totals.items())))
    labels = ("SH", "SC-14", "SC-15", "SC-both", "SC-firm")
    end = max(j for _, j in finding.marks)
    for label in labels:
        for a, b in (CONTRASTS if label == "SH" else (("joint", "live"),)):
            denominator = 720*5*BASE if label == "SH" else 96
            for r, (scope, priority) in enumerate(RULES):
                def score(key):
                    return finding.values[label, a, r, key] - finding.values[label, b, r, key]

                def pp(v):
                    return f"{float(Fraction(100*v, denominator)):+.9f}"

                steps = [score(j) for j in range(1, end+1)]
                ensure(score("base")+sum(steps) == score("end"), "telescoping gap")
                ensure(score("base") == finding.values[label, a, 0, "base"]
                       - finding.values[label, b, 0, "base"], "baseline consistency")
                print(label, a+"-"+b, scope, priority, "start", pp(score("base")), "by mark",
                      *(pp(x) for x in steps), "end", pp(score("end")))
    distinct = sorted({k for k, _ in finding.shapes})
    for key in distinct:
        def group(counter):
            return {str(x): c for (k, x), c in sorted(counter.items()) if k == key}

        print(*key[:2], *RULES[key[2]], "shape", group(finding.shapes),
              "marks", group(finding.marks), "shortest", group(finding.witness))
    if detail:
        for k, example in sorted(finding.examples.items(), key=lambda x: repr(x[0])):
            print("Example", k, example)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--preview", action="store_true")
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--detail", action="store_true")
    p.add_argument("--minutes", type=float, default=40)
    args = p.parse_args()
    folder = ROOT/(".work/round6/preview" if args.preview else "report")
    timer = ReplayBudget(args.minutes, start=START, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        sources = panels(timer)
        with timer.batch():
            records = replayed(timer, sources)
            ready(records)
            archives = {k: Archive(ROOT, k) for k in sources}
        entries = load_events(timer, folder)
        finding = Findings()
        for name in (("SC01", "SH01") if args.pilot else NAMES):
            with timer.batch():
                reference = records.read(name)
            check_split(timer, archives[name[:2]], name, reference, entries[name], finding, args.pilot)
        with timer.batch():
            if not args.pilot:
                summarize(finding, args.detail)
    print("elapsed", round(monotonic()-START, 3), "longest", round(timer.max_elapsed, 3),
          "peak", working_set_peak())


if __name__ == "__main__":
    main()
