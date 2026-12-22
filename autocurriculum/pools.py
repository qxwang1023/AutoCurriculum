"""Data generation only. The solver returns a scalar cost, never a policy."""
from functools import lru_cache
from itertools import product
from random import Random

from .world import CEILING, HORIZON

INF = 10**6
SPLIT_SEED = 36209
SPLITS = ("train", "dev", "sealed")


@lru_cache(maxsize=None)
def minimum_fuel(h: int, v: int, left: int = HORIZON) -> int:
    if left <= 0 or h > CEILING or h < 1:
        return INF
    best = INF
    for a in (0, 1, 2):
        speed = v + a - 1
        height = h + speed
        if height <= 0:
            cost = a if speed >= -1 else INF
        elif height <= CEILING:
            cost = a + minimum_fuel(height, speed, left - 1)
        else:
            cost = INF
        best = min(best, cost)
    return best


def enumerate_pool():
    for h, v in product(range(1, 17), range(-4, 2)):
        need = minimum_fuel(h, v)
        for fuel in range(need, 25):
            yield (h, v, fuel), need


def bucket(state, need):
    slack = state[2] - need
    return sum(slack < cut for cut in (14, 9, 5, 2))


def build(seed=SPLIT_SEED):
    rng = Random(seed)
    groups = [[] for _ in range(5)]
    for state, need in enumerate_pool():
        groups[bucket(state, need)].append(state)
    pools = {key: [] for key in SPLITS}
    for group in groups:
        rng.shuffle(group)
        n = len(group) // 5
        for name, subset in zip(SPLITS, (group[2*n:], group[n:2*n], group[:n])):
            pools[name].append(sorted(subset))
    return pools


def height_shift():
    """Unseen heights only, with identical physics, fuel and launch velocities."""
    groups = [[] for _ in range(5)]
    for h, v in product(range(17, 21), range(-4, 2)):
        need = minimum_fuel(h, v)
        for f in range(need, 25):
            state = (h, v, f)
            groups[bucket(state, need)].append(state)
    return groups
