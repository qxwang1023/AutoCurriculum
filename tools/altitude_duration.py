"""Validate the duration identity and common feasible actions throughout the 089 domain."""

from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.altitude.duration import (budget, distances, earliest, fastest, geometry, lengths,
                                              pressure, viable)
from autocurriculum.altitude.grid import BANDS, HIGH, launches
from autocurriculum.altitude.loss import Loss
from autocurriculum.altitude.protocol import Budget
from autocurriculum.altitude.reverse import search
from autocurriculum.altitude.scoring import FUEL
from autocurriculum.codec import canonical, fingerprint
from autocurriculum.pools import INF, minimum_fuel
from autocurriculum.practice.decode import fuel_key
from autocurriculum.replication.enrollment import require
from autocurriculum.runtime import exclusive, working_set_peak
from autocurriculum.world import legal, step


def verify_height(h, index, address, guard):
    """Intersect all physically viable action sets for every feasible query to a shared row."""
    seen = Counter()
    for v in range(-32, 32):
        guard()
        d = distances().get((h, v))
        shortest = fastest(h, v)
        costs = lengths(h, v)
        finite = [x for x in costs if x is not None]
        require(d == (min(finite) if finite else None), "different unrestricted distance")
        require((d is not None) == geometry(h, v), "different geometric condition")
        if d is not None:
            require(shortest and d-v-1 >= 0, "negative minimum expenditure")
            seen["geometric"] += 1
        rows = {}
        common = 7
        feasible = False
        for left in range(1, 25):
            expected = d - v-1 if d is not None and d <= left else INF
            require(expected == minimum_fuel(h, v, left), "different horizon cost")
            for f in range(25):
                state = (h, v, f)
                allowed = viable(state, left)
                seen["queries"] += 1
                require(index.mask(state, left) == allowed and bool(allowed) == (expected <= f)
                        and allowed < (1 << min(f+1, 3)), "inconsistent suffix or unaffordable action")
                if not allowed:
                    continue
                feasible = True
                common &= allowed
                row = address(h, v, f)
                low, union = rows.get(row, (7, 0))
                rows[row] = low & allowed, union | allowed
                seen["solvable"] += 1
                seen["tight"] += budget(v, f, left) == d
                seen["additional_options"] += allowed != shortest
                require(shortest and not shortest & ~allowed, "incompatible quickest choice")
        if feasible:
            require(common == shortest, "different common action set at equal height and velocity")
            seen["height_velocity"] += 1
        for low, high in rows.values():
            require(low and not shortest & ~low and not low & ~high, "unavoidable row conflict")
            seen["keys"] += 1
            seen["inconsistent_sets"] += low != high
    return seen


def high():
    groups = launches(HIGH)
    cells = []
    for tasks in groups:
        values = Counter()
        first = Counter()
        for h, v, f in tasks:
            d = distances()[h, v]
            slack = budget(v, f, 24)-d
            values["n"] += 1
            values["tight"] += slack == 0
            values["time_stricter"] += f+v+1 > 24
            values["equal_limits"] += f+v+1 == 24
            values["fuel_stricter"] += f+v+1 < 24
            values["only_one_safe"] += viable((h, v, f), 24).bit_count() == 1
            first[earliest((h, v, f))] += 1
        require(None not in first, "a live high query has no failing sequence")
        cells.append(dict(**values, earliest={str(k): n for k, n in sorted(first.items())}))
    return cells


def barriers(timer, graph, bounds):
    """Cover each reachable state, time and legal thrust with a still-viable prefix once."""
    with timer.batch():
        frontier = {s: s for g in launches(bounds) for s in g}
        loss_types = Counter()
        moves = starts = ending = 0
    for tick in range(1, 25):
        with timer.batch():
            left = 25-tick
            next_layer = {}
            for i, (state, launch) in enumerate(frontier.items()):
                if not i % 256:
                    timer.check()
                starts += 1
                cost = minimum_fuel(*state[:2], left)
                options = graph.mask(state, left)
                require(options and cost <= state[2], "previously lost prefix")
                for a in legal(state[2]):
                    moves += 1
                    after, _, end = step(state, a, left)
                    extra = INF if end else minimum_fuel(*after[:2], left-1)
                    if options & (1 << a):
                        require(end == "soft" or not end and extra <= after[2], "incorrect safe edge")
                        if end:
                            ending += 1
                        else:
                            next_layer.setdefault(after, launch)
                        continue
                    event = Loss(tick, state, 0, a, options, after, end, "absent",
                                 cost, None if extra == INF else extra)
                    cause = pressure(launch, event)
                    require(earliest(launch) <= tick and cause.fastest_offered, "impossible edge")
                    loss_types[cause.barrier] += 1
            frontier = next_layer
    require(not frontier, "horizon ignored")
    return dict(decisions=starts, edges=moves, soft_contacts=ending, first_losses=dict(loss_types))


def check(timer, exhaustive=False):
    with timer.batch():
        geometry = distances()
        require(len(geometry) <= 40*81+1 and all(0 <= h <= 40 and abs(v) <= 40 for h, v in geometry),
                "unbounded geometric state")
        ground = search(timer.check)
        mapping = fuel_key(FUEL)
        totals = Counter()
    for h in range(1, 41):
        with timer.batch():
            totals.update(verify_height(h, ground, mapping, timer.check))
    with timer.batch():
        example = [[f, left, viable((24, -4, f), left)] for f in (10, 11) for left in (7, 24)]
        require(len({mapping(24, -4, f) for f in (10, 11)}) == 1, "example row changed")
        require(example[0][2] == example[1][2] == example[2][2] == fastest(24, -4)
                and example[3][2] & 4 and not example[0][2] & 4, "example margin mismatch")
        require(totals["queries"] == 40*64*25*24, "incomplete 089 query coverage")
        result = dict(geometric_states=len(geometry)-1, maximum_duration=max(geometry.values()),
                      speed_range=[min(v for _, v in geometry), max(v for _, v in geometry)],
                      query_domain=dict(totals), high=high(), example=example)
    if exhaustive:
        result["boundaries"] = {k: barriers(timer, ground, v) for k, v in BANDS.items()}
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=10)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--boundaries", action="store_true", help="verify every possible first-loss edge")
    args = parser.parse_args()
    started = monotonic()
    timer = Budget(args.minutes, start=started, allow_acceptance=True)
    with exclusive():
        timer.begin()
        result = check(timer, args.boundaries)
    print(canonical(result).decode("utf8"))
    if not args.json:
        print("Duration proof", fingerprint(result), "| seconds", round(monotonic()-started, 3),
              "| batches", timer.batches, "| longest s", round(timer.max_elapsed, 3),
              "| peak B", working_set_peak())


if __name__ == "__main__":
    main()
