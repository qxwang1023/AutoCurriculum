"""Audit every reachable post-launch decision, including already doomed paths."""

import argparse
from collections import Counter
from itertools import product
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.altitude.grid import BANDS, viable_actions
from autocurriculum.altitude.reverse import search
from autocurriculum.codec import canonical, fingerprint
from autocurriculum.pools import minimum_fuel
from autocurriculum.replication.enrollment import require
from autocurriculum.replication.protocol import Budget
from autocurriculum.runtime import exclusive, working_set_peak
from autocurriculum.world import step


def visit(state, left, graph, following, counts):
    """Compare a forward simulator and backward search, retaining nonterminal failures."""
    h, v, f = state
    need = minimum_fuel(h, v, left)
    reverse = graph.mask(state, left)
    require(reverse == viable_actions(state, left) and bool(reverse) == (need <= f),
            "inconsistent viability at " + str((state, left)))
    counts["decisions"] += 1
    if reverse:
        # Successful contact speed is necessarily -1. Summing the velocity
        # increments gives cost = duration - 1 - initial velocity.
        require(need == graph.distance[state] - 1 - v, "cost and duration disagree")
        counts["solvable"] += 1
        counts["only_one_safe"] += reverse.bit_count() == 1
    for a in range(min(f, 2) + 1):
        velocity = v - 1 + a
        y = h + velocity
        nxt = (max(y, 0), velocity, f - a)
        if y <= 0:
            expected = "soft" if velocity == -1 else "crash"
        elif y > 40:
            expected = "escape"
        elif left == 1:
            expected = "timeout"
        else:
            expected = ""
            following.add(nxt)
        observed, reward, outcome = step(state, a, left)
        require(observed == nxt and outcome == expected
                and reward == (1 if expected == "soft" else -int(bool(expected))), "transition mismatch")
        suffix = expected == "soft" or (not expected and graph.distance.get(nxt, 25) < left)
        require(suffix == bool(reverse & 1 << a), "invalid successor test")
        counts["actions"] += 1
        counts[expected or "continue"] += 1
        counts["safe"] += suffix
        if reverse and not suffix:
            counts["first_loss_edges"] += 1


def sweep(timer, graph, bounds):
    first, last = bounds
    frontier = set(product(range(first, last + 1), range(-4, 2), range(25)))
    layers = []
    total = Counter()
    for left in range(24, 0, -1):
        with timer.batch():
            following = set()
            counts = Counter()
            for j, state in enumerate(frontier):
                if not j % 512:
                    timer.check()
                visit(state, left, graph, following, counts)
            require(counts["decisions"] == len(frontier), "incomplete layer")
            layers.append(dict(left=left, **counts))
            total.update(counts)
            frontier = following
    require(not frontier, "unresolved successor at horizon")
    return dict(layers=layers, total=dict(total))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--band", choices=[*BANDS, "all"], default="high")
    parser.add_argument("--minutes", type=float, default=10)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(args.minutes, ROOT, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            reverse = search(timer.check)
        data = {}
        for name in (BANDS if args.band == "all" else [args.band]):
            data[name] = sweep(timer, reverse, BANDS[name])
            viable_actions.cache_clear()
            if not args.json:
                print(name, data[name]["total"], fingerprint(data[name]), flush=True)
    if args.json:
        print(canonical(data).decode("utf8"))
    else:
        print("Wall", round(monotonic() - start, 3), "s, max batch", round(timer.max_elapsed, 3),
              "s, peak", working_set_peak(), "B")


if __name__ == "__main__":
    main()
