"""Time-limited, action-specific coverage of states actually encountered."""
from collections import deque


class Rule:
    def __init__(self, sizes, spec):
        self.keys = [{} for _ in sizes]
        self.indices = [[] for _ in sizes]
        self.count = {}
        self.history = deque()
        self.length = spec["length"]
        self.width = spec["candidates"]
        if self.length < 1 or self.width < 2:
            raise ValueError("invalid support horizon")

    def suggest(self, bucket, spent, budget, rng):
        while self.history and self.history[0][0] < spent-self.length:
            _, state, action = self.history.popleft()
            self.count[state][action] -= 1
        choices = self.indices[bucket]
        if len(choices) < self.width:
            return None, "recent", []

        def support(i):
            counts = self.count[self.keys[bucket][i]]
            return len(counts)/sum(1/(c+1) for c in counts)

        ix = min(rng.sample(choices, self.width), key=support)
        row = self.count[self.keys[bucket][ix]]
        return ix, "recent", [len(choices), list(row), self.width, self.length]

    def observe(self, bucket, index, origin, actions, explored, won, start, budget):
        h,v,f = origin
        for j, ch in enumerate(actions):
            state = (h,v,f if f < 3 else 3 if f < 6 else 4)
            if not j and index not in self.keys[bucket]:
                self.keys[bucket][index] = state
                self.indices[bucket].append(index)
            if state not in self.count:
                self.count[state] = [0]*(min(f,2)+1)
            a = int(ch)
            self.count[state][a] += 1
            self.history.append((start+j,state,a))
            f -= a
            v += a-1
            h += v
