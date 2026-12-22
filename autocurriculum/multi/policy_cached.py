"""Incremental clock weights. Historical runs continue to use policy_clock."""
from math import exp

from ..teachers import Decision, normalize
from .policy_clock import Policy as Clock


class Policy(Clock):
    """Keep the original windows, update one score and reuse unchanged decisions."""

    def __init__(self, sizes, settings):
        super().__init__(sizes, settings)
        self._history = [(0, 0)] * len(sizes)
        self._scores = [0.] * len(sizes)
        self._phase = None
        self._decision = None

    def _score(self, bucket):
        _, boost, gain = self._phase
        wins, count = self._history[bucket]
        rate = (wins + self.known / 2) / (count + self.known)
        return self.prior[bucket] * boost[bucket] * exp((gain if self.feedback else 0.) * (.5 - rate))

    def plan(self, step, budget):
        # Always recheck the clock, even if a full window kept the same win count.
        for phase in self.schedule:
            if step < phase[0] * budget:
                break
        if phase is not self._phase:
            self._phase = phase
            self._scores = [self._score(i) for i in range(len(self._history))]
            self._decision = None
        if self._decision is None:
            rule = "clock_error" if self.feedback else "clock_prior"
            self._decision = Decision(normalize(self._scores, self.floor), rule, tuple(self._history))
        return self._decision

    def record_lesson(self, bucket, index, origin, commands, won):
        # The queue advances even when the old and new results agree.
        super().record_lesson(bucket, index, origin, commands, won)
        cell = (self.wins[bucket], len(self.queue[bucket]))
        if cell != self._history[bucket]:
            self._history[bucket] = cell
            if self._phase is not None:
                self._scores[bucket] = self._score(bucket)
            self._decision = None
