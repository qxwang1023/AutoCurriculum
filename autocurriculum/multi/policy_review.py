"""Occasionally retry a training task after repeated failures, with spacing."""
from .policy_balance import Policy as ErrorPolicy


class Policy(ErrorPolicy):
    def __init__(self, sizes, settings):
        super().__init__(sizes,settings)
        self.history = [{} for _ in sizes]
        self.counts = [0 for _ in sizes]
        self.enabled = False
        self.retry = settings["retry"]
        self.start = settings["start"]
        self.delay = settings["delay"]
        self.streak = settings["streak"]
        if (not 0 <= self.retry <= 1 or not 0 <= self.start <= 1 or self.delay < 1 or self.streak < 1):
            raise ValueError("invalid spaced review")

    def plan(self, step, budget):
        self.enabled = step >= self.start * budget
        return super().plan(step,budget)

    def revisit(self, bucket, rng):
        if not self.enabled or rng.random() >= self.retry:
            return None
        recent = self.counts[bucket] - self.delay
        eligible = [i for i,(seen,at) in self.history[bucket].items()
                    if seen >= self.streak and at <= recent]
        return rng.choice(eligible) if eligible else None

    def record_lesson(self, bucket, index, origin, commands, won):
        super().record_lesson(bucket,index,origin,commands,won)
        # The comparison counts exposures, so the timing and eligibility
        # logic in the feedback-free recipe never sees a win or loss.
        self.counts[bucket] += 1
        history = self.history[bucket]
        count = history.get(index,(0,0))[0] + 1
        if self.feedback and won:
            count = 0
        history[index] = (count,self.counts[bucket])
