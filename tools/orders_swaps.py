"""Post hoc first departures on the six adjacent swaps. No training or data writes."""
import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction
from math import lcm
import os
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import hash_file, read_json
from autocurriculum.runtime import exclusive, working_set_peak
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import panels, ready, replayed
from tools.orders_reference import Archive, ensure, loss, play
from tools.orders_verify import FOCUS, NAMES, PRIORITIES, RULES, TABLES, point

CYCLE = ("012", "021", "201", "210", "120", "102")
EDGES = tuple(zip(CYCLE, CYCLE[1:] + CYCLE[:1]))
JOINT = {order: RULES.index(("both", order)) for order in CYCLE}
FOUR = {order: (0,) + tuple(RULES.index((scope, order)) for scope in ("empty", "tie", "both"))
        for order in CYCLE if order != "012"}
NAMES_SH = ("live", "peer", "clock", "prior", "joint")
CONTRASTS = (("live", "peer"), ("live", "clock"), ("live", "prior"), ("joint", "live"))
WIDTHS = (107, 89, 71, 53, 35)
BASE = lcm(*WIDTHS)
FULL = (1 << len(TABLES)) - 1
POSSIBLE = ("already-lost", "both-lost", "left-lost", "right-lost", "neither-lost")
TIED = ((6,), (5, 7), (3,), (6, 7), (5,), (3, 7))


def swap(i, mask, fuel):
    """An independently specified eligibility test, with zero distinct from seven."""
    ensure(type(i) is int and 0 <= i < 6 and type(fuel) is int and fuel >= 0, "unknown edge or fuel")
    ensure(type(mask) is int and 0 <= mask < 2 << min(fuel, 2), "illegal decision")
    if not mask:
        return (False, fuel >= 2, fuel == 1, fuel >= 2, False, fuel >= 1)[i]
    return mask in TIED[i]


def switches(bits):
    """Number of boundaries and whether the second priority can affect the result."""
    ensure(len(bits) == 6 and all(x in (0, 1) for x in bits), "six landing indicators")
    profile = dict(zip(CYCLE, bits))
    n = sum(profile[a] != profile[b] for a, b in EDGES)
    lower = any(a[0] == b[0] and profile[a] != profile[b] for a, b in EDGES)
    ensure(n in (0, 2, 4, 6) and (lower or n <= 2), "cyclic switches")
    return n, lower


def classify(bits):
    b, e, t, j = bits
    ensure(all(x in (0, 1) for x in bits), "four landing indicators")
    name = "".join(str(int(x != b)) for x in (e, t, j))
    return name, j - e - t + b


def timing(x, y, tick):
    """First state at which a landing becomes impossible. None means the flight lands."""
    left = x if x is not None else 25
    right = y if y is not None else 25
    ensure(1 <= tick <= 24 and 1 <= left <= 25 and 1 <= right <= 25, "loss bounds")
    if min(left, right) < tick:
        ensure(left == right, "loss before departure on only one branch")
        return "already-lost"
    if left == right == tick:
        return "both-lost"
    if left == tick:
        return "left-lost"
    if right == tick:
        return "right-lost"
    return "neither-lost"


def first(origin, a, b):
    """Rebuild the common state from the impulse sum, with a one-based decision tick."""
    if a[1] == b[1]:
        ensure(a == b, "identical actions")
        return None
    k = next((t for t, (x, y) in enumerate(zip(a[1], b[1])) if x != y), None)
    ensure(k is not None and a[0][:k+1] == b[0][:k+1], "prefix or decision mask")
    state = point(origin, a[1][:k])
    mask = a[0][k]
    ensure(mask in (0, 3, 5, 6, 7), "strict divergence")
    return k+1, state, mask, a[1][k], b[1][k]


def events(timer, folder):
    rows = defaultdict(dict)
    with timer.batch():
        source = folder/"orders_cases.csv"
        index = read_json(folder/"orders_index.json")
        ensure(index["study"] == "1148" and hash_file(source) == index["outputs"][source.name]["sha256"],
               "departure catalogue digest")
        with source.open(encoding="utf-8-sig", newline="") as stream:
            for n, row in enumerate(csv.DictReader(stream)):
                if n % 128 == 0:
                    timer.check()
                rule = RULES.index((row["scope"], row["order"]))
                key = row["arm"], int(row["seed"]), int(row["bucket"])-1, int(row["index0"]), rule
                target = rows[row["split"]]
                ensure(key not in target and rule > 0, "duplicate event")
                coord = tuple(int(row[z]) for z in ("h", "v", "fuel"))
                state = tuple(int(row[z]) for z in ("height_before", "velocity_before", "fuel_before"))
                why = tuple(int(row[z]) if row[z] else None for z in ("original_lost1", "changed_lost1"))
                target[key] = (coord, (int(row["tick1"]), state, int(row["mask"]),
                                      int(row["original_thrust"]), int(row["changed_thrust"])),
                               why, row["original"], row["changed"])
    return rows


class Summary:
    """All signed contributions use exact original weights. Counts are unweighted."""
    def __init__(self):
        self.n = self.flexible = self.dep = self.flips = 0
        self.edges = Counter()
        self.signatures = Counter()
        self.profiles = Counter()
        self.pattern = Counter()
        self.scores = Counter()
        self.rates = Counter()
        self.example = {}

    def add(self, address, origin, weight, paths, breaks, lost):
        self.flexible += 1
        profile = tuple(int(paths[JOINT[o]][3] == "soft") for o in CYCLE)
        n, lower = switches(profile)
        tag = "".join(map(str, profile))
        self.signatures[tag] += 1
        self.profiles[n, lower] += 1
        turn = 0
        for i, (a, b) in enumerate(EDGES):
            j, k = JOINT[a], JOINT[b]
            left, right = paths[j], paths[k]
            departure = first(origin, left, right)
            if departure is None:
                continue
            t, state, mask, x, y = departure
            pair = tuple(int(u) for u, v in zip(a, b) if u != v)
            ensure(swap(i, mask, state[2]) and (x, y) == pair, "ineligible adjacent swap")
            value = int(right[3] == "soft") - int(left[3] == "soft")
            kind = "tie" if mask else "empty"
            stage = timing(lost[j], lost[k], t)
            if value:
                ensure(stage in (("left-lost", "neither-lost") if value > 0
                                 else ("right-lost", "neither-lost")), "impossible timing")
            self.edges[i, kind, stage, value] += 1
            for category in (kind, stage, "all"):
                self.scores[i, category] += value*weight
            self.example.setdefault((i, kind, stage, value), (address, departure))
            turn += abs(value)
        ensure(n == turn, "outcome transitions not explained by swaps")
        for order, group in FOUR.items():
            original, e, t, j = group
            terms = tuple(int(paths[p][3] == "soft") for p in group)
            code, coeff = classify(terms)
            signature = "".join(map(str, terms))
            self.pattern[order, signature] += 1
            self.scores[order, code, "change"] += (terms[3]-terms[0])*weight
            self.scores[order, code, "interaction"] += coeff*weight
            self.scores[order, "interaction"] += coeff*weight
            self.example.setdefault((order, signature), address)
            before = [p for p in (breaks[e], breaks[t]) if p]
            joint = min(before) if before else None
            ensure(breaks[j] == joint and (len(before) < 2 or before[0][0] != before[1][0]),
                   "first joint choice")
            if joint is not None:
                anchor = t if joint[2] else e
                other = e if joint[2] else t
                later = first(origin, paths[anchor], paths[j])
                if later is not None:
                    ensure(later[0] > joint[0] and bool(later[2]) != bool(joint[2]),
                           "second type did not act after first trigger")
                after = terms[3] - int(paths[anchor][3] == "soft")
                alone = int(paths[other][3] == "soft") - terms[0]
                ensure(after - alone == coeff, "interaction decomposition")
                first_type = "tie" if joint[2] else "empty"
                self.scores[order, first_type, "after"] += after*weight
                self.scores[order, first_type, "alone"] += alone*weight
            else:
                ensure(not coeff and code == "000", "result changed without a new action")

    def verify(self):
        ensure(sum(self.signatures.values()) == sum(self.profiles.values()) == self.flexible,
               "signature coverage")
        ensure(sum(self.pattern.values()) == 5*self.flexible, "factorial coverage")
        ensure(sum(self.scores[i, "all"] for i in range(6)) == 0, "cycle integral")
        for i, (a, b) in enumerate(EDGES):
            total = self.rates[JOINT[b]] - self.rates[JOINT[a]]
            ensure(total == self.scores[i, "all"] ==
                   sum(self.scores[i, cat] for cat in ("empty", "tie")) ==
                   sum(self.scores[i, cat] for cat in POSSIBLE), "edge sums disagree")
        for order, (b, e, t, j) in FOUR.items():
            interaction = self.rates[j] - self.rates[e] - self.rates[t] + self.rates[b]
            ensure(self.scores[order, "interaction"] == interaction ==
                   sum(self.scores[order, cat, "after"] - self.scores[order, cat, "alone"]
                       for cat in ("empty", "tie")), "interaction sums disagree")
            for metric, value in (("interaction", interaction), ("change", self.rates[j]-self.rates[b])):
                ensure(sum(self.scores[order, f"{k:03b}", metric] for k in range(8)) == value,
                       "pattern contributions")


def verify_launch(arm, seed, b, pos, origin, rows, key, flag, witness, expected, summary, weight, address):
    base = play(origin, rows, key, 20, TABLES[0])
    ensure(flag == str(int(base[3] == "soft")), "012 flag")
    masks, moves = base[:2]
    fuel = origin[2]
    flexible = False
    for mask, move in zip(masks, moves):
        if mask in (3, 5, 6, 7) or (mask == 0 and fuel > 0):
            flexible = True
            break
        fuel -= move
    summary.n += 1
    if not flexible:
        ensure(expected == (0 if flag == "1" else FULL), "fixed policy flight")
        return expected
    paths = [base] + [play(origin, rows, key, 20, order) for order in TABLES[1:]]
    lost = [loss(origin, flight[1], flight[3]) for flight in paths]
    departures = [first(origin, base, p) for p in paths]
    ensure(any(departures), "eligible alternative never chosen")
    missed = 0
    for j, (flight, event) in enumerate(zip(paths, departures)):
        missed |= int(flight[3] != "soft") << j
        if not event:
            continue
        row = witness.pop((arm, seed, b, pos, j), None)
        expected_event = (origin, event, (lost[0], lost[j]), base[3], flight[3])
        ensure(row == expected_event, f"wrong exported event {address} order {j}")
        summary.dep += 1
        summary.flips += (base[3] == "soft") != (flight[3] == "soft")
    ensure(missed == expected, "replay evidence differs")
    summary.add(address, origin, weight, paths, departures, lost)
    return missed


def check(timer, archive, name, record, witnesses, totals, pilot):
    start = monotonic()
    stress = name.startswith("SC")
    with timer.batch():
        seeds = archive.cfg["splits"][name]
        original = [tuple(tuple(p) for p in bucket) for bucket in archive.starts(name)]
        ensure(tuple(map(len, original)) == WIDTHS, "original enrollment")
        launches = [(b, i, s) for b, pool in enumerate(original) for i, s in enumerate(pool)]
        if stress:
            launches = [(4, original[4].index(s), s) for s in FOCUS]
        arms = ("live", "joint") if stress else NAMES_SH
        ensure(set(record) == set(arms), "registered arms")
        misses = {a: dict(record[a]["misses"]) for a in arms}
        observed = {a: [[0]*(4 if stress else 5) for _ in TABLES] for a in arms}
        seen = {a: [] for a in arms}
        sizes = [sum(WIDTHS[:b]) for b in range(5)]
        partners = 1 if pilot else len(seeds)//2
    for pair in range(partners):
        with timer.batch():
            for arm, seed, rows, flags in archive.pair(name, pair):
                timer.check()
                if arm not in arms:
                    continue
                who = len(seen[arm])
                ensure(seeds[who] == seed, "student order")
                seen[arm].append(seed)
                flagset = flags[0]
                ensure(len(flagset) == 7455 and set(flagset) <= set("01"), "incomplete flags")
                endings = []
                firm = True
                student_hits = [Counter() for _ in range(2 if stress else 5)]
                for j, (b, pos, origin) in enumerate(launches):
                    if j % 64 == 0:
                        timer.check()
                    idx = len(launches)*who+j
                    ref = (arm, j if stress else -1)
                    weight = 1 if stress else BASE//WIDTHS[b]
                    missed = verify_launch(arm, seed, b, pos, origin, rows, archive.keys[arm],
                                           flagset[7100+sizes[b]+pos], witnesses, misses[arm].get(idx, 0),
                                           totals[ref], weight, (name, arm, seed, b+1, pos, origin))
                    student_hits[j if stress else b][missed] += 1
                    if stress:
                        endings.append(missed)
                        row = rows.get(archive.keys[arm](*origin))
                        firm = firm and row is not None and row[20] in (1, 2, 4)
                for k, counts in enumerate(student_hits):
                    item = totals[arm, k if stress else -1]
                    weight = 1 if stress else BASE//WIDTHS[k]
                    for bits, count in counts.items():
                        for r in range(len(TABLES)):
                            landed = count if not (bits >> r & 1) else 0
                            observed[arm][r][k] += landed
                            item.rates[r] += landed * weight
                if stress:
                    ensure(int(firm) == record[arm]["firm"][who], "SC first actions")
                    for r, scores in enumerate(observed[arm]):
                        both = int(not ((endings[0] | endings[1]) >> r & 1))
                        scores[2] += both
                        scores[3] += both * int(firm)
    with timer.batch():
        for a in arms:
            ensure(seen[a] == seeds[:2*partners], "pair coverage")
            if not pilot:
                ensure(observed[a] == record[a]["hits"], "all sealed scope counts")
        if not pilot:
            ensure(not witnesses, "unmatched CSV events")
            for total in totals.values():
                total.verify()
    print("pilot" if pilot else "checked", name, "dyads", partners,
          "seconds", round(monotonic()-start, 3), flush=True)


def pp(units, denominator):
    return f"{float(Fraction(100*units, denominator)):+.8f}"


def show_single(label, summary, detail):
    fixed = summary.n - summary.flexible
    counts = dict(sorted(summary.profiles.items()))
    counts[(0, False)] = counts.get((0, False), 0) + fixed
    ensure(sum(counts.values()) == summary.n, "constant coverage")
    print(label, "student-starts", summary.n, "with options", summary.flexible,
          "changed paths", summary.dep, "flips", summary.flips, "(edges, lower)", counts)
    if detail:
        print(label, "flexible by outcome pattern in cycle order", dict(sorted(summary.signatures.items())))
    for i, (a, b) in enumerate(EDGES):
        changes = Counter()
        for (edge, kind, stage, value), n in summary.edges.items():
            if edge == i:
                changes[kind, value] += n
        print(label, a+"->"+b, "paths -1/0/+1",
              *(str([changes[k, bit] for bit in (-1, 0, 1)]) for k in ("empty", "tie")))
        if detail:
            for (edge, kind, stage, value), n in sorted(summary.edges.items()):
                if edge == i:
                    print(kind, stage, value, n, "example", summary.example[edge, kind, stage, value])
    if detail:
        for (order, code), n in sorted(summary.pattern.items()):
            print(label, order, code, n, "example", summary.example[order, code])


def show_pair(label, a, b, denominator):
    def diff(*cell):
        return a.scores[cell]-b.scores[cell]

    def display(*cell):
        return pp(diff(*cell), denominator)

    print(label, "paired changes in pp: total, empty, tie, divergence costs left, right, neither")
    for i, (src, dst) in enumerate(EDGES):
        print(label, src+"->"+dst,
              *(display(i, k) for k in ("all", "empty", "tie", "left-lost", "right-lost", "neither-lost")))
    for o in FOUR:
        print(label, o, "interaction", display(o, "interaction"),
              "after empty vs same choice alone", display(o, "empty", "after"), display(o, "empty", "alone"),
              "after tie vs same choice alone", display(o, "tie", "after"), display(o, "tie", "alone"))
        for metric in ("change", "interaction"):
            print(label, o, metric, "by ETJ changes 000..111",
                  *(display(o, f"{k:03b}", metric) for k in range(8)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=40)
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--detail", action="store_true", help="counts by signature and first example addresses")
    args = parser.parse_args()
    timer = ReplayBudget(args.minutes, start=START, allow_acceptance=True)
    totals = defaultdict(Summary)
    with exclusive(ROOT):
        timer.begin()
        folder = ROOT / (".work/round6/preview" if args.preview else "report")
        sources = panels(timer)
        with timer.batch():
            series = replayed(timer, sources)
            ready(series)
            archives = {panel: Archive(ROOT, panel) for panel in sources}
        catalogue = events(timer, folder)
        with timer.batch():
            ensure(set(catalogue) <= set(NAMES), "unknown split")
        for name in (("SC01", "SH01") if args.pilot else NAMES):
            with timer.batch():
                values = series.read(name)
            check(timer, archives[name[:2]], name, values, catalogue[name], totals, args.pilot)
        with timer.batch():
            if not args.pilot:
                ensure(sum(t.n for t in totals.values()) == 1278384, "coverage")
                for (arm, launch), item in sorted(totals.items()):
                    item.verify()
                    panel = "SH" if launch == -1 else "SC"+str(14+launch)
                    ensure(item.n == (255600 if launch == -1 else 96), "arm enrollment")
                    show_single(panel+"-"+arm, item, args.detail)
                for a, b in CONTRASTS:
                    show_pair(a+"-"+b, totals[a, -1], totals[b, -1], 720*5*BASE)
                for launch in range(2):
                    show_pair(f"SC{14+launch}-joint-live", totals["joint", launch], totals["live", launch], 96)
    print("pilot" if args.pilot else "all", sum(t.n for t in totals.values()), "launches",
          sum(t.dep for t in totals.values()), "departures", sum(t.flips for t in totals.values()), "flips",
          "elapsed", round(monotonic()-START, 3), "longest", round(timer.max_elapsed, 3),
          "peak", working_set_peak())


if __name__ == "__main__":
    main()
