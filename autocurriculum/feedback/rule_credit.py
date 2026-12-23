"""Action coverage with an explicit terminal-outcome credit ablation."""


class Rule:
    def __init__(self, sizes, spec):
        self.starts = [{} for _ in sizes]
        self.counts = {}
        self.width = spec["candidates"]
        self.bonus = spec["bonus"]

    def suggest(self, bucket, spent, budget, rng):
        known = self.starts[bucket]
        if len(known) < self.width:
            return None, "credit", []

        def value(task):
            row = self.counts[known[task]]
            return len(row)/sum(1/(n+1) for n in row)

        task = min(rng.sample(list(known), self.width), key=value)
        return task, "credit", [len(known), list(self.counts[known[task]]), self.width, self.bonus]

    def observe(self, bucket, index, origin, actions, explored, won, start, budget):
        h,v,f = origin
        for j, command in enumerate(actions):
            key = h,v,f if f < 3 else 3 if f < 6 else 4
            if j == 0:
                self.starts[bucket][index] = key
            if key not in self.counts:
                self.counts[key] = [0]*(min(2,f)+1)
            a = int(command)
            self.counts[key][a] += 1 + int(won == self.bonus)
            f -= a
            v += a-1
            h += v
