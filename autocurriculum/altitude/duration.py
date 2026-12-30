"""Post-flight identity for a soft contact. Uses no policy, learner or minimum-fuel routine.

A soft contact from a positive integer height is necessarily from height one
at speed -1. Summing the velocity increments gives expenditure = t - v - 1.
Thus the shortest physically possible successful duration also minimizes fuel.
"""

from collections import deque
from dataclasses import dataclass
from functools import lru_cache
from types import MappingProxyType


def geometry(h, v):
    """Can the vehicle brake before hard contact or decelerate below the ceiling?"""
    if not 1 <= h <= 40:
        return False
    drift = abs(v)*(abs(v)-1)//2
    return h >= drift if v < 0 else h+drift <= 40


@lru_cache(maxsize=1)
def distances():
    """Shortest durations with unlimited time and fuel, but the original height ceiling."""
    goals = deque([(0, -1)])
    known = {goals[0]: 0}
    while goals:
        point = goals.popleft()
        h, v = point
        y = h-v
        if 1 <= y <= 40:
            for u in (v+1, v, v-1):
                previous = y, u
                if previous not in known:
                    known[previous] = known[point] + 1
                    goals.append(previous)
    return MappingProxyType(known)


@lru_cache(maxsize=8192)
def lengths(h, v):
    """Minimum successful durations through 0, 1 or 2, counting the current tick."""
    if not 1 <= h <= 40:
        raise ValueError("nonphysical decision height")
    out = []
    for after in (v-1, v, v+1):
        d = distances().get((h+after, after))
        out.append(None if d is None else d+1)
    return tuple(out)


def budget(speed, fuel, left):
    """Every legal nonterminal transition decreases this duration budget by exactly one."""
    return min(left, fuel+speed+1)


def viable(state, left):
    h, v, fuel = state
    allowance = budget(v, fuel, left)
    return sum(1 << j for j, cost in enumerate(lengths(h, v)) if cost is not None and cost <= allowance)


def fastest(h, v):
    d = distances().get((h, v))
    if d is None or d == 0:
        return 0
    return sum(1 << j for j, cost in enumerate(lengths(h, v)) if cost == d)


@lru_cache(maxsize=65536)
def earliest(state, left=24):
    """Earliest possible loss under any legal actions. None means success is forced."""
    h, v, f = state
    if not viable(state, left):
        raise ValueError("earliest loss requires a solvable start")
    allowed = range(min(f+1, 3))
    costs = lengths(h, v)
    limit = budget(v, f, left)
    if any(costs[a] is None or costs[a] > limit for a in allowed):
        return 1
    later = []
    for a in allowed:
        if costs[a] == 1:
            continue
        u = v+a-1
        when = earliest((h+u, u, f-a), left-1)
        if when is not None:
            later.append(when+1)
    return min(later, default=None)


@dataclass(frozen=True, slots=True)
class Pressure:
    initial: int
    remaining: int
    earlier_cost: int
    lost_step_cost: int | None
    barrier: str
    fastest_offered: bool
    time_short: int | None
    fuel_short: int | None


def pressure(start, event):
    """Classify one loss only after the original priority has been followed to termination."""
    layer = distances()
    h, v, f = event.state
    left = 25 - event.tick
    d = layer.get((h, v))
    initial = layer.get(start[:2])
    if d is None or initial is None or not 1 <= left <= 24:
        raise ValueError("nonviable prefix")
    before = budget(v, f, left)
    origin = budget(start[1], start[2], 24)
    earlier = event.tick-1 + d-initial
    slack = before - d
    if (d-v-1 != event.need or event.viable != viable(event.state, left)
            or not 0 <= event.thrust <= min(2, f) or event.viable & (1 << event.thrust)
            or not 0 <= earlier <= origin-initial or origin-initial != slack+earlier
            or v+f+event.tick-1 != start[1]+start[2]):
        raise ValueError("violated duration or expenditure identity")
    y, u, g = event.after
    if (budget(u, g, left-1) != before-1 or u != v+event.thrust-1 or y != max(0, h+u)
            or g != f-event.thrust):
        raise ValueError("different successor cost")
    options = event.mask or (1 << min(f+1, 3))-1
    tight = fastest(h, v)
    if not tight or tight & ~event.viable:
        raise ValueError("no common fastest action")
    offered = bool(tight & options)
    value = lengths(h, v)[event.thrust]
    if value is None:
        barrier = "contact" if y == 0 else "ceiling" if y > 40 else "braking" if u < 0 else "climb"
        if geometry(y, u) or event.next_need is not None:
            raise ValueError("a path was assigned to a geometric failure")
        return Pressure(origin-initial, slack, earlier, None, barrier, offered, None, None)
    time = max(0, value-left)
    fuel = max(0, value-v-1-f)
    if max(time, fuel) != value-before or value-d <= slack:
        raise ValueError("incorrect loss severity")
    expected = None if time else value-u-2
    if event.next_need != expected:
        raise ValueError("inconsistent post-loss minimum")
    barrier = "both" if time and fuel else "time" if time else "fuel"
    return Pressure(origin-initial, slack, earlier, value-d, barrier, offered, time, fuel)
