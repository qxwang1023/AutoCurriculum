"""Independently decode every archived LH action set on the observed B5 trajectories."""
import os
from time import monotonic

started = monotonic()
for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
from base64 import b64decode
from collections import Counter, defaultdict
import csv
from fractions import Fraction
import json
from pathlib import Path
import sys
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from autocurriculum.adapt.confirmation import open_trial
from autocurriculum.adapt.registration import load_pool
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.adapt.summaries import observations
from autocurriculum.codec import hash_bytes, hash_file, read_json
from autocurriculum.runtime import exclusive, working_set_peak

TICKS = 21
EMPTY = bytes(TICKS)
KIND = ("unvisited", "strict", "strict", "tie", "strict", "tie", "tie", "tie")


def unpack_independently(text):
    """Decode each row to a 21-byte strip. The training implementation uses frame dictionaries."""
    data = zlib.decompress(b64decode(text, validate=True))
    key = 0
    strips = {}
    i = 0
    while i < len(data):
        distance = 0
        while i < len(data):
            byte = data[i]
            i += 1
            distance += byte
            if byte != 255:
                break
        key += distance
        if distance <= 0 or key in strips:
            raise ValueError("repeated compact policy row")
        fuel, velocity = key % 8, (key//8) % 64-32
        if fuel > 5 or not 1 <= key//512 <= 40 or not -32 <= velocity <= 31:
            raise ValueError("impossible encoded state")
        stop = data.index(0, i)
        line = bytearray()
        last = 0
        for item in data[i:stop]:
            gap, mask = item//8, item % 8
            if not 0 < mask < 2**min(fuel+1, 3) or gap < 1 or mask == last:
                raise ValueError("malformed mask")
            line.extend([last]*gap)
            last = mask
        if not last or len(line) >= TICKS:
            raise ValueError("malformed checkpoint strip")
        line.extend([last]*(TICKS-len(line)))
        strips[key] = bytes(line)
        i = stop+1
    return strips


def lookup(strips, cuts):
    def get(h, v, f, k):
        if f < 4:
            group = f
        elif (h, v) in cuts:
            group = 4+int(f >= cuts[h, v])
        else:
            group = 4+int((f+2)**2 >= 4*h+2*v*v+1)
        return strips.get(512*h+8*(v+32)+group, EMPTY)[k]
    return get


def check_trace(lookup_mask, start, k, token, flag, actions):
    body, sep, ext = token.partition("/")
    if body[1:] != flag+actions or (sep and len(ext) != len(actions)-1):
        raise ValueError("missing or altered recorded path")
    h, v, f = start
    unique = True
    for j, ch in enumerate(actions):
        a = ord(ch)-48
        stored = lookup_mask(h, v, f, k)
        observed = int(body[0]) if not j else int(ext[j-1]) if sep else 1 << a
        if (observed != stored or not 0 <= a <= min(2, f)
                or a != (0 if stored in (0, 1, 3, 5, 7) else 2 if stored == 4 else 1)):
            raise ValueError("path and registered action set disagree")
        unique &= KIND[stored] == "strict"
        f -= a
        v += a-1
        h += v
        if (h < 1 or h > 40 or j == 23) != (j == len(actions)-1):
            raise ValueError("wrong number of moves")
    if (h <= 0 and v >= -1) != (flag == "1"):
        raise ValueError("different outcome")
    return unique


def coverage(get, pool, result):
    counts = Counter()
    rate = Fraction()
    for starts, bits in zip(pool, result["curve"][-1]["bits"], strict=True):
        hits = 0
        for start, flag in zip(starts, bits, strict=True):
            kind = KIND[get(*start, 20)]
            counts[kind] += 1
            if flag == "1":
                counts[kind+"_success"] += 1
                hits += kind == "strict"
        rate += Fraction(hits, 5*len(starts))
    for event in result["errors"]:
        if get(*event["state"], 20) != event["mask"]:
            raise ValueError("error classification differs from stored policy")
    return counts, rate


def check_packet(block, roster, pool):
    raw = zlib.decompress(b64decode(block["data"], validate=True))
    if (block["seeds"] != roster or block["tasks"] != pool[4] or len(raw) != block["bytes"]
            or hash_bytes(raw) != block["sha"]):
        raise ValueError("wrong flight inventory")
    packets = json.loads(raw)
    if len(packets) != 32 or any(len(students) != 7 for students in packets):
        raise ValueError("incomplete flight packet")
    return packets


def verify_difference(start, x, y, get_x, get_y, event, key):
    """Compare raw trajectory prefixes with the first differing move displayed to readers."""
    winner, loser = (x, y) if event["won"] else (y, x)
    if winner["curve"][-1]["bits"][4][key] != "1" or loser["curve"][-1]["bits"][4][key] != "0":
        raise ValueError("reversed illustrative comparison")
    a = x["b5"][-1][key]
    b = y["b5"][-1][key]
    j = len(os.path.commonprefix([a, b]))
    if j == min(len(a), len(b)) or j+1 != event["first"]:
        raise ValueError("wrong first action difference")
    h, v, f = start
    for digit in a[:j]:
        f -= int(digit)
        v += int(digit)-1
        h += v
    error, = [r for r in loser["errors"] if r["b"] == 4 and r["i"] == key]
    if (event["state"] != [h, v, f] or event["error"] != error["first"] or error["first"] < j+1
            or event["left"] != [int(a[j]), get_x(h, v, f, 20)]
            or event["right"] != [int(b[j]), get_y(h, v, f, 20)]):
        raise ValueError("comparison has the wrong state, support or time of error")


def verify_comparisons(events, group, cfg, pool, roster):
    for seed in group[1:]:
        split = group[0]
        pos = cfg["splits"][split].index(seed)
        for pair, matches in events.items():
            a, b = pair.split("-")
            x, get_x = roster[a, seed]
            y, get_y = roster[b, seed]
            flags = zip(x["curve"][-1]["bits"][4], y["curve"][-1]["bits"][4], strict=True)
            for i, (left, right) in enumerate(flags):
                if left != right:
                    event = matches.pop((split, pos, i))
                    verify_difference(pool[4][i], x, y, get_x, get_y, event, i)


def check_launches(view, classes, groups):
    """Compare all event counts from original policies against JSON and CSV."""
    methods = view["config"]["order"]
    path = ROOT/"report/adapt_launches.csv"
    if view["exports"][path.name] != hash_file(path):
        raise ValueError("wrong launch export digest")
    states = [tuple(row["state"]) for row in view["launches"]]
    if states != sorted(groups):
        raise ValueError("missing or repeated launch")
    fields = {"attempts", "landings", "strict", "tie", "unvisited", "strict_success",
              "tie_success", "unvisited_success", "unique_path_success", "coast", "one", "two"}
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for item in view["launches"]:
            xyz = tuple(item["state"])
            if sorted(groups[xyz]) != item["splits"] or set(item["arms"]) != set(methods):
                raise ValueError("wrong launch enrollment")
            for name in methods:
                actual = item["arms"][name]
                source = classes.pop((xyz, name))
                if set(actual) != fields or Counter(actual) != source:
                    raise ValueError("launch support differs from saved policies")
                raw = next(reader)
                h, v, f = xyz
                expected = dict(height=h, speed=v, fuel=f, method=name, partitions=len(item["splits"]), **actual)
                if raw != {k: str(v) for k, v in expected.items()}:
                    raise ValueError("inconsistent launch CSV")
        if next(reader, None) is not None or classes:
            raise ValueError("incomplete launch support verification")
    print("Verified launch and path support at", len(states), "distinct B5 starts", flush=True)


def audit(timer):
    ctx = open_trial(timer, "1042")
    folder, cfg, data = ctx[:3]
    view = read_json(ROOT/"report/adapt.json")
    path = ROOT/"report/adapt_flights.json"
    if hash_file(path) != view["exports"][path.name]:
        raise ValueError("incorrect flight download digest")
    packets = read_json(path)
    if (packets["source"] != hash_file(folder/"scores.json") or packets["order"] != cfg["order"]
            or list(packets["streams"]) != list(cfg["splits"])):
        raise ValueError("wrong source inventory")
    counts, rates = defaultdict(Counter), Counter()
    classes, groups = defaultdict(Counter), defaultdict(set)
    events = {}
    for pair, series in view["flights"]["differences"].items():
        matches = {(row["split"], row["slot"], row["task"]): row for row in series}
        if len(matches) != len(series):
            raise ValueError("duplicate endpoint comparison")
        events[pair] = matches
    if set(events) != {"cut-clock", "live-clock", "live-bridge", "live-peer", "joint-cut", "joint-shadow"}:
        raise ValueError("incomplete comparison roster")
    differences = sum(map(len, events.values()))
    roster = {}
    previous, flights, steps = None, 0, 0
    for group, student, _, result in observations(timer, ctx):
        split = group[0]
        if previous != split:
            timer.between()
            pool = load_pool(ROOT, data, split, "sealed")
            block = check_packet(packets["streams"][split], cfg["splits"][split], pool)
            for state in pool[4]:
                groups[tuple(state)].add(split)
            previous = split
            if int(split[2:]) % 6 == 0:
                print("Checking packets through", split, flush=True)
        name = student["method"]
        changes = {(h, v): q for h, v, q in cfg["arms"][name]["fuel"].get("cuts", ())}
        get = lookup(unpack_independently(student["policy"]), changes)
        roster[name, student["seed"]] = result, get
        if len(roster) == 14:
            verify_comparisons(events, group, cfg, pool, roster)
            roster.clear()
        tally, macro = coverage(get, pool, result)
        counts[name].update(tally)
        rates[name] += macro
        series = block[cfg["splits"][split].index(student["seed"])][cfg["order"].index(name)]
        for k, (line, commands, point) in enumerate(zip(series, result["b5"], result["curve"], strict=True)):
            for start, token, path_, flag in zip(pool[4], line.split(), commands, point["bits"][4], strict=True):
                unique = check_trace(get, start, k, token, flag, path_)
                flights += 1
                steps += len(path_)
                if k == 20:
                    counts[name]["b5"] += 1
                    counts[name]["b5_success"] += flag == "1"
                    counts[name]["b5_unique"] += unique
                    counts[name]["b5_unique_success"] += unique and flag == "1"
                    kind = KIND[get(*start, 20)]
                    row = classes[tuple(start), name]
                    row["attempts"] += 1
                    row[("coast", "one", "two")[int(path_[0])]] += 1
                    row[kind] += 1
                    if flag == "1":
                        row["landings"] += 1
                        row[kind+"_success"] += 1
                        row["unique_path_success"] += unique
        timer.check()
    if any(events.values()) or roster:
        raise ValueError("unexplained discordant flights")
    print("Confirmed first differing move and action masks for", differences, "discordant B5 pairs", flush=True)
    if flights != 5927040 or flights != view["flights"]["count"]:
        raise ValueError("wrong flight count")
    for m in cfg["order"]:
        if (counts[m] != Counter(view["flights"]["first"][m])
                or float(rates[m]/1152) != view["flights"]["unique"][m]):
            raise ValueError("wrong count of unambiguous actions and successful flights")
    timer.between()
    check_launches(view, classes, groups)
    print("Independently checked", flights, "recorded flights and", steps, "commands, plus all endpoint",
          "launch masks and irreversible decisions. Peak", working_set_peak(),
          "seconds", round(monotonic()-started, 2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=20)
    args = parser.parse_args()
    timer = SeriesBudget(args.minutes, ROOT, start=started, allow_acceptance=True)
    with exclusive(ROOT):
        timer.between()
        audit(timer)


if __name__ == "__main__":
    main()
