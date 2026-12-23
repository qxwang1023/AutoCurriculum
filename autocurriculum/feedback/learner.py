"""Tabular Q-learning. Only the mapping from visible fuel to a bin may vary."""
from bisect import bisect_right
from importlib import import_module
import re

from ..student import ZERO, argmax
from ..world import legal

PARTIAL = {"kind": "bands", "cuts": [1, 2, 3, 6, 9]}


def module_name(prefix, name):
    if not isinstance(name, str) or not re.fullmatch("[a-z][a-z0-9_]{0,30}", name):
        raise ValueError("invalid module name")
    return prefix + "_" + name


def classifier(spec):
    if spec["kind"] != "bands":
        module = module_name("fuel", spec["kind"])
        return import_module("." + module, __package__).make(spec)
    cuts = tuple(spec["cuts"])
    if (cuts[:2] != (1, 2) or sorted(set(cuts)) != list(cuts)
            or any(type(c) is not int or c > 24 for c in cuts)):
        raise ValueError("fuel cuts must be distinct and preserve legal actions")

    def group(h, v, f):
        return bisect_right(cuts, f)
    return group


class Learner:
    def __init__(self, params, fuel, rows=()):
        self.group = classifier(fuel)
        self.q = {tuple(r[:3]): list(r[3:]) for r in rows}
        self.alpha = params["alpha"]
        self.gamma = params["gamma"]

    def key(self, state):
        h, v, f = state
        return h, v, self.group(h, v, f)

    def greedy(self, state):
        row = self.q.get(self.key(state), ZERO)
        return argmax(row, legal(state[2]))

    def update(self, state, action, reward, nxt, terminal):
        target = float(reward)
        if not terminal:
            row = self.q.get(self.key(nxt), ZERO)
            target += self.gamma * row[argmax(row, legal(nxt[2]))]
        key = self.key(state)
        row = self.q.get(key)
        if row is None:
            self.q[key] = row = [0., 0., 0.]
        row[action] += self.alpha * (target - row[action])

    def snapshot(self):
        return [[*k, *self.q[k]] for k in sorted(self.q)]
