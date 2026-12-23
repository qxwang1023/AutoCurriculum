"""Switch from total state coverage to per-action coverage at a step boundary."""


class Rule:
    def __init__(self, sizes, spec):
        self.seen = [{} for _ in sizes]
        self.rows = {}
        self.first = spec["first_steps"]
        self.width = spec["candidates"]

    def observe(self, bucket, index, origin, actions, explored, won, start, budget):
        h, v, f = origin
        for offset, action in enumerate(actions):
            key = (h, v, f if f < 3 else 3 if f < 6 else 4)
            if not offset:
                self.seen[bucket][index] = key
            if key not in self.rows:
                self.rows[key] = [0]*(min(2,f)+1)
            a = int(action)
            self.rows[key][a] += 1
            f -= a
            v += a-1
            h += v

    def suggest(self, bucket, spent, budget, rng):
        known = self.seen[bucket]
        if len(known) < self.width:
            return None, "phase", []
        early = spent < self.first

        def score(i):
            counts = self.rows[known[i]]
            if early:
                return sum(counts)
            return len(counts)/sum(1/(n+1) for n in counts)

        index = min(rng.sample(list(known), self.width), key=score)
        hits = self.rows[known[index]]
        data = sum(hits) if early else list(hits)
        return index, "support" if early else "actions", [len(known), data, self.width]
