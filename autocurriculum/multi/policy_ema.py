"""Estimate recent win rates with age weights and the same effective window."""
from math import exp

from ..teachers import Decision, normalize
from .policy_balance import Policy as ErrorPolicy


class Policy(ErrorPolicy):
    def __init__(self, sizes, settings):
        super().__init__(sizes,settings)
        if self.limit < 1:
            raise ValueError("invalid effective sample size")
        # Asymptotic effective sample size of geometric weights equals L.
        self.decay = (self.limit - 1) / (self.limit + 1)
        self.mass = [0.0]*len(sizes)
        self.win_mass = [0.0]*len(sizes)
        self.count = [0]*len(sizes)

    def plan(self, step, budget):
        evidence = []
        scores = []
        for b,prior in enumerate(self.prior):
            n = min(self.count[b], self.limit)
            w = self.win_mass[b] / self.mass[b] * n if n else 0.
            p = (w+self.known/2)/(n+self.known)
            evidence.append((w,n))
            tilt = self.settings["scale"] if self.feedback else 0
            scores.append(prior*exp(tilt*(.5-p)))
        return Decision(normalize(scores,self.floor),"ema" if self.feedback else "prior",tuple(evidence))

    def record_lesson(self, bucket, index, origin, commands, won):
        if self.feedback:
            self.count[bucket] += 1
            self.mass[bucket] = self.decay*self.mass[bucket] + 1.
            self.win_mass[bucket] = self.decay*self.win_mass[bucket] + int(won)
