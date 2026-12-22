"""A single shared Q table per student. No task labels or oracle information."""
from .world import legal

ZERO = (0.0, 0.0, 0.0)


def encode(state):
    h, v, f = state
    return h, v, min(6, f // 3)


def argmax(row, actions):
    # Greedy ties conserve fuel, including at unseen states.
    best = 0
    for a in actions:
        if row[a] > row[best]:
            best = a
    return best


class Student:
    def __init__(self, alpha=0.18, gamma=0.97):
        self.q = {}
        self.alpha = alpha
        self.gamma = gamma

    def greedy(self, state):
        return argmax(self.q.get(encode(state), ZERO), legal(state[2]))

    def snapshot(self):
        """Lossless JSON rows. Reading a greedy policy never creates Q entries."""
        return [[*key, *row] for key, row in sorted(self.q.items())]

    @classmethod
    def restore(cls, rows):
        obj = cls()
        obj.q = {tuple(row[:3]): list(row[3:]) for row in rows}
        return obj

    def act(self, state, epsilon, rng):
        if rng.random() < epsilon:
            return rng.choice(legal(state[2]))
        return self.greedy(state)

    def update(self, state, action, reward, nxt, terminal):
        target = float(reward)
        if not terminal:
            row = self.q.get(encode(nxt), ZERO)
            target += self.gamma * row[argmax(row, legal(nxt[2]))]
        key = encode(state)
        if key not in self.q:
            self.q[key] = [0.0, 0.0, 0.0]
        row = self.q[key]
        row[action] += self.alpha * (target - row[action])
