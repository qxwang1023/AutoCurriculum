"""Prioritize logged transitions whose observed successor has improved.

The teacher maintains its own estimates, updated once per completed training
transition. It never asks the learner for a value or simulates another action.
"""
from math import isfinite

from .rule_bridge import Rule as Bridge


class Rule(Bridge):
    def __init__(self, sizes, spec):
        super().__init__(sizes, spec)
        self.alpha = spec["alpha"]
        self.gamma = spec["gamma"]
        self.condition = spec["condition"]
        self.gain = spec["gain"]
        self.late_width = spec.get("late_candidates", self.width)
        self.score_limit = spec.get("limit", 0)
        if (self.kind != "next" or self.late != "coast" or self.condition not in (
                "overtake", "increase", "positive", "burn", "untried", "margin", "drop")
                or not 0 < self.alpha <= 1 or not 0 < self.gamma <= 1
                or not 1 <= self.late_width <= min(sizes)
                or not isfinite(self.gain) or not 1 <= self.gain <= 128
                or not 0 <= self.score_limit <= 100):
            raise ValueError("invalid residual rule")
        self.values = {}
        self.last = {}
        self.since = {}

    def observe(self, bucket, index, origin, actions, explored, won, start, budget):
        super().observe(bucket, index, origin, actions, explored, won, start, budget)
        h, v, f = origin
        for j, digit in enumerate(actions):
            key = h, v, self.group(h, v, f)
            if key not in self.values:
                self.values[key] = [0.] * (min(2, f)+1)
            row = self.values[key]
            a = int(digit)
            v = v+a-1
            f -= a
            h += v
            if j+1 == len(actions):
                target = 1. if won else -1.
                event = target
            else:
                event = h, v, self.group(h, v, f)
                target = self.gamma*max(self.values.get(event, (0.,)))
            row[a] += self.alpha*(target-row[a])
            self.last[key, a] = event
            self.since[key] = self.since.get(key, 0)+1 if a else 0

    def target(self, key, a):
        event = self.last.get((key, a))
        if event is None:
            return 0.
        if isinstance(event, tuple):
            return self.gamma*max(self.values.get(event, (0.,)))
        return event

    def prefer(self, key):
        row = self.values[key]
        maximum = max(row)
        if row[0] == maximum or self.score_limit and self.since[key] >= self.score_limit:
            return False
        signal = self.condition
        if signal == "burn":
            return True
        if signal == "untried":
            return (key, 0) not in self.last
        if signal == "drop":
            return self.target(key, row.index(maximum)) < row[0]
        if (key, 0) not in self.last:
            return False
        value = self.target(key, 0)
        if signal == "margin":
            return value > self.target(key, row.index(maximum))
        if signal == "increase":
            return value > row[0]
        if signal == "positive":
            return value > 0.
        return value > maximum

    def suggest(self, bucket, spent, budget, rng):
        if spent < self.early:
            return super().suggest(bucket, spent, budget, rng)
        starts = self.origin[bucket]
        menu = rng.sample(range(len(starts)), self.late_width)

        def rank(i):
            key = starts[i]
            if key is None:
                return -1
            return self.visits[key][0] * (1 if self.prefer(key) else self.gain)

        chosen = min(menu, key=rank)
        key = starts[chosen]
        reason = "unseen" if key is None else "residual" if self.prefer(key) else "coast"
        return chosen, reason, [self.late_width, rank(chosen)]
