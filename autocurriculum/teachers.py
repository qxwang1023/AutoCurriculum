"""Curricula see bucket sizes, the step clock and completed training outcomes only."""
from collections import deque
from typing import NamedTuple


class Decision(NamedTuple):
    probabilities: tuple[float, ...]
    rule: str
    # Per-bucket evidence at the time of selection, not after the episode.
    evidence: tuple = ()


def uniform(n):
    return (1.0 / n,) * n


def one_hot(index, n):
    return tuple(float(i == index) for i in range(n))


def normalize(scores, floor=0.0):
    total = sum(scores)
    if total <= 0:
        return uniform(len(scores))
    return tuple((1.0 - floor) * x / total + floor / len(scores) for x in scores)


def choose(probabilities, rng):
    z = rng.random()
    for i, p in enumerate(probabilities):
        z -= p
        if z < 0:
            return i
    # The last nonzero entry also handles tiny floating-point roundoff.
    return max(i for i, p in enumerate(probabilities) if p > 0)


class Teacher:
    def __init__(self, sizes, options):
        self.n = len(sizes)
        self.sizes = tuple(sizes)
        self.options = options

    def plan(self, step, budget):
        return Decision(uniform(self.n), "uniform")

    def record(self, bucket, won):
        pass


class UniformTask(Teacher):
    def plan(self, step, budget):
        return Decision(normalize(self.sizes), "task")


class Fixed(Teacher):
    def plan(self, step, budget):
        i = min(self.n - 1, step * self.n // budget)
        return Decision(one_hot(i, self.n), "fixed", (i,))


class Rolling(Teacher):
    def __init__(self, sizes, options):
        super().__init__(sizes, options)
        self.history = deque(maxlen=options["window"])
        self.index = 0
        self.move = "start"
        self.trigger = None

    def plan(self, step, budget):
        return Decision(one_hot(self.index, self.n), "rolling",
                        (self.index, len(self.history), sum(self.history), self.move, self.trigger))

    def record(self, bucket, won):
        if bucket != self.index:
            raise ValueError("off-policy lesson passed to rolling teacher")
        self.history.append(int(won))
        if len(self.history) < self.history.maxlen:
            return
        mean = sum(self.history) / len(self.history)
        target = self.index
        if mean >= self.options["promote"]:
            target = min(self.n - 1, target + 1)
        elif mean <= self.options["retreat"]:
            target = max(0, target - 1)
        if target != self.index:
            self.move = "up" if target > self.index else "down"
            self.trigger = mean
            self.index = target
            self.history.clear()


class Preview(Rolling):
    """A rolling gate with occasional uniformly sampled preview lessons."""
    def plan(self, step, budget):
        active, _, evidence = super().plan(step, budget)
        return Decision(normalize(active, self.options.get("preview_mix", 0.2)), "preview", evidence)

    def record(self, bucket, won):
        # Only attempts in the current type measure readiness for the next one.
        if bucket == self.index:
            super().record(bucket, won)


class Progress(Teacher):
    statistic = "progress"
    review = True

    def __init__(self, sizes, options):
        super().__init__(sizes, options)
        self.window = options["window"]
        self.histories = [deque(maxlen=2 * self.window) for _ in sizes]
        self.completed = 0

    def record(self, bucket, won):
        self.histories[bucket].append(int(won))
        self.completed += 1

    def score(self, earlier, recent):
        if self.statistic == "middle":
            return 4 * recent * (1 - recent)
        change = recent - earlier
        gain = max(0.0, change)
        if self.statistic == "positive":
            return gain
        return gain + self.options["forget_weight"] * max(0.0, -change)

    def plan(self, step, budget):
        if self.completed < self.n * self.options["warm_each"]:
            i = self.completed % self.n
            return Decision(one_hot(i, self.n), "warm", (self.completed,))
        if any(len(row) < 2 * self.window for row in self.histories):
            return Decision(uniform(self.n), "insufficient", tuple(map(len, self.histories)))
        pairs = []
        scores = []
        for history in self.histories:
            row = list(history)
            old, new = sum(row[:self.window]), sum(row[self.window:])
            pairs.append((old, new))
            scores.append(self.score(old / self.window, new / self.window) + self.options["smooth"])
        floor = self.options["uniform_mix"] if self.review else 0.0
        return Decision(normalize(scores, floor), self.statistic, tuple(pairs))


class Positive(Progress):
    statistic = "positive"


class Middle(Progress):
    statistic = "middle"


class NoReview(Progress):
    # Remove the scheduled uniform revisits, keep the loss signal and smoothing.
    review = False


class Deficit(Progress):
    """Give persistent errors weight even in a window with little net change."""
    statistic = "deficit"

    def score(self, earlier, recent):
        return super().score(earlier, recent) + self.options.get("deficit_weight", 0.5) * (1 - recent)


REGISTRY = {
    "uniform": Teacher,
    "task": UniformTask,
    "fixed": Fixed,
    "rolling": Rolling,
    "preview": Preview,
    "progress": Progress,
    "positive": Positive,
    "middle": Middle,
    "no_review": NoReview,
    "deficit": Deficit,
}


def make(name, sizes, options):
    return REGISTRY[name](sizes, options)
