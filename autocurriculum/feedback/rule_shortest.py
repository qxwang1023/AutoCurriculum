"""One-pass implementation of the selected 1127 teacher for exact replay."""
from .learner import classifier


class Row:
    __slots__ = ("values", "best", "coasts", "credited", "lengths", "cost", "cue")

    def __init__(self, fuel):
        self.values = [0.] * min(3, fuel+1)
        self.best = 0.
        self.coasts = 0
        self.credited = False
        self.lengths = [25] * len(self.values)
        self.cost = 0
        self.cue = "coast"

    def update(self, a, target, successful_length):
        values = self.values
        values[a] += .18*(target-values[a])
        self.best = max(values)
        if a == 0:
            self.coasts += 1
        if successful_length and successful_length < self.lengths[a]:
            self.lengths[a] = successful_length
        preferred = values.index(self.best)
        if min(self.lengths) < self.lengths[preferred]:
            self.cost, self.cue = self.coasts, "duration"
        else:
            self.cost = 4*self.coasts
            self.cue = "residual" if preferred else "coast"


class Rule:
    """Fuse three passes over a completed flight. No access to the student's state."""

    def __init__(self, sizes, spec):
        expected = dict(kind="shortest", condition="burn", gain=1, extra=4, scope="any",
                        focus="next", candidates=8, early_candidates=24, late_candidates=24,
                        probability=.55, until=8000, gamma=.97, alpha=.18)
        if ({k: v for k, v in spec.items() if k != "fuel"} != expected
                or "fuel" not in spec or len(sizes) != 5 or min(sizes) < 24):
            raise ValueError("this implementation requires the exact 1127 specification")
        self.classify = classifier(spec["fuel"])
        self.rows = {}
        self.origin = [[None]*n for n in sizes]
        self.edges = {}

    def row(self, h, v, f):
        key = h, v, self.classify(h, v, f)
        item = self.rows.get(key)
        if item is None:
            item = self.rows[key] = Row(f)
        return item

    def observe(self, bucket, index, origin, actions, explored, won, start, budget):
        early = start < 8000
        if not early and self.edges:
            self.edges.clear()
        h, v, f = origin
        item = self.row(h, v, f)
        self.origin[bucket][index] = item
        size = len(actions)
        for j, digit in enumerate(actions, 1):
            a = ord(digit)-48
            if j == size:
                target = 1. if won else -1.
                if early and won:
                    item.credited = True
                child = None
            else:
                f -= a
                v += a-1
                h += v
                child = self.row(h, v, f)
                # Look up the pre-update value, even for a self-loop.
                target = .97*child.best
                if early:
                    self.edges.setdefault(item, set()).add(child)
                    if child.credited:
                        item.credited = True
            item.update(a, target, size+1-j if won else 0)
            item = child

    def suggest(self, bucket, spent, budget, rng):
        starts = self.origin[bucket]
        menu = rng.sample(range(len(starts)), 24)
        early = spent < 8000
        minimum = -2 if early else -1
        best = None
        for i in menu:
            row = starts[i]
            if row is None:
                cost = -1
            elif early:
                cost = row.coasts
                if not row.credited and any(x.credited for x in self.edges.get(row, ())):
                    cost = -2
            else:
                cost = row.cost
            if best is None or cost < best:
                chosen = i
                best = cost
                if best == minimum:
                    break
        reason = "bridge" if early else "unseen" if best == -1 else starts[chosen].cue
        return chosen, reason, [24, best]
