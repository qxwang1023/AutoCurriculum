"""Single-threaded equivalent student for large paired panels."""
from functools import lru_cache
from time import perf_counter

from ..feedback.classroom import Classroom
from ..feedback.learner import classifier
from ..training import epsilon, stream


# Immutable shared arithmetic only. No student values or lesson data are cached.
@lru_cache(maxsize=2)
def exploration(budget, start, end, fraction):
    params = dict(epsilon_start=start, epsilon_end=end, anneal_fraction=fraction)
    return tuple(epsilon(i, budget, params) for i in range(budget))


def train(cfg, pool, method, seed, shared, guard, *, tape=None):
    arm = cfg["arms"][method]
    params = cfg["student"]
    budget, stride = cfg["steps"], cfg["stride"]
    alpha, gamma = params["alpha"], params["gamma"]
    rates = exploration(budget, params["epsilon_start"], params["epsilon_end"], params["anneal_fraction"])
    random = stream(seed, "student")
    coin, exploratory = random.random, random.randrange
    sizes = tuple(map(len, pool))
    teacher = Classroom(cfg, arm, sizes, shared, tape)
    classify = classifier(arm["fuel"])
    rows = {}
    snapshots = [dict(step=0, label="regular", q=[])]
    decisions = [None]
    history = []
    cost = 0.
    tick = 0
    while tick < budget:
        if len(history) % 64 == 0:
            guard()
        start = perf_counter()
        decision = teacher.draw(tick)
        cost += perf_counter()-start
        b, i = decision[1:3]
        if type(b) is not int or type(i) is not int or not 0 <= b < 5 or not 0 <= i < sizes[b]:
            raise ValueError("invalid registered lesson")
        origin = pool[b][i]
        h, v, f = origin
        key = h, v, classify(h, v, f)
        mask, text, begin = 0, "", tick
        end = ""
        for offset in range(24):
            values = rows.get(key)
            if values is None:
                values = rows[key] = [0., 0., 0.]
            if coin() < rates[tick]:
                mask |= 1 << offset
                a = exploratory(3 if f >= 2 else f+1)
            else:
                a = 1 if f and values[1] > values[0] else 0
                if f > 1 and values[2] > values[a]:
                    a = 2
            text += "012"[a]
            v += a-1
            h += v
            f -= a
            tick += 1
            if h <= 0:
                end = "soft" if v >= -1 else "crash"
            elif h > 40:
                end = "escape"
            elif offset == 23:
                end = "timeout"
            if end:
                target = 1. if end == "soft" else -1.
            else:
                key = h, v, classify(h, v, f)
                successor = rows.get(key)
                if successor is None:
                    target = 0.
                elif f < 2:
                    target = gamma*max(successor[:f+1])
                else:
                    target = gamma*max(successor)
            values[a] += alpha*(target-values[a])
            if tick % stride == 0:
                state = [[*key, *data] for key, data in sorted(rows.items())]
                snapshots.append(dict(step=tick, label="regular", q=state))
                decisions.append(decision)
            if end or tick == budget:
                break
        history.append([b, i, text, end])
        if end and tape is None:
            start = perf_counter()
            teacher.observe(b, i, origin, text, mask, end == "soft", begin)
            cost += perf_counter()-start
    guard()
    result = dict(method=method, seed=seed, fuel=arm["fuel"], steps=tick, records=history,
                  decisions=decisions, snapshots=snapshots)
    return result, cost
