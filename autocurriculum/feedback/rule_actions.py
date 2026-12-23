"""Balance effective support across legal thrusts in actual training logs."""
from .rule_support import Rule as Support


class Rule(Support):
    def observe(self, bucket, index, origin, actions, explored, won, start, budget):
        h, v, f = origin
        if index not in self.starts[bucket]:
            self.starts[bucket][index] = self.key(h, v, f)
            self.ids[bucket].append(index)
        for ch in actions:
            key = self.key(h, v, f)
            if key not in self.visits:
                self.visits[key] = [0] * (min(f, 2)+1)
            a = int(ch)
            self.visits[key][a] += 1
            f -= a
            v += a-1
            h += v

    def suggest(self, bucket, spent, budget, rng):
        known = self.ids[bucket]
        if len(known) < self.width:
            return None, "actions", []
        entries = self.starts[bucket]
        def support(i):
            counts = self.visits[entries[i]]
            return len(counts)/sum(1/(c+1) for c in counts)
        ix = min(rng.sample(known, self.width), key=support)
        return ix, "actions", [len(known), list(self.visits[entries[ix]]), self.width]
