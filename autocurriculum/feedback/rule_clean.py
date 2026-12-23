"""Try only failures from an unperturbed greedy trajectory."""


class Rule:
    def __init__(self, sizes, spec):
        self.fail = [None] * len(sizes)

    def suggest(self, bucket, spent, budget, rng):
        return self.fail[bucket], "greedy_miss", []

    def observe(self, bucket, index, origin, actions, explored, won, start, budget):
        self.fail[bucket] = index if not won and not explored else None
