"""Keep failed starts in the review set until there is clean evidence of recovery."""


class Rule:
    def __init__(self, sizes, spec):
        self.pending = [dict() for _ in sizes]
        self.keep = spec.get("memory", 40000)
        self.allow = spec.get("explore", 0)

    def suggest(self, bucket, spent, budget, rng):
        tasks = self.pending[bucket]
        while tasks and spent - next(iter(tasks.values())) > self.keep:
            del tasks[next(iter(tasks))]
        if not tasks:
            return None, "backlog", []
        ix = rng.choice(tuple(tasks))
        return ix, "backlog", [len(tasks), spent-tasks[ix]]

    def observe(self, bucket, index, origin, actions, explored, won, start, budget):
        tasks = self.pending[bucket]
        if not explored or (not won and explored.bit_count() <= self.allow):
            tasks.pop(index, None)
            if not won:
                tasks[index] = start
