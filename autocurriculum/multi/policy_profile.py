"""A frozen time profile. There is no state derived from this student's outcomes."""
from math import isfinite

from ..teachers import Decision


class Policy:
    def __init__(self, sizes, settings):
        self.probabilities = [tuple(row) for row in settings["probabilities"]]
        self.stride = settings["stride"]
        if not self.probabilities or self.stride <= 0:
            raise ValueError("empty assignment profile")
        for p in self.probabilities:
            if (len(p) != len(sizes) or not all(isfinite(x) and x >= 0 for x in p)
                    or abs(sum(p)-1) > 1e-12):
                raise ValueError("invalid assignment profile")

    def plan(self, step, budget):
        if not 0 <= step < budget or budget != self.stride*len(self.probabilities):
            raise ValueError("clock outside the registered profile")
        j = step // self.stride
        return Decision(self.probabilities[j], "fixed_profile", (j,))

    def revisit(self, bucket, rng):
        return None

    def record_lesson(self, bucket, index, origin, commands, won):
        pass
