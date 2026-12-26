"""Entry bounds for the two high, fast descents in the SC training diagnostic.

This file has no dependency on policies, held-out lists or a landing solver.
"""
from collections import defaultdict


def ceiling(n):
    """Maximum height after n moves ending at velocity -4, for launches at most 16 and +1."""
    if type(n) is not int or not 1 <= n <= 23:
        raise ValueError("expected a nonempty prefix with at least one action still available")
    return 16+sum(min(1+i, -4+n-i) for i in range(1, n+1))


def earliest(h):
    if h not in (14, 15):
        raise ValueError("unexpected focus row")
    return next(n for n in range(1, 24) if ceiling(n) >= h)


FIRST = {h: earliest(h) for h in (14, 15)}


class Visits:
    """Count the first move of each assigned flight separately from visits in midflight."""

    def __init__(self, h):
        self.h = h
        self.parts = defaultdict(list)

    def observe(self, fuel, action, prefix, peak):
        if prefix == 0:
            if peak != self.h:
                raise ValueError("inconsistent initial height")
        elif not FIRST[self.h] <= prefix <= 23 or not self.h+10 <= peak <= 40 or self.h > ceiling(prefix):
            raise ValueError("impossible logged arrival")
        self.parts[fuel, action].append((prefix, peak))

    def attach(self, rows):
        combined = []
        expected = set()
        for row in rows:
            key = tuple(row[:2])
            if key in expected or len(self.parts.get(key, ())) != row[2]:
                raise ValueError("entry counts do not match recorded attempts")
            expected.add(key)
            later = [(n, z) for n, z in self.parts[key] if n]
            direct = row[2]-len(later)
            combined.append([*row, direct, min((n for n, _ in later), default=None),
                             min((z for _, z in later), default=None)])
        if set(self.parts) != expected:
            raise ValueError("unassigned entry records")
        return combined


def verified(h, items):
    """A direct update in the stress panels must have a different starting reserve."""
    if h not in FIRST:
        raise ValueError("unknown launch")
    for row in items:
        if len(row) != 9:
            raise ValueError("missing entry evidence")
        n = row[2]
        direct, depth, peak = row[6:]
        if type(direct) is not int or not 0 <= direct <= n or direct and row[0] == 8:
            raise ValueError("invalid launch visits")
        if n == direct:
            if depth is not None or peak is not None:
                raise ValueError("no midflight visits")
        elif (type(depth) is not int or type(peak) is not int or not FIRST[h] <= depth <= 23
              or not h+10 <= peak <= 40 or h > ceiling(depth)):
            raise ValueError("inconsistent midflight visit")


def counts(items):
    assigned = sum(x[6] for x in items)
    arrived = sum(x[2]-x[6] for x in items)
    return [assigned, arrived, *[min((x[j] for x in items if x[j] is not None), default=None)
                                 for j in (7, 8)]]
