"""One-step feedback baseline. Retry the last unfinished difficulty in a bucket."""


class Rule:
    def __init__(self, sizes, spec):
        self.fail = [None] * len(sizes)

    def suggest(self, bucket, spent, budget, rng):
        return self.fail[bucket], "retry", []

    def observe(self, bucket, index, origin, actions, explored, won, start, budget):
        self.fail[bucket] = None if won else index
