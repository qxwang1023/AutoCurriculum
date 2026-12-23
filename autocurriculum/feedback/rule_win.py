"""Ablate the direction of the latest-outcome trigger."""


class Rule:
    def __init__(self, sizes, spec):
        self.success = [None] * len(sizes)

    def suggest(self, bucket, spent, budget, rng):
        return self.success[bucket], "repeat_success", []

    def observe(self, bucket, index, origin, actions, explored, won, start, budget):
        self.success[bucket] = index if won else None
