"""Launch enumeration and ex post viability. Never consulted to choose policy actions."""

from functools import lru_cache
from itertools import product

from ..codec import fingerprint
from ..pools import bucket, enumerate_pool, height_shift, minimum_fuel
from ..replication.enrollment import require
from ..world import CEILING, HORIZON, legal, step

ORIGINAL = (1, 16)
BRIDGE = (17, 20)
HIGH = (21, 24)
BANDS = {"original": ORIGINAL, "bridge": BRIDGE, "high": HIGH}
CUTS = (14, 9, 5, 2)


def candidates(bounds):
    lo, hi = bounds
    return product(range(lo, hi + 1), range(-4, 2), range(25))


def launches(bounds):
    """A full grid, never a sample. Lexicographic within each of the five buckets."""
    groups = [[] for _ in range(5)]
    for start in candidates(bounds):
        need = minimum_fuel(*start[:2], HORIZON)
        if need <= start[2]:
            groups[bucket(start, need)].append(start)
    require(all(groups), "empty bucket in the registered grid")
    return tuple(map(tuple, groups))


@lru_cache(maxsize=None)
def viable_actions(state, left):
    """Ex post action mask for a charged tick including the action just observed."""
    require(type(left) is int and 1 <= left <= HORIZON, "remaining ticks outside horizon")
    mask = 0
    for a in legal(state[2]):
        nxt, _, outcome = step(state, a, left)
        if outcome == "soft" or not outcome and minimum_fuel(*nxt[:2], left - 1) <= nxt[2]:
            mask |= 1 << a
    return mask


def inventory(bounds, bins):
    first, last = bounds
    widths = list(map(len, bins))
    total = (last - first + 1) * 6 * 25
    pieces = []
    for h in range(first, last + 1):
        row = [sum(x[0] == h for x in b) for b in bins]
        needs = [minimum_fuel(h, v, HORIZON) for v in range(-4, 2)]
        pieces.append(dict(height=h, widths=row, feasible=sum(row),
                           minimum=[q if q <= 24 else None for q in needs]))
    return dict(heights=[first, last], candidates=total, feasible=sum(widths), widths=widths,
                excluded=total - sum(widths), digest=fingerprint(bins), rows=pieces)


def audit(guard):
    """Cross-check even the excluded launches. The reverse graph uses no project physics."""
    from .reverse import groups, search

    require((CEILING, HORIZON) == (40, 24), "different dynamics")
    graph = search(guard)
    result = {}
    for name, bounds in BANDS.items():
        guard()
        bins = launches(bounds)
        require(bins == groups(graph, *bounds), "launch or bucket disagreement " + name)
        eligible = set(s for b in bins for s in b)
        if bounds == ORIGINAL:
            require(eligible == {s for s, _ in enumerate_pool()}, "changed ordinary population")
        if bounds == BRIDGE:
            require(bins == tuple(map(tuple, height_shift())), "changed transfer population")
        for i, state in enumerate(candidates(bounds)):
            if i % 128 == 0:
                guard()
            mask = viable_actions(state, HORIZON)
            require(mask == graph.mask(state, HORIZON) and bool(mask) == (state in eligible),
                    "different feasible first actions at " + str(state))
        result[name] = inventory(bounds, bins)
    return result
