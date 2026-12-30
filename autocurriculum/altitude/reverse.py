"""Independent reachability by breadth-first search on exact physical states.

A soft contact can only arrive at (0, -1, fuel) from height 1. With a
fixed thrust each edge has a unique predecessor, including the fuel on
that edge. All later states of legal flights have at most their initial
fuel. There is no need to truncate velocities or use a learned table.
"""

from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class Reverse:
    """Lengths of the shortest successful completions, overall and by action."""

    distance: Mapping[tuple[int, int, int], int]
    lengths: Mapping[tuple[int, int, int], tuple[int, int, int]]

    def mask(self, state, left):
        """Set bit a if a successful suffix fits after choosing thrust a now."""
        if type(left) is not int or not 1 <= left <= 24:
            raise ValueError("remaining ticks outside horizon")
        widths = self.lengths.get(state)
        if not widths:
            return 0
        a, b, c = widths
        return int(a <= left) | ((b <= left) << 1) | ((c <= left) << 2)


def search(guard):
    """Explore all soft terminals for fuel 0 through 24, reversing up to 24 steps."""
    queue = deque((0, -1, f) for f in range(25))
    cost = dict.fromkeys(queue, 0)
    lengths = {}
    visits = 0
    while queue:
        end = queue.popleft()
        visits += 1
        if visits % 512 == 1:
            guard()
        ticks = cost[end] + 1
        y, w, remaining = end
        height = y - w
        if ticks > 24 or not 1 <= height <= 40:
            continue
        for thrust in range(min(3, 25 - remaining)):
            start = (height, w + 1 - thrust, remaining + thrust)
            if start not in cost:
                cost[start] = ticks
                queue.append(start)
                lengths[start] = [25, 25, 25]
            # A fixed predecessor and thrust determine the successor uniquely.
            if lengths[start][thrust] != 25:
                raise ValueError("multiple successors of a deterministic action")
            lengths[start][thrust] = ticks
    guard()
    return Reverse(MappingProxyType(cost), MappingProxyType({s: tuple(v) for s, v in lengths.items()}))


def groups(graph, first, last):
    """Reconstruct launch lists using only exact-state search and the slack bands."""
    bins = [[] for _ in range(5)]
    for h in range(first, last + 1):
        for v in range(-4, 2):
            feasible = [f for f in range(25) if (h, v, f) in graph.distance]
            if not feasible:
                continue
            need = feasible[0]
            if feasible != list(range(need, 25)):
                raise ValueError("non-monotone feasibility in fuel")
            for f in feasible:
                x = f - need
                bucket = 0 if x >= 14 else 1 if x >= 9 else 2 if x >= 5 else 3 if x >= 2 else 4
                bins[bucket].append((h, v, f))
    return tuple(map(tuple, bins))
