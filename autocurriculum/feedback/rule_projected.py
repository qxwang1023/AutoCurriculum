"""Optional implementation of 106 keeping only coast counts after early review.

This rule is for new classrooms. The registered studies still use rule_bridge.
A key is associated with a candidate ID only through completed lessons.
"""
from .rule_bridge import Rule as Bridge


class Rule:
    def __init__(self, sizes, spec):
        self.bridge = Bridge(sizes, spec)
        if self.bridge.kind != "next" or self.bridge.late != "coast":
            raise ValueError("projection requires next followed by coast")
        self.until = self.bridge.early
        self.group = self.bridge.group
        self.width = self.bridge.width

    def _project(self):
        # One mutable cell per state row, shared across buckets, IDs and visits
        # from intermediate states. An unseen ID stays unknown even at a known row.
        self.rows = {key: [counts[0]] for key, counts in self.bridge.visits.items()}
        self.starts = [[self.rows.get(key) for key in bucket] for bucket in self.bridge.origin]
        self.bridge = None

    def suggest(self, bucket, spent, budget, rng):
        if spent < self.until:
            if self.bridge is None:
                raise ValueError("cannot rewind projected feedback")
            return self.bridge.suggest(bucket, spent, budget, rng)
        if self.bridge is not None:
            self._project()
        starts = self.starts[bucket]
        menu = rng.sample(range(len(starts)), self.width)
        # Sampling the whole menu is necessary even if its first ID is unseen.
        best = value = None
        for index in menu:
            cell = starts[index]
            if cell is None:
                best, value = index, -1
                break
            if value is None or cell[0] < value:
                best, value = index, cell[0]
        return best, "coast", [self.width, value]

    def observe(self, bucket, index, origin, actions, explored, won, start, budget):
        if start < self.until:
            if self.bridge is None:
                raise ValueError("cannot rewind projected feedback")
            self.bridge.observe(bucket, index, origin, actions, explored, won, start, budget)
            return
        if self.bridge is not None:
            self._project()
        h, v, fuel = origin
        rows, group = self.rows, self.group
        ids = self.starts[bucket]
        first = ids[index]
        if first is None:
            first = ids[index] = rows.setdefault((h, v, group(h, v, fuel)), [0])
        # The row at launch is already known. Later thrusts move the state,
        # but only later coasts need to look up an intermediate counter.
        for offset, digit in enumerate(actions):
            if digit == "0":
                if offset == 0:
                    first[0] += 1
                else:
                    key = h, v, group(h, v, fuel)
                    cell = rows.get(key)
                    if cell is None:
                        rows[key] = [1]
                    else:
                        cell[0] += 1
                v -= 1
            elif digit == "1":
                fuel -= 1
            elif digit == "2":
                fuel -= 2
                v += 1
            else:
                raise ValueError("invalid thrust")
            h += v
