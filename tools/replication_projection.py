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
    with timer.batch():
        data = unpack(reply, name, arms, seeds)
        with path.open("r", newline="", encoding="utf8") as f:
            expected = [r for r in DictReader(f) if r["split"] == name]
        check([int(r["seed"]) for r in expected] == list(seeds), "historical enrollment order")
        for r, seed in zip(expected, seeds, strict=True):
            timer.check()
            rows = [calculate(data[seed, a][0], a, Counter(), Counter()) for a in arms]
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


class Projection:
    """No reader of a released result is invoked until all splits have been checked."""

    def __init__(self, arms, prior, include_visits):
        self.arms = arms
        check(arms in (("live", "peer"), ("clock",)), "projection arm order")
        self.exposure = Exposure() if include_visits else None
        self.selections = Selections(prior) if arms[0] == "live" else None
        self.events, self.times, self.orders = Counter(), Counter(), Counter()
        self.students = {}
        self.names = []

    def accept(self, timer, name, seeds, starts, reply, footprints, tails, members):
        with timer.batch():
            check(name not in self.names and len(starts) == len(set(map(tuple, starts))) == 355,
                  "duplicated split or coordinate")
            self.names.append(name)
            stream = unpack(reply, name, self.arms, seeds)
            launches = tuple(map(tuple, starts))
        check_split(timer, name, launches, members, stream, reply)
        for i, seed in enumerate(seeds):
            with timer.batch():
                check((name, seed) not in self.students, "duplicate student")
                row = self.students[name, seed] = {}
                masks, results, misses = [], [], []
                for arm in self.arms:
                    series, missing = stream.pop((seed, arm))
                    metrics, cuts, final = calculate(series, arm, self.events, self.times)
                    for point, rates in cuts.items():
                        for lane, mass in enumerate(rates):
                            self.orders[name, arm, point, lane] += mass
                    row[arm] = metrics
                    misses.append(missing)
                    masks.append(final)
                    results.append([x == SELECT[-1] for x in final])
                if self.selections is not None:
                    self.selections.member(name, i+1, seed, launches, PLACES, results, masks, misses)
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
                    if self.selections is not None:
                        gaps = [x-y for x, y in zip(*by_arm.values(), strict=True)]
                        check(gaps == row["split"], "different order contrasts by split")
        if self.selections:
            self.selections.compare(report)
        if self.exposure:
            self.exposure.compare(report["exposure"])
        print("Projected", 720*len(self.arms), "learners, including all student statistics, orders and events.",
              "Examples checked", bool(self.selections), "Paid visits checked", bool(self.exposure))
