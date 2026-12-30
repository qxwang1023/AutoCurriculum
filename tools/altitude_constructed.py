"""Differential tests using constructed tables only. No study rows, training or scores."""

from argparse import ArgumentParser
from base64 import b64encode
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys
from time import monotonic
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.altitude import independent as other, scoring
from autocurriculum.altitude.grid import HIGH, launches
from autocurriculum.altitude.protocol import Budget
from autocurriculum.altitude.reverse import groups, search
from autocurriculum.orders.inputs import Policy, checked_frames
from autocurriculum.practice.decode import fuel_key
from autocurriculum.replication.enrollment import require
from autocurriculum.runtime import exclusive, working_set_peak


def generated(level, guard):
    """One dense upper bound, one sparse pattern and one mixed table with single choices."""
    data = bytearray()
    last = length = 0
    for h in range(1, 41):
        guard()
        for v in range(-32, 32):
            for group in range(6):
                k = h * 512 + (v + 32) * 8 + group
                if level == 1 and (h > 16 or k % 5):
                    continue
                if level == 2 and (v + h + group) % 3 == 1:
                    continue
                repeats, low = divmod(k-last, 255)
                data.extend(b"\xff" * repeats)
                data.append(low)
                last = k
                if group == 0:
                    data.append(9)
                elif level == 0:
                    limit = 3 if group == 1 else 7
                    for tick in range(20):
                        data.append(9 + (k + tick) % limit)
                elif level == 1:
                    data.append(11 if group == 1 else 15)
                else:
                    data.append(8 + (1 << ((k * 17 + v) % min(group + 1, 3))))
                data.append(0)
                length += 1
    return b64encode(zlib.compress(data)).decode("ascii"), length, len(data)


def check_frames(timer):
    tables = []
    total = 0
    for mode in range(3):
        with timer.batch():
            wire, rows, raw = generated(mode, timer.check)
            tables.append(wire)
            original = checked_frames(wire, timer.check)
            require(len(original[-1]) == rows and (mode or rows == 15360), "sparse row count")
            mapping = fuel_key(scoring.FUEL)
            frozen = scoring.decode(wire, mapping, timer.check)
            require(frozen.rows == original[-1], "endpoint frame")
            for j, frame in enumerate(original):
                timer.check()
                dense = other.frame(wire, j)
                require(sum(map(bool, dense)) == len(frame)
                        and all(dense[other.index(*key)] == bits for key, bits in frame.items()),
                        "different 089 decoding")
                total += len(dense)
            print("Synthetic encoding", mode, "| rows", rows, "| unpacked B", raw, flush=True)
    print("Frame and table locations checked", total, flush=True)
    return tuple(tables)


def categories(timer):
    mapping = fuel_key(scoring.FUEL)
    classes = Counter()
    indexes = set()
    for h in range(1, 41):
        timer.check()
        for v in range(-32, 32):
            for f in range(25):
                group = other.category(h, v, f)
                require(group == mapping(h, v, f), "fuel boundary")
                classes[group] += 1
                indexes.add(other.index(h, v, group))
    # Some high-energy states never reach class 5 within 24 units of fuel.
    require(sum(classes.values()) == 64000 and min(indexes) == 0 and max(indexes) < other.SIZE,
            "unseen launch key")
    print("089 on 64000 physical states | classes", [classes[j] for j in range(6)],
          "| reachable indexes by representation", len(indexes), flush=True)


def paths(timer, tables):
    """Include all excluded starts too. Check each command and termination category directly."""
    starts = [(h, v, f) for h in range(21, 25) for v in range(-4, 2) for f in range(25)]
    stats = Counter()
    inputs = [(t, 20) for t in tables] + [(tables[0], 0)]
    for text, frame in inputs:
        with timer.batch():
            literal = other.frame(text, frame)
            reader = Policy(fuel_key(scoring.FUEL), checked_frames(text, timer.check)[frame])
            for i, coordinate in enumerate(starts):
                if i % 16 == 0:
                    timer.check()
                trips = scoring.all_orders(reader, coordinate)
                for order, actual in zip(other.PRIORITIES, trips, strict=True):
                    expected = other.fly(literal, coordinate, order)
                    require(expected == (actual.masks, actual.actions, actual.finish, actual.outcome),
                            "different flight")
                    stats[actual.outcome] += 1
                    stats["ticks"] += len(actual.actions)
    # A constant push of one at rest spends exactly 24 units in 24 steps.
    with timer.batch():
        rows = {}
        dense = bytearray(other.SIZE)
        for fuel in range(1, 25):
            key = (24, 0, other.category(24, 0, fuel))
            rows[key] = 2
            dense[other.index(*key)] = 2
        table = Policy(fuel_key(scoring.FUEL), rows)
        for v in (-1, 0):
            start = (24, v, 24)
            if v == -1:
                for j in range(24):
                    key = (24-j, -1, other.category(24-j, -1, 24-j))
                    rows[key] = 2
                    dense[other.index(*key)] = 2
            for order, actual in zip(other.PRIORITIES, scoring.all_orders(table, start), strict=True):
                expected = other.fly(bytes(dense), start, order)
                require(expected == (actual.masks, actual.actions, actual.finish, actual.outcome)
                        and actual.actions == b"\x01" * 24
                        and actual.outcome == ("soft" if v == -1 else "timeout"), "last tick priority")
                stats[actual.outcome] += 1
                stats["ticks"] += len(actual.actions)
    require(set(stats) == {"ticks", "soft", "crash", "escape", "timeout"}, "terminal coverage")
    print("Constructed path checks only", sum(stats[k] for k in other.TERMINALS[1:]),
          "| ticks", stats["ticks"], "| all four outcomes", flush=True)


def split_check(timer, tables):
    with timer.batch():
        bins = launches(HIGH)
        independently = groups(search(timer.check), 21, 24)
        require(independently == bins, "grid mismatch")
        # Fixture label only. The identifiers and tables are synthetic.
        seeds = tuple(9_000_000_000_000 + i for i in range(20))
        people = tuple((s, (tables[j%3], tables[(j+1)%3])) for j, s in enumerate(seeds))
    start = monotonic()
    primary = scoring.evaluate(timer, "NH01", seeds, people, bins, scoring.FUEL)
    elapsed = monotonic() - start
    start = monotonic()
    with timer.batch():
        independent = other.evaluate("NH01", people, independently, timer.check)
        require(independent == (primary.counts, primary.digest, primary.flights, primary.ticks),
                "different split, paths or integer totals")
        require(primary.flights == 94560, "coverage error")
    print("Constructed split and complete commitment agree | flights", primary.flights,
          "| ticks", primary.ticks, "| primary / independent s", round(elapsed, 3),
          round(monotonic()-start, 3), "| digest", sha256(primary.digest).hexdigest(), flush=True)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=10)
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(args.minutes, allow_acceptance=True)
    with exclusive():
        timer.begin()
        with timer.batch():
            categories(timer)
        tables = check_frames(timer)
        paths(timer, tables)
        split_check(timer, tables)
        print("No trained students read | elapsed s", round(monotonic()-start, 3),
              "| batches", timer.batches, "| max s", round(timer.max_elapsed, 3), "| peak B", working_set_peak())


if __name__ == "__main__":
    main()
