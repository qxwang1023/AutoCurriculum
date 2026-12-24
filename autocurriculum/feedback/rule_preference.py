"""An optional one-pass implementation of the selected 1023 training rule.

The independent LH and W experiments use the original, general implementation.
Only completed training logs feed this drop-in. It does not access the learner.
"""
from .learner import classifier


class Row:
    __slots__ = ("values", "best", "coasts", "credited")

    def __init__(self, fuel):
        self.values = [0.] * min(3, fuel+1)
        self.best = 0.
        self.coasts = 0
        self.credited = False


class Rule:
    """Fuse visitation counts and estimate updates. Forget edges after the switch."""
    def __init__(self, sizes, spec):
        expected = dict(focus="next", condition="burn", until=8000, candidates=8,
                        alpha=.18, gamma=.97, gain=2, probability=.55)
        if ({k: x for k, x in spec.items() if k not in ("kind", "fuel")} != expected
                or spec["kind"] != "preference" or min(sizes) < expected["candidates"]):
            raise ValueError("the one-pass rule only implements 1023")
        self.classify = classifier(spec["fuel"])
        self.rows = {}
        self.origin = [[None]*n for n in sizes]
        self.edges = {}
        self.alpha = spec["alpha"]
        self.gamma = spec["gamma"]
        self.until = spec["until"]
        self.width = spec["candidates"]
        self.gain = spec["gain"]

    def row(self, h, v, f):
        key = h, v, self.classify(h, v, f)
        item = self.rows.get(key)
        if item is None:
            item = self.rows[key] = Row(f)
        return item

    def observe(self, bucket, index, origin, actions, explored, won, start, budget):
        early = start < self.until
        if not early and self.edges:
            self.edges.clear()
        h, v, f = origin
        current = self.row(h, v, f)
        self.origin[bucket][index] = current
        last = len(actions)-1
        for j, digit in enumerate(actions):
            a = ord(digit)-48
            if a == 0:
                current.coasts += 1
            if j == last:
                target = 1. if won else -1.
                if won and early:
                    current.credited = True
                successor = None
            else:
                v += a-1
                h += v
                f -= a
                successor = self.row(h, v, f)
                target = self.gamma*successor.best
                if early:
                    self.edges.setdefault(current, set()).add(successor)
                    if successor.credited:
                        current.credited = True
            values = current.values
            values[a] += self.alpha*(target-values[a])
            current.best = max(values)
            current = successor

    def suggest(self, bucket, spent, budget, rng):
        starts = self.origin[bucket]
        chosen = lowest = None
        early = spent < self.until
        for i in rng.sample(range(len(starts)), self.width):
            row = starts[i]
            if row is None:
                cost = -1
            elif early:
                cost = row.coasts
                if not row.credited and any(other.credited for other in self.edges.get(row, ())):
                    cost = -2
            else:
                cost = row.coasts if row.best > row.values[0] else self.gain*row.coasts
            if lowest is None or cost < lowest:
                chosen, lowest = i, cost
                if lowest == (-2 if early else -1):
                    break
        selected = starts[chosen]
        if early:
            reason = "bridge"
        elif selected is None:
            reason = "unseen"
        else:
            reason = "residual" if selected.best > selected.values[0] else "coast"
        return chosen, reason, [self.width, lowest]
