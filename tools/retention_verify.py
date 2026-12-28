"""Independent full-flight verification of 1149 from the 030 policy bytes.

Use the separate reference decoder, restart all 16 assignments at each launch
and construct retention by locating the last miss. This program does not import
the study's policy, trajectory, aggregation, encoding or inference modules.
"""
import argparse
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import checkpoint, exclusive, working_set_peak
from tools.orders_reference import Archive, actions, ensure, play
from tools.retention_endpoint import Ledger, SH, SC, WIDTHS, cells

ALL = SH + SC
CODES = [actions("both", "012")] + [actions(scope, priority)
        for scope in ("empty", "tie", "both") for priority in ("021", "102", "120", "201", "210")]
PAIRS = {"SH": ("live", "peer", "clock"), "SC": ("live", "joint")}


def launches(pool, pressure):
    ensure(tuple(map(len, pool)) == WIDTHS, "sealed bucket sizes")
    items = [(b, i, x) for b, chunk in enumerate(pool) for i, x in enumerate(chunk)]
    ensure(len(set(tuple(x) for _, _, x in items)) == 355, "sealed start list")
    if not pressure:
        return items
    return [(4, pool[4].index([h, -4, 8]), [h, -4, 8]) for h in (14, 15)]


def mask_history(member, code, obs, starts, guard, stats, proof):
    bits, _, _, tapes, _ = obs
    ensure(len(bits) == 21*355 and set(bits) <= set("01"), "saved flags")
    ensure(len(tapes) in (1, 21), "saved B5 tape length")
    sequence = [[] for _ in starts]
    offsets = (0, 107, 196, 267, 320)
    for t in range(21):
        guard()
        packed = bytearray()
        for pos, (b, i, start) in enumerate(starts):
            logs = [play(start, member, code, t, table) for table in CODES]
            first = logs[0]
            ensure((first[3] == "soft") == (bits[355*t+offsets[b]+i] == "1"), "old 012 outcome")
            if b == 4 and (len(tapes) == 21 or t == 20):
                tape = tapes[t if len(tapes) == 21 else 0][i]
                ensure(first[0] == bytes(map(int, tape)), "old B5 action masks")
                stats["tapes"] += 1
            if all(m in (1, 2, 4) for m in first[0]):
                ensure(all(x == first for x in logs), "unique baseline path diverged")
                stats["strict"] += 1
                stats["strict_miss"] += first[3] != "soft"
            word = sum(2**j for j, flight in enumerate(logs) if flight[3] == "soft")
            sequence[pos].append(word)
            packed.extend(word.to_bytes(2, "big"))
        proof.update(packed)
    stats["positions"] += len(starts)*21
    return sequence


def passed(word, lane):
    """All five alternative orders as well as the ordinary order."""
    return int(word % 2 == 1 and (word // (2**lane)) % 32 == 31)


def reconstruct(words):
    flags = [passed(w, 11) for w in words]
    end = max([i for i, x in enumerate(flags) if not x], default=-1)
    retained = [int(t > end) for t in range(21)]
    text = "".join(map(str, flags))
    first_loss = text.find("10")
    changes = ["1" in text, first_loss >= 0,
               first_loss >= 0 and "1" in text[first_loss+2:], text.count("10") > 1]
    return flags, retained, changes


def add_ordinary(totals, histories, starts):
    for j, (b, _, _) in enumerate(starts):
        timeline = [reconstruct(arm[j]) for arm in histories]
        for t in range(21):
            left, peer, clock = (path[0][t] for path in timeline)
            l, p, c = (path[1][t] for path in timeline)
            block = [left, peer, clock, l, p, c, min(left, peer), min(l, p),
                     min(left, clock), min(l, c)]
            for i, x in enumerate(block):
                totals[50*t+10*b+i] += x
        for a, (_, _, transitions) in enumerate(timeline):
            for i, x in enumerate(transitions):
                totals[1050+20*a+4*b+i] += int(x)
        for period, t in enumerate((3, 20)):
            for a, arm in enumerate(histories[:2]):
                for k, lane in enumerate((1, 6)):
                    totals[1110+20*period+10*a+2*b+k] += passed(arm[j][t], lane)


def add_pressure(totals, histories):
    for a, (first, second) in enumerate(histories):
        one, two = reconstruct(first), reconstruct(second)
        for k in range(2):
            for t in range(21):
                pos = t*12+a*3+k*6
                x, y = one[k][t], two[k][t]
                totals[pos] += x
                totals[pos+1] += y
                totals[pos+2] += x & y


def verify(timer, source, ledger, label, *, pilot=False):
    initial = monotonic()
    with timer.batch():
        stress = label in SC
        arms = PAIRS[label[:2]]
        students = source.cfg["splits"][label]
        points = launches(source.starts(label), stress)
        ensure(len(students) == (6 if stress else 20), "student list")
        maps = {a: lru_cache(maxsize=65536)(source.keys[a]) for a in arms}
        proof = sha256()
        stats = Counter()
        counts = [0] * (252 if stress else 1150)
        pairs = 1 if pilot else len(students)//2
    for pair in range(pairs):
        with timer.batch():
            entries = {}
            for arm, seed, rows, saved in source.pair(label, pair):
                timer.check()
                if arm in arms:
                    ensure((arm, seed) not in entries, "duplicate member")
                    entries[arm, seed] = (rows, saved)
        for seed in students[2*pair:2*pair+2]:
            with timer.batch():
                histories = []
                for arm in arms:
                    # The enrollment identity is hashed before its 21 row-major frames.
                    proof.update(json.dumps([label, seed, arm], separators=(",", ":")).encode())
                    rows, saved = entries.pop((arm, seed))
                    histories.append(mask_history(rows, maps[arm], saved, points, timer.check, stats, proof))
                if stress:
                    add_pressure(counts, histories)
                else:
                    add_ordinary(counts, histories, points)
        ensure(not entries, "extra member")
    with timer.batch():
        ensure(stats["positions"] == 21*len(points)*pairs*2*len(arms), "incomplete direct coverage")
        if not pilot:
            expected, data = ledger.block(label)
            ensure(proof.digest() == expected, "individual order word digest " + label)
            ensure(counts == (list(data) if stress else cells(data)), "reduced counts " + label)
            stats["cells"] = len(counts)
        stats["flights"] = stats["positions"]*16
        print("timing only" if pilot else "verified", label, dict(stats),
              "seconds", round(monotonic()-initial, 3), flush=True)
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=150)
    parser.add_argument("--first", choices=ALL, default=ALL[0])
    parser.add_argument("--last", choices=ALL, default=ALL[-1])
    parser.add_argument("--pilot", action="store_true", help="time the two designated first dyads")
    args = parser.parse_args()
    keys = ["SH01", "SC01"] if args.pilot else ALL[ALL.index(args.first):ALL.index(args.last)+1]
    if not keys:
        parser.error("empty split range")
    timer = ReplayBudget(args.minutes, start=START, allow_acceptance=True)
    with exclusive():
        timer.begin()
        with timer.batch():
            ledger = Ledger(ROOT)
            archives = {name: Archive(ROOT, name) for name in ("SH", "SC")}
        stats = Counter()
        for key in keys:
            stats.update(verify(timer, archives[key[:2]], ledger, key, pilot=args.pilot))
            if not args.pilot:
                with timer.batch():
                    n = ALL.index(key)+1
                    cmd = "python tools/retention_verify.py --first " + ALL[min(n, len(ALL)-1)]
                    checkpoint(ROOT, cmd, "1149", "direct flights " + key, n, len(ALL))
    print("Timing only" if args.pilot else "Verified range", keys[0], keys[-1], dict(stats),
          "elapsed", round(monotonic()-START, 3), "longest", round(timer.max_elapsed, 3),
          "peak", working_set_peak())


if __name__ == "__main__":
    main()
