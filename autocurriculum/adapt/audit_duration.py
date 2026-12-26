"""Reconstruct the late choice from previously finished transitions in reverse."""
from .audit_residual import Reviewer as Residual


class Reviewer(Residual):
    def __init__(self, cfg, job, sizes, tape):
        super().__init__(cfg, job, sizes, tape)
        self.timings = {}

    def finish(self, b, i, won):
        super().finish(b, i, won)
        if won:
            for steps, (state, action, _) in enumerate(reversed(self.visited), 1):
                wins = self.timings.setdefault(state, {})
                if action not in wins or steps < wins[action]:
                    wins[action] = steps

    def promoted(self, state):
        if state not in self.timings:
            return False
        lengths = self.timings[state]
        row = self.fits[state]
        move = max(range(len(row)), key=row.__getitem__)
        mode = self.spec["scope"]
        if mode == "reverse":
            return move in lengths and lengths[move] == min(lengths.values())
        if mode == "seen" and move not in lengths:
            return False
        for alt, cost in lengths.items():
            if (mode == "coast" and alt != 0) or (mode == "excess" and alt >= move):
                continue
            if move not in lengths or lengths[move] > cost:
                return True
        return False

    def review(self, tick, b):
        if self.early:
            return super().review(tick, b)
        width = self.spec.get("late_candidates", self.spec["candidates"])
        options = []
        for index in self.sample.sample(range(self.sizes[b]), width):
            row = self.by_origin[b].get(index)
            if row is None:
                options.append([index, -1, "unseen"])
                continue
            burn = self.priority(row)
            value = self.coasts[row]
            if not burn:
                value *= self.spec["gain"]
            if self.promoted(row):
                cue = "duration"
            else:
                value *= self.spec["extra"]
                cue = "residual" if burn else "coast"
            options.append([index, value, cue])
        self.most_recent = options
        index, amount, reason = min(options, key=lambda r: r[1])
        return index, reason, [width, amount]
