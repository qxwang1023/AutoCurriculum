"""Verify every assignment from previously recorded states and terminal results."""
from collections import Counter, defaultdict

from ..feedback.witness import Witness
from .decoding import row_function


class Reviewer(Witness):
    def __init__(self, cfg, job, sizes, tape):
        super().__init__(cfg, job, sizes, tape)
        self.key = row_function(self.arm["fuel"])
        self.reasons = Counter()
        self.credit = set()
        self.paths = defaultdict(set)
        self.coasts = Counter()
        self.since_coast = Counter()
        self.fits = {}
        self.next = {}

    def draw(self, tick, b, i, k):
        self.early = tick < self.spec["until"]
        super().draw(tick, b, i, k)
        tag = self.snapshot[3]
        if tag == "bridge":
            score = self.snapshot[-1][-1][1]
            tag = "link" if score == -2 else "unseen" if score == -1 else "counts"
        self.reasons[("early_" if self.early else "late_")+tag] += 1

    def action(self, tick, h, v, f, a, row):
        super().action(tick, h, v, f, a, row)
        self.visited[-1] = ((h, v, self.key(h, v, f)), a, f)

    def expected(self, row, action):
        if (row, action) not in self.next:
            return 0.
        child, reward = self.next[row, action]
        if child is None:
            return reward
        return self.spec["gamma"]*max(self.fits.get(child, [0.]))

    def finish(self, b, i, won):
        self.by_origin[b][i] = self.visited[0][0]
        for j, (s, a, f) in enumerate(self.visited):
            if a == 0:
                self.coasts[s] += 1
                self.since_coast[s] = 0
            else:
                self.since_coast[s] += 1
            estimates = self.fits.setdefault(s, [0.] * min(3, f+1))
            if j < len(self.visited)-1:
                t = self.visited[j+1][0]
                self.next[s, a] = t, 0.
                if self.early:
                    self.paths[s].add(t)
                    if t in self.credit:
                        self.credit.add(s)
            else:
                self.next[s, a] = None, 1.0 if won else -1.0
                if won and self.early:
                    self.credit.add(s)
            diff = self.expected(s, a) - estimates[a]
            estimates[a] = estimates[a] + diff*self.spec["alpha"]

    def priority(self, s):
        values = self.fits[s]
        best = values.index(max(values))
        cap = self.spec.get("limit")
        if not best or cap and self.since_coast[s] >= cap:
            return False
        kind = self.spec["condition"]
        if kind == "drop":
            return self.expected(s, best) < values[0]
        if kind == "burn":
            return True
        if kind == "untried":
            return self.coasts[s] == 0
        if self.coasts[s] == 0:
            return False
        bound = {"increase": values[0], "positive": 0., "margin": self.expected(s, best),
                 "overtake": values[best]}[kind]
        return self.expected(s, 0) > bound

    def review(self, tick, b):
        phase = "early_candidates" if self.early else "late_candidates"
        width = self.spec.get(phase, self.spec["candidates"])
        candidates = self.sample.sample(range(self.sizes[b]), width)
        records = []
        for i in candidates:
            state = self.by_origin[b].get(i)
            if state is None:
                cost, cue = -1, "unseen"
            elif self.early:
                linked = state not in self.credit and bool(self.credit.intersection(self.paths[state]))
                cost, cue = (-2, "link") if linked else (self.coasts[state], "counts")
            elif self.priority(state):
                cost, cue = self.coasts[state], "residual"
            else:
                cost, cue = self.coasts[state]*self.spec["gain"], "coast"
            records.append([i, cost, cue])
        self.most_recent = records
        pick, metric, tag = min(records, key=lambda x: x[1])
        return pick, "bridge" if self.early else tag, [width, metric]
