"""Smooth outcome-based allocation with a fixed lower bound per bucket."""
from collections import deque
from math import exp

from ..teachers import Decision, normalize


class Policy:
    def __init__(self, sizes, settings):
        self.settings = settings
        self.queue = [deque() for _ in sizes]
        self.wins = [0]*len(sizes)
        self.limit = settings.get("window",64)
        self.prior = tuple(settings.get("prior",[1.]*len(sizes)))
        self.known = settings.get("prior_count",16)
        self.feedback = settings["feedback"]
        self.floor = settings.get("mix",.25)
        if len(self.prior)!=len(sizes) or min(self.prior)<=0 or not 0<=self.floor<=1:
            raise ValueError("invalid fixed prior")

    def plan(self, step, budget):
        rates = [(won+self.known/2)/(len(row)+self.known) for won,row in zip(self.wins,self.queue)]
        # Multiplying by a common constant leaves normalized probabilities unchanged.
        gain = self.settings.get("scale",4.) if self.feedback else 0.
        scores = [prior*exp(gain*(.5-rate)) for prior,rate in zip(self.prior,rates)]
        return Decision(normalize(scores,self.floor),"error" if self.feedback else "prior",
                        tuple((x,len(row)) for x,row in zip(self.wins,self.queue)))

    def revisit(self, bucket, rng):
        return None

    def record_lesson(self, bucket, index, origin, commands, won):
        if not self.feedback:
            return
        history = self.queue[bucket]
        if len(history)==self.limit:
            self.wins[bucket] -= history.popleft()
        history.append(int(won))
        self.wins[bucket] += int(won)
