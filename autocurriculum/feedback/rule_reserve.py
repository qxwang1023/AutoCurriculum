"""Prefer first-hand low-reserve practice within an observed shared row."""
from pathlib import Path

from ..codec import hash_file
from .rule_frontier import Rule as Frontier


if hash_file(Path(__file__).with_name("rule_frontier.py")) != (
        "76905987dcee57494c78ecd2ac35756ce35d3699423d35310800731d930ffd0b"):
    raise ValueError("changed frontier selector")


class Rule(Frontier):
    def __init__(self, sizes, spec):
        super().__init__(sizes, spec)
        self.minimum = {}
        self.fuel = [[None] * n for n in sizes]
        self.multiplier = spec["factor"]
        self.routine = spec.get("when", "always")
        if self.multiplier < 1 or self.routine not in ("always", "burn"):
            raise ValueError("invalid reserve priority")
        self.burn = set()

    def observe(self, bucket, index, origin, actions, explored, won, start, budget):
        super().observe(bucket, index, origin, actions, explored, won, start, budget)
        h, v, f = origin
        self.fuel[bucket][index] = f
        for j, digit in enumerate(actions):
            key = h, v, self.group(h, v, f)
            self.minimum[key] = min(self.minimum.get(key, f), f)
            if not (explored & (1 << j)):
                if digit == "0":
                    self.burn.discard(key)
                else:
                    self.burn.add(key)
            v += int(digit) - 1
            h += v
            f -= int(digit)

    def suggest(self, bucket, spent, budget, rng):
        if spent < self.early:
            return super().suggest(bucket, spent, budget, rng)
        menu = rng.sample(range(len(self.origin[bucket])), self.width)

        def cost(i):
            row = self.origin[bucket][i]
            if row is None:
                return -1
            low = self.minimum[row] == self.fuel[bucket][i]
            useful = low and (self.routine == "always" or row in self.burn)
            return self.visits[row][0] * (1 if useful else self.multiplier)

        ix = min(menu, key=cost)
        return ix, "reserve", [self.width, cost(ix)]
