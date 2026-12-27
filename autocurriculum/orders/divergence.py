"""First departures, loss of recoverability, and first-choice-only diagnostics."""
from functools import lru_cache

from ..multi.failure import feasible_thrusts
from ..world import HORIZON, legal, step
from .flight import BASE, RULES, TABLES, eligible, fly, kind


@lru_cache(maxsize=65536)
def feasible(state, left):
    """This diagnostic never participates in flight decisions."""
    return tuple(feasible_thrusts(state, left))


def first_loss(flight):
    """One-based action eliminating the final viable landing, or None on success."""
    if flight.landed:
        return None
    for tick, state, mask, action in flight.positions():
        possible = feasible(state, HORIZON + 1 - tick)
        if not possible:
            raise ValueError("launch was already unsolvable")
        if action not in possible:
            return tick
    raise ValueError("a failed flight never lost its landing")


@lru_cache(maxsize=32)
def changers(mask, fuel_class):
    """Which whole-flight rules would first depart at this baseline decision?"""
    return tuple(j for j, rule in enumerate(RULES)
                 if TABLES[rule][fuel_class][mask] != BASE[fuel_class][mask])


def differences(old):
    """If no action differs along 012, induction gives the identical terminal path."""
    changed = {}
    if old.strict:
        return changed
    for tick, state, mask, a in old.positions():
        if mask not in (1, 2, 4):
            for j in changers(mask, min(2, state[2])):
                if j not in changed:
                    changed[j] = tick, state, mask, a
    return changed


def depart(policy, old, rule, event, *, switches=None):
    """Fly from launch. The isolated override also re-queries every later state."""
    t, state, mask, a = event
    new = fly(policy, old.start, TABLES[rule])
    j = t - 1
    if (new.actions[:j] != old.actions[:j] or new.masks[:t] != old.masks[:t]
            or new.actions[j] == a or kind(mask) == "strict"):
        raise ValueError("incorrect first departure")
    b = new.actions[j]
    if b not in eligible(mask, state[2]):
        raise ValueError("unavailable alternative")
    if switches is None:
        switches = {}
    if (t, b) not in switches:
        switches[t, b] = fly(policy, old.start, once=(t, b))
    once = switches[t, b]
    if once.actions[:t] != new.actions[:t]:
        raise ValueError("local departure mismatch")
    return new, once


def timing(loss, tick):
    if loss is None:
        return "landed"
    return "earlier" if loss < tick else "immediate" if loss == tick else "later"


def trace(flight):
    """Human-readable full path, created only for the selected case."""
    moves = []
    for tick, state, mask, action in flight.positions():
        left = HORIZON + 1 - tick
        after, _, end = step(state, action, left)
        moves.append(dict(tick=tick, left=left, state=state, legal=legal(state[2]), mask=mask,
                          evidence=kind(mask), eligible=eligible(mask, state[2]), action=action,
                          viable=feasible(state, left), after=after, end=end))
    return dict(terminal=flight.outcome, lost=first_loss(flight), moves=moves)


def case(policy, start, scope, order):
    rule = scope, order
    old = fly(policy, start)
    event = differences(old).get(RULES.index(rule) if order != "012" else 0)
    if event is None:
        if old != fly(policy, start, TABLES[rule]):
            raise ValueError("missed a changed trajectory")
        return dict(first=None, original=trace(old), changed=trace(old), once=None)
    new, once = depart(policy, old, rule, event)
    tick, state, mask, a = event
    first = dict(tick=tick, left=HORIZON + 1 - tick, state=state, mask=mask, legal=legal(state[2]),
                 eligible=eligible(mask, state[2]), evidence=kind(mask), before=a,
                 after=new.actions[tick - 1])
    return dict(first=first, original=trace(old), changed=trace(new), once=trace(once))
