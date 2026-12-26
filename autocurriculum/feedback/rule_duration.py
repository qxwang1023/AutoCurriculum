"""Give a lesson another chance when logged flight lengths and estimates disagree."""
from .rule_residual import Rule as Residual


class Rule(Residual):
    """Use only earlier *completed* flights. No policy query, lookahead or return label."""

    def __init__(self, sizes, spec):
        super().__init__(sizes, spec)
        self.extra = spec["extra"]
        self.scope = spec["scope"]
        if (spec["condition"] != "burn" or type(self.extra) is not int or not 1 <= self.extra <= 32
                or self.scope not in ("any", "coast", "seen", "excess", "reverse")):
            raise ValueError("invalid suffix priority")
        self.fast = {}

    def observe(self, bucket, index, origin, actions, explored, won, start, budget):
        super().observe(bucket, index, origin, actions, explored, won, start, budget)
        if not won:
            return
        h, v, f = origin
        for j, char in enumerate(actions):
            key = h, v, self.group(h, v, f)
            a = int(char)
            lengths = self.fast.get(key)
            if lengths is None:
                lengths = self.fast[key] = [25]*min(3, f+1)
            lengths[a] = min(lengths[a], len(actions)-j)
            v += a-1
            h += v
            f -= a

    def conflict(self, key):
        record = self.fast.get(key)
        if record is None:
            return False
        values = self.values[key]
        best = values.index(max(values))
        if self.scope == "coast":
            return record[0] < record[best]
        if self.scope == "seen" and record[best] > 24:
            return False
        if self.scope == "excess":
            return min(record[:best], default=25) < record[best]
        if self.scope == "reverse":
            return min(record) == record[best]
        return min(record) < record[best]

    def suggest(self, bucket, spent, budget, rng):
        if spent < self.early:
            return super().suggest(bucket, spent, budget, rng)
        starts = self.origin[bucket]
        menu = rng.sample(range(len(starts)), self.late_width)

        def cost(i):
            key = starts[i]
            if key is None:
                return -1
            weight = 1 if self.prefer(key) else self.gain
            if not self.conflict(key):
                weight *= self.extra
            return self.visits[key][0]*weight

        selected = min(menu, key=cost)
        key = starts[selected]
        if key is None:
            cue = "unseen"
        elif self.conflict(key):
            cue = "duration"
        else:
            cue = "residual" if self.prefer(key) else "coast"
        return selected, cue, [self.late_width, cost(selected)]
