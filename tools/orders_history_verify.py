"""Independent from-launch check of the post hoc SH live/peer mechanism histories."""
import argparse
from base64 import b85decode
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
from math import lcm
import os
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import canonical
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import history_series, panels, ready
from autocurriculum.runtime import checkpoint, exclusive, working_set_peak
from tools.orders_reference import Archive, actions, ensure, loss, play

SPLITS = [f"SH{n:02}" for n in range(1, 37)]
ARMS = ("live", "peer")
RULES = ("021", "102", "120", "201", "210")
CODES = [actions("both", "012")]
CODES.extend(actions(s, order) for s in ("empty", "tie", "both") for order in RULES)
WIDTHS = (107, 89, 71, 53, 35)
SCALE = 5*lcm(*WIDTHS)


def event(start, old, new, frame, rows, key):
    """Extract the first different action only after both flight logs have ended."""
    i = next(i for i, (x, y) in enumerate(zip(old[1], new[1])) if x != y)
    h, v, f = start
    for a in old[1][:i]:
        v += a-1
        h += v
        f -= a
    m = old[0][i]
    ensure(old[0][:i+1] == new[0][:i+1] and m not in (1, 2, 4), "illegal divergence")
    local = play(start, rows, key, frame, CODES[0], override=(i+1, new[1][i]))
    ticks = [loss(start, p[1], p[3]) or 0 for p in (old, new, local)]
    ensure(all((tick == 0) == (p[3] == "soft") for tick, p in zip(ticks, (old, new, local))),
           "wrong loss of reachability")
    return bytes([i+1, h, v+32, f, m, old[1][i], new[1][i], *ticks]), local[3] == "soft"


def lane(start, rows, key, frame, flags, digest, terms, examples, index):
    """Each of the 16 condition paths is run from launch, even at step zero."""
    logs = [play(start, rows, key, frame, rule) for rule in CODES]
    old = logs[0]
    landed = [flight[3] == "soft" for flight in logs]
    ensure(landed[0] == (flags == "1"), "different original outcome")
    hits = sum((1 << j) for j, x in enumerate(landed) if x)
    details = bytearray()
    mask = moved = flips = 0
    for offset, row in enumerate(terms):
        row[0] += landed[offset+1] - landed[0]
        row[1] += landed[offset+6] - landed[0]
        new = logs[offset+11]
        if old[1] == new[1]:
            ensure(old == new, "unchanged actions yield different paths")
            continue
        check, one = event(start, old, new, frame, rows, key)
        moved += 1
        mask += 2**offset
        details.extend(check)
        change = landed[offset+11] - landed[0]
        if check[4] == 0:
            row[2] += change
        row[3] += one - landed[0]
        if change:
            flips += 1
            if frame == 3 and offset == 4:
                site = list(index)
                k = "loss" if landed[0] else "gain"
                examples[k] = min(site, examples.get(k, site))
                if one == landed[0]:
                    examples["later"] = min(site, examples.get("later", site))
    digest.update(hits.to_bytes(2, "big") + bytes([mask]) + details)
    return moved, flips


def verify(timer, archive, name, series, pilot):
    start_time = monotonic()
    with timer.batch():
        starts = archive.starts(name)
        digest = sha256()
        examples = {}
        addresses = {k: lru_cache(maxsize=100000)(archive.keys[k]) for k in ARMS}
        positions = {arm: [] for arm in ARMS}
        totals = [[Fraction() for _ in range(20)] for _ in range(21)]
        moved = flips = n = 0
    for group in range(1 if pilot else 10):
        with timer.batch():
            for arm, seed, rows, obs in archive.pair(name, group):
                timer.check()
                if arm not in ARMS:
                    continue
                digest.update(canonical([name, arm, seed]))
                student = len(positions[arm])
                positions[arm].append(seed)
                sign = 1 if arm == "live" else -1
                bits = obs[0]
                ensure(len(bits) == 21*sum(WIDTHS) and not set(bits)-set("01"), "original flag stream")
                cursor = 0
                for t in range(21):
                    timer.check()
                    for b, bucket in enumerate(starts):
                        ensure(len(bucket) == WIDTHS[b], "bucket width")
                        terms = [[0]*4 for _ in RULES]
                        flags = bits[cursor:cursor+len(bucket)]
                        cursor += len(bucket)
                        for pos, origin in enumerate(bucket):
                            changes, different = lane(origin, rows, addresses[arm], t, flags[pos], digest,
                                                      terms, examples, (student, b, pos, ARMS.index(arm)))
                            moved += changes
                            flips += different
                            n += 16
                        for i, value in enumerate(sum(terms, [])):
                            totals[t][i] += Fraction(sign * value, 5 * len(bucket))
                ensure(cursor == len(bits), "flag coverage")
    with timer.batch():
        for arm in ARMS:
            ensure(positions[arm] == archive.cfg["splits"][name][:(2 if pilot else 20)], "students")
        ensure(not any(totals[0]), "initial differences")
        if not pilot:
            result = series.read(name)
            ensure(result["paths"] == digest.hexdigest(), "individual results or first departure")
            ensure(result["examples"] == examples, "example selection")
            ensure(result["moved"] == moved and result["flipped"] == flips, "change counts")
            raw = b85decode(result["terms"])
            ensure(len(raw) == 2000, "wrong reduction length")
            cells = [Fraction(int.from_bytes(raw[j:j+5], "big", signed=True), SCALE)
                     for j in range(0, len(raw), 5)]
            ensure(cells == sum(totals[1:], []), "decomposition differs")
        print("timed only" if pilot else "verified", name, n, "flights", round(monotonic()-start_time, 3),
              "seconds", flush=True)
    return n


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--first", choices=SPLITS, default=SPLITS[0])
    parser.add_argument("--last", choices=SPLITS, default=SPLITS[-1])
    parser.add_argument("--minutes", type=float, default=120)
    args = parser.parse_args()
    names = SPLITS[SPLITS.index(args.first):SPLITS.index(args.last)+1]
    if args.pilot:
        names = ["SH01"]
    if not names:
        parser.error("empty split list")
    timer = ReplayBudget(args.minutes, start=START, allow_acceptance=True)
    count = 0
    with exclusive(ROOT):
        timer.begin()
        sources = panels(timer)
        with timer.batch():
            series = None
            if not args.pilot:
                series = history_series(timer, sources)
                ready(series)
            archive = Archive(ROOT, "SH")
        for name in names:
            count += verify(timer, archive, name, series, args.pilot)
            if not args.pilot:
                j = SPLITS.index(name) + 1
                command = "python tools/orders_history_verify.py --first " + SPLITS[min(j, 35)]
                checkpoint(ROOT, command, "1148", "history reference " + name, j, 36)
            timer.check()
    print("pilot" if args.pilot else "verified", count, "flights. Elapsed", round(monotonic()-START, 3),
          "longest", round(timer.max_elapsed, 3), "peak", working_set_peak(), flush=True)


if __name__ == "__main__":
    main()
