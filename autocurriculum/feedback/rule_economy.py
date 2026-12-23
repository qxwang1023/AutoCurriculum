"""Use the student's own reductions in fuel use as a cue for extra practice."""
from pathlib import Path

from ..codec import hash_file
from .rule_bridge import Rule as Bridge


if hash_file(Path(__file__).with_name("rule_bridge.py")) != (
        "62be4a24d539999a715c8b84a2ba00774b92dd9d5a9265139875e1acde092a0a"):
    raise ValueError("the registered predecessor has changed")


class Rule(Bridge):
    def __init__(self, sizes, spec):
        super().__init__(sizes, spec)
        self.gain = spec["gain"]
        self.filter = spec["condition"]
        if (self.gain < 1 or self.filter not in ("ever", "recent", "any", "costly")):
            raise ValueError("invalid priority cue")
        self.coasted = set()
        self.prefers_burn = set()

    def observe(self, bucket, index, origin, actions, explored, won, start, budget):
        super().observe(bucket, index, origin, actions, explored, won, start, budget)
        h, v, f = origin
        for j, digit in enumerate(actions):
            key = h, v, self.group(h, v, f)
            if digit == "0":
                if won:
                    self.coasted.add(key)
                elif self.filter == "recent":
                    self.coasted.discard(key)
            if not (explored & (1 << j)):
                if digit != "0":
                    self.prefers_burn.add(key)
                else:
                    self.prefers_burn.discard(key)
            v += int(digit) - 1
            h += v
            f -= int(digit)

    def suggest(self, bucket, spent, budget, rng):
        if spent < self.early:
            return super().suggest(bucket, spent, budget, rng)
        starts = self.origin[bucket]
        menu = rng.sample(range(len(starts)), self.width)

        def score(i):
            row = starts[i]
            if row is None:
                return -1
            burn = row in self.prefers_burn
            safe = row in self.coasted
            if self.filter == "costly":
                priority = burn
            elif self.filter == "any":
                priority = safe
            else:
                priority = safe and burn
            return self.visits[row][0] * (1 if priority else self.gain)

        index = min(menu, key=score)
        return index, "economy", [self.width, score(index)]
