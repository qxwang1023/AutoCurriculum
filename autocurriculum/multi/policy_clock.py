"""Combine log-based error weighting with an explicit, removable clock prior."""
from math import exp

from ..teachers import Decision, normalize
from .policy_balance import Policy as ErrorPolicy


class Policy(ErrorPolicy):
    def __init__(self, sizes, settings):
        super().__init__(sizes,settings)
        self.schedule = settings["schedule"]
        end = 0.
        for until, boost, gain in self.schedule:
            if not (end < until <= 1 and len(boost)==len(sizes) and min(boost)>0 and 0 <= gain <= 20):
                raise ValueError("invalid weighting schedule")
            end = until
        if end != 1:
            raise ValueError("incomplete weighting schedule")

    def plan(self, step, budget):
        for until, boost, gain in self.schedule:
            if step < until*budget:
                break
        rates = [(w+self.known/2)/(len(q)+self.known) for w,q in zip(self.wins,self.queue)]
        if not self.feedback:
            gain = 0.
        scores = [p*b*exp(gain*(.5-rate)) for p,b,rate in zip(self.prior,boost,rates)]
        history = tuple((w,len(q)) for w,q in zip(self.wins,self.queue))
        return Decision(normalize(scores,self.floor),"clock_error" if self.feedback else "clock_prior",history)
