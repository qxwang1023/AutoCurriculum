"""Evaluate all distinct 031 assignments on the same physical launch."""
from array import array

from ..orders.extension import transition
from ..orders.flight import ORDERS, RULES, SCOPES, TABLES
from ..orders.inputs import Unknown
from ..world import HORIZON

ALL = (1 << len(RULES)) - 1
SIX = (1 << len(ORDERS)) - 1
# Each 012 lane is the same flight. The next 15 lanes follow RULES in 031.
LANES = {scope: (0, *(RULES.index((scope, order)) for order in ORDERS[1:]))
         for scope in SCOPES}
FULL = {s: sum(1 << j for j in lanes) for s, lanes in LANES.items()}


def six(word, scope="both"):
    """Project a 16-bit success word onto six fixed whole-flight orders."""
    if type(word) is not int or not 0 <= word <= ALL or scope not in LANES:
        raise Unknown("unknown outcome word or scope")
    return (word & 1) | ((word >> (LANES[scope][1] - 1)) & (SIX - 1))


def groups(fuel, mask):
    """Partition the active orders by the action taken at this node."""
    choices = [0, 0, 0]
    for bit, rule in enumerate(RULES):
        action = TABLES[rule][fuel][mask]
        if action is None or action > fuel:
            raise Unknown("unauthorized action in decision table")
        choices[action] |= 1 << bit
    return tuple((a, flags) for a, flags in enumerate(choices) if flags)


GROUPS = tuple(tuple(groups(f, m) for m in range(2 << f)) for f in range(3))


class Frame:
    """Share a path only while its actions coincide. Never cache across policies."""

    def __init__(self, policy):
        self.policy = policy
        self.memo = {}

    def _land(self, state, left, active):
        address = state, left
        seen, success = self.memo.get(address, (0, 0))
        pending = active & ~seen
        if pending:
            mask = self.policy.mask(state)
            for move, flags in GROUPS[min(state[2], 2)][mask]:
                branch = pending & flags
                if not branch:
                    continue
                after, end = transition(state, move, left)
                if end == "soft":
                    success |= branch
                elif not end:
                    success |= self._land(after, left - 1, branch)
            self.memo[address] = seen | pending, success
        return active & success

    def land(self, start):
        return self._land(start, HORIZON, ALL)

    def evaluate(self, starts):
        return array("H", map(self.land, starts))
