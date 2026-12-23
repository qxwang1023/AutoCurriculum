"""Practice observed launch bins with the least accumulated training support."""


class Rule:
    def __init__(self, sizes, spec):
        self.starts = [{} for _ in sizes]
        self.ids = [[] for _ in sizes]
        self.visits = {}
        self.width = spec["candidates"]
        self.within = spec["intermediate"]

    @staticmethod
    def key(h, v, f):
        return h, v, f if f < 3 else 3 if f < 6 else 4

    def suggest(self, bucket, spent, budget, rng):
        known = self.ids[bucket]
        if len(known) < self.width:
            return None, "support", []
        choices = rng.sample(known, self.width)
        counts = self.visits
        entries = self.starts[bucket]
        ix = min(choices, key=lambda i: counts[entries[i]])
        return ix, "support", [len(known), counts[entries[ix]], self.width]

    def observe(self, bucket, index, origin, actions, explored, won, start, budget):
        h,v,f = origin
        if index not in self.starts[bucket]:
            self.starts[bucket][index] = self.key(h,v,f)
            self.ids[bucket].append(index)
        for ch in actions:
            key = self.key(h,v,f)
            self.visits[key] = self.visits.get(key,0)+1
            if not self.within:
                break
            a = int(ch)
            f -= a
            v += a-1
            h += v
