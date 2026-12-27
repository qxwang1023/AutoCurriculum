"""Post-hoc minimal witnesses for *observed* full-rule outcome changes.

These witnesses never drive the registered simulations, select a rule or change
a student. At a reached state the only alternatives are its own 012 decision and
the decision given by the selected intervention. A changed decision costs one.
"""
from ..world import HORIZON, step
from .flight import BASE, TABLES
from .paired import require


def witness(policy, origin, rule, target, guard):
    """Minimize the number of actual action overrides, then the tuple of their ticks.

    Traverse all permitted continuations of this flight. No feasibility solver or
    cached estimate from any other student, time or policy is used here.
    """
    chosen = TABLES[rule]
    memo = {}

    def search(state, left):
        key = (state, left)
        if key in memo:
            return memo[key]
        if len(memo) % 256 == 0:
            guard()
        mask = policy.mask(state)
        fuel = min(state[2], 2)
        base, other = BASE[fuel][mask], chosen[fuel][mask]
        best = None
        for a in (base,) if base == other else (base, other):
            after, _, end = step(state, a, left)
            if end:
                suffix = () if (end == "soft") == target else None
            else:
                suffix = search(after, left-1)
            if suffix is None:
                continue
            option = suffix if a == base else ((HORIZON+1-left, a), *suffix)
            if best is None or (len(option), option) < (len(best), best):
                best = option
            if best == ():
                break
        memo[key] = best
        return best

    return search(tuple(origin), HORIZON)


def inspect_witness(policy, origin, rule, actions, target):
    """Replay a supplied tick list on the student's own newly reached rows."""
    selected = dict(actions)
    require(len(selected) == len(actions), "duplicate override tick")
    table = TABLES[rule]
    state = tuple(origin)
    for tick in range(1, HORIZON + 1):
        m = policy.mask(state)
        f = min(state[2], 2)
        a = BASE[f][m]
        if tick in selected:
            new = selected.pop(tick)
            require(new != a and new == table[f][m], "invalid explanation action")
            a = new
        state, _, end = step(state, a, HORIZON+1-tick)
        if end:
            require(not selected and (end == "soft") == target, "incomplete explanation")
            return end
    raise ValueError("unterminated explanation")


def explain(policy, start, rule, record, guard):
    """Return a shortest witness only on flips. Empty means no flip to explain."""
    before, after, once = (x == "soft" for x in record[-3:])
    if before == after:
        return ()
    t = record[2]
    if once == after:
        path = ((t, record[7]),)
    else:
        path = witness(policy, start, rule, after, guard)
        require(path and path[0][0] >= t, "absent or premature witness")
    inspect_witness(policy, start, rule, path, after)
    return path
