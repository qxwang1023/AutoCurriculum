"""Project independently simulated flights to student rows, events and order contrasts.

This reader does not import the 1150 reductions. It consumes one in-memory
packet per split. No policy, word stream or per-launch trajectory is written.
"""
from base64 import b64decode
from collections import Counter
from csv import DictReader
from hashlib import sha256
import json
from math import lcm
from struct import Struct

from tools import replication_casecheck
from tools.replication_decisions import check_split
from tools.replication_observer import Exposure, Selections, check


SIZES = (107, 89, 71, 53, 35)
LCM = lcm(*SIZES)
PERSON = 5*LCM
PLACES = tuple((b, i) for b, n in enumerate(SIZES) for i in range(n))
MASS = tuple(LCM//SIZES[b] for b, _ in PLACES)
ROW = Struct(">355H")
ORDERS = ("012", "021", "102", "120", "201", "210")
RULES = {"empty": (0, 1, 2, 3, 4, 5), "tie": (0, 6, 7, 8, 9, 10), "both": (0, 11, 12, 13, 14, 15)}
SELECT = [1 << i for i in range(16)] + [sum(1 << i for i in row) for row in RULES.values()]
EVENTS = ("ever", "lost", "recovered", "lost_again", "never", "unattained",
          "lost_no_recovery", "recovered_then_failed")


def unpack(packet, name, arms, seeds):
    """Recompute the ordered commitment before accepting even a single projected value."""
    actual = sha256()
    decoded = {}
    jobs = [(seed, arm) for seed in seeds for arm in arms]
    check(packet["name"] == name and len(seeds) == len(set(seeds)) == 20, "split identity")
    for (seed, arm), item in zip(jobs, packet.pop("observations"), strict=True):
        a, b, text, first = item
        stream = b64decode(text, validate=True)
        check(seed == a and arm == b and len(stream) == 21*ROW.size
              and (first is None or type(first) is int and 0 <= first < 355), "wrong split projection")
        actual.update(json.dumps([name, a, b], separators=(",", ":")).encode("ascii"))
        actual.update(stream)
        decoded[seed, arm] = stream, first
    check(actual.hexdigest() == packet["digest"], "different observations on the pipe")
    return decoded


def integrate(counts):
    return sum(x+y for x, y in zip(counts, counts[1:]))


CELLS = ("neither", "a_only", "b_only", "both")


def paired_cells(live, peer):
    """Cross the arms before pooling. Equal marginal rates alone do not identify these cells."""
    check(len(live) == len(peer) == 21*ROW.size, "missing paired checkpoint")
    prior = bytearray([3])*355
    result = Counter()
    for t in range(20, -1, -1):
        present, retained, raw = [0]*4, [0]*4, [0]*4
        a, b = (ROW.unpack_from(stream, t*ROW.size) for stream in (live, peer))
        for p, (x, y, weight) in enumerate(zip(a, b, MASS, strict=True)):
            status = int(x & 0xf801 == 0xf801) + 2*int(y & 0xf801 == 0xf801)
            prior[p] &= status
            present[status] += weight
            retained[prior[p]] += weight
            raw[status] += 1
        for j, key in enumerate(CELLS):
            result["J", t, key] = present[j]
            result["S", t, key] = retained[j]
            if t == 20:
                result["raw", key] = raw[j]
    return result


def compare_cells(values, study):
    check(len(study["curves"]) == 21, "incomplete panel curves")
    for key in CELLS:
        check(study["unweighted_counts"][key] == values["raw", key], "different raw joint count")
        for metric in ("J", "S"):
            observed = [values[metric, t, key] for t in range(21)]
            check(observed == [row[metric][key] for row in study["curves"]]
                  and integrate(observed) == study["areas"][metric][key], "different paired history")


def implied_live(row, control, direct=None):
    """Add each recorded contrast to the independently replayed control."""
    check(len(control) == len(row["split"]) == 36 and row["denominator"] % 36 == 0,
          "incomplete comparator")
    counts = [x+d for x, d in zip(control, row["split"], strict=True)]
    limit = row["denominator"]//36
    check(all(type(x) is int and 0 <= x <= limit for x in control+counts)
          and sum(control) == row["b"] and sum(counts) == row["a"]
          and row["delta"] == sum(counts)-sum(control), "invalid implied live counts")
    check(direct is None or counts == direct, "different live split counts")
    return counts


def implied_curves(study, parts, arms):
    """Reconstruct the same live numerators separately from peer and fixed-course results."""
    controls = [row[arms[-1]] for row in parts]
    def add(row, quantity):
        actual = [quantity(part["live"]) for part in parts] if "live" in arms else None
        return implied_live(row, list(map(quantity, controls)), actual)
    values = []
    for j, frame in enumerate(study["curves"]):
        for metric in ("J", "S"):
            values.extend(add(frame[metric], lambda row: row[metric][j]))
    for metric in ("J", "S"):
        values.extend(add(study["areas"][metric], lambda row: integrate(row[metric])))
    for b, bucket in enumerate(study["buckets"]):
        for metric in ("early", "final", "area_J", "area_S"):
            def read(part):
                key = "S" if metric == "area_S" else "J"
                array = [frame[b] for frame in part["buckets"][key]]
                return (integrate(array) if metric.startswith("area_")
                        else array[3 if metric == "early" else 20])
            values.extend(add(bucket[metric], read))
    check(len(values) == 36*64, "missing live time or bucket values")
    return values


def transitions(series):
    """Group adjacent transitions directly in a 21-byte binary word."""
    check(len(series) == 21 and max(series) <= 1, "invalid checkpoint flags")
    first = series.find(b"\1")
    ever = first != -1
    start = series.rfind(b"\0")+1
    losses = series.count(b"\1\0")
    recovered = ever and b"\0\1" in series[first:]
    flags = (ever, losses > 0, recovered, losses > 1, not ever, not series[-1],
             losses > 0 and not recovered, recovered and not series[-1])
    return first if ever else 21, start, flags


def calculate(stream, arm, events, times):
    """Rebuild one learner's statistics without memoization or a history bitmask."""
    frames = tuple(ROW.iter_unpack(stream))
    check(len(frames) == 21, "checkpoint count")
    counts = [[0]*5 for _ in range(21)]
    suffix_area = 0
    for (b, _), w, words in zip(PLACES, MASS, zip(*frames, strict=True), strict=True):
        flags = bytes((v & 1) if (v >> 11) == 31 else 0 for v in words)
        onset, start, events_here = transitions(flags)
        times[arm, "first", onset] += w
        times[arm, "durable", start] += w
        for index, has in enumerate(events_here):
            if has:
                events[arm, EVENTS[index], b] += 1
        suffix_area += w*(max(0, 2*(21-start)-1)-int(start == 0))
        for tick, passed in enumerate(flags):
            counts[tick][b] += passed
            if tick and passed != flags[tick-1] and tick != onset:
                times[arm, "recoveries" if passed else "losses", tick] += w
    weights = [LCM//n for n in SIZES]
    timeline = [sum(x*w for x, w in zip(values, weights, strict=True)) for values in counts]
    maximum = list(map(max, zip(*counts, strict=True)))
    drop = sum(m*w for m, w in zip(maximum, weights, strict=True))-timeline[-1]
    final = [5*x*w for w, x in zip(weights, counts[-1], strict=True)]
    runs = "".join("Y" if v >= 4*LCM else "." for v in timeline)
    first = runs.find("YYY")
    measures = dict(early=timeline[3], final=timeline[20], area_J=integrate(timeline), area_S=suffix_area,
                    B5=final[-1], worst=min(final), decline=drop,
                    first_three_steps="unattained" if first < 0 else str(2000*first))
    cuts = {}
    for t in (3, 20):
        values = [sum(w for x, w in zip(frames[t], MASS, strict=True) if x & mask == mask)
                  for mask in SELECT]
        check(values[-1] == timeline[t], "different all-six count")
        cuts[t*2000] = values
    return measures, cuts, [x & SELECT[-1] for x in frames[-1]]


def legacy(timer, reply, seeds, path, starts, members):
    """Reconcile the student margins against the independently frozen 032 CSV."""
    name = reply["name"]
    arms = ("live", "peer", "clock")
    cells = Counter()
    with timer.batch():
        data = unpack(reply, name, arms, seeds)
        with path.open("r", newline="", encoding="utf8") as f:
            expected = [r for r in DictReader(f) if r["split"] == name]
        check([int(r["seed"]) for r in expected] == list(seeds), "historical enrollment order")
        for r, seed in zip(expected, seeds, strict=True):
            timer.check()
            rows = [calculate(data[seed, a][0], a, Counter(), Counter()) for a in arms]
            cells.update(paired_cells(data[seed, "live"][0], data[seed, "peer"][0]))
            check([m["final"] for m, _, _ in rows] == [int(r[a]) for a in arms], "old student endpoint")
            (left, early_a, mask_a), (right, early_b, mask_b) = rows[:2]
            check(left["area_S"]-right["area_S"] == int(r["S_area_delta"]), "old student S area")
            for order, lane in zip(ORDERS, RULES["both"], strict=True):
                check(early_a[40000][lane]-early_b[40000][lane] == int(r["delta_"+order]),
                      "old individual order "+order)
            both = SELECT[-1]
            hits = [(a == both, b == both) for a, b in zip(mask_a, mask_b, strict=True)]
            check(hits.count((True, False)) == int(r["live_only_n"])
                  and hits.count((False, True)) == int(r["peer_only_n"]), "old discordant slots")
    check_split(timer, name, starts, members, data, reply)
    return cells


class Projection:
    """No reader of a released result is invoked until all splits have been checked."""

    def __init__(self, arms, prior, include_visits):
        self.arms = arms
        check(arms in (("live", "peer"), ("clock",)), "projection arm order")
        self.exposure = Exposure() if include_visits else None
        self.selections = Selections(prior) if arms[0] == "live" else None
        self.examples = {}
        self.cells = Counter()
        self.events, self.times, self.orders = Counter(), Counter(), Counter()
        self.students = {}
        self.names = []
        self.parts = []

    def accept(self, timer, name, seeds, starts, reply, footprints, tails, members):
        with timer.batch():
            check(name not in self.names and len(starts) == len(set(map(tuple, starts))) == 355,
                  "duplicated split or coordinate")
            self.names.append(name)
            self.parts.append(reply["stats"])
            stream = unpack(reply, name, self.arms, seeds)
            launches = tuple(map(tuple, starts))
        check_split(timer, name, launches, members, stream, reply)
        for i, seed in enumerate(seeds):
            with timer.batch():
                check((name, seed) not in self.students, "duplicate student")
                row = self.students[name, seed] = {}
                masks, results, misses, histories = [], [], [], []
                for arm in self.arms:
                    series, missing = stream.pop((seed, arm))
                    histories.append(series)
                    metrics, cuts, final = calculate(series, arm, self.events, self.times)
                    for point, rates in cuts.items():
                        for lane, mass in enumerate(rates):
                            self.orders[name, arm, point, lane] += mass
                    row[arm] = metrics
                    misses.append(missing)
                    masks.append(final)
                    results.append([x == SELECT[-1] for x in final])
                if self.selections is not None:
                    self.cells.update(paired_cells(*histories))
                    self.selections.member(name, i+1, seed, launches, PLACES, results, masks, misses)
                    for key, (_, address) in self.selections.best.items():
                        if address["split"] == name and address["seed"] == seed:
                            check(seed == members[i][0], "different case policy owner")
                            strict = self.selections.unique_arm if key == "unique_failure" else None
                            self.examples[key] = replication_casecheck.detail(
                                address, seeds[i ^ 1], launches, members[i][1], histories, reply["digest"], strict)
                if self.exposure is not None:
                    self.exposure.add(i, seed, tails, footprints, launches, results, MASS)
        check(not stream and (footprints is None or not footprints.entries), "unaccounted student")

    def compare(self, timer, report, path):
        check(self.names == [f"NH{j:02d}" for j in range(1, 37)], "not a full panel")
        with path.open("r", encoding="utf8", newline="") as source:
            rows = list(DictReader(source))
        check(len(rows) == len(self.students) == 720, "student summary coverage")
        for (key, student), row in zip(self.students.items(), rows, strict=True):
            check(key == (row["split"], int(row["seed"])) and int(row["denominator"]) == PERSON
                  and int(row["area_denominator"]) == PERSON*40, "misplaced learner")
            for arm, values in student.items():
                for k, value in values.items():
                    check(row[arm+"_"+k] == str(value), "different learner statistic "+arm+" "+k)
        timer.check()
        study = report["analysis"] if self.selections else report["clock"]["analysis"]
        live = implied_curves(study, self.parts, self.arms)
        for arm in self.arms:
            for event in EVENTS:
                record = study["events"][arm][event]
                by_bucket = [self.events[arm, event, j] for j in range(5)]
                check(by_bucket == record["by_bucket"] and sum(by_bucket) == record["total"],
                      "different event count "+event)
            for kind in ("first", "durable", "losses", "recoveries"):
                hits = [self.times[arm, kind, j] for j in range(22 if kind in ("first", "durable") else 21)]
                check(study["timings"][arm][kind] == hits, "different transition count "+kind)
        check([entry["steps"] for entry in study["margins"]] == [6000, 40000], "cutoff times")
        for entry in study["margins"]:
            for j, (scope, lanes) in enumerate(RULES.items()):
                group = entry["scopes"][scope]
                check([o["order"] for o in group["orders"]] == list(ORDERS), "order permutation")
                for row, lane in zip([*group["orders"], group["joint"]], (*lanes, j+16), strict=True):
                    by_arm = {}
                    for arm in self.arms:
                        values = [self.orders[name, arm, entry["steps"], lane] for name in self.names]
                        check(sum(values) == row["a" if arm == "live" else "b"], "different order rate")
                        by_arm[arm] = values
                    live.extend(implied_live(row, by_arm[self.arms[-1]], by_arm.get("live")))
        check(len(live) == 36*106, "incomplete shared live arm")
        print("Shared live numerators", len(live), sha256(Struct(">3816Q").pack(*live)).hexdigest())
        if self.selections:
            compare_cells(self.cells, study)
            self.selections.compare(report)
            replication_casecheck.compare(self.examples, report["examples"])
            print("Independent case payloads", len(self.examples), "all 21 checkpoints and terminal flights")
            print("Verified both, live alone, peer alone and neither on each J/S frame and both areas.")
        if self.exposure:
            self.exposure.compare(report["exposure"])
        print("Projected", 720*len(self.arms), "learners, including all student statistics, orders and events.",
              "Examples checked", bool(self.selections), "Paid visits checked", bool(self.exposure))
