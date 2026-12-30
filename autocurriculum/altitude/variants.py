"""Post-index experiments with fixed tables. No minimum-fuel queries in this module."""

from ..orders.extension import MultiFlight, transition
from ..orders.flight import ORDERS, TABLES
from ..replication.enrollment import require
from ..world import HORIZON, legal

# Row = empty priority, column = tie priority. Both remain fixed during a flight.
FULL = (1 << 36) - 1
ROWS = tuple(63 << (6*i) for i in range(6))
COLS = tuple(sum(1 << (6*i+j) for i in range(6)) for j in range(6))


def diagonal(bits):
    return sum(((bits >> (7*i)) & 1) << i for i in range(6))


def partitions(fuel, mask):
    branches = [0, 0, 0]
    for i, empty in enumerate(ORDERS):
        for j, tie in enumerate(ORDERS):
            move = TABLES["both", tie if mask else empty][fuel][mask]
            require(move is not None and move <= fuel, "invalid priority pair")
            branches[move] |= 1 << (6*i+j)
    require(sum(branches) == FULL, "missing priority pair")
    return tuple((a, block) for a, block in enumerate(branches) if block)


BRANCHES = tuple(tuple(partitions(f, mask) for mask in range(2 << f)) for f in range(3))


class Variants:
    """Per-student memoization. No numerical result is shared between students or frames."""

    def __init__(self, policy, guard):
        self.policy = policy
        self.guard = guard
        self.fixed_cache = {}
        self.adaptive_cache = {}
        self.suffix = MultiFlight(policy)
        self.attempts = 0
        self.resumptions = 0

    def fixed(self, state, left=HORIZON, active=FULL):
        """Share only identical prefixes and suffixes at the same state, time and priority pair."""
        key = (state, left)
        covered, good = self.fixed_cache.get(key, (0, 0))
        missing = active & ~covered
        if missing:
            mask = self.policy.mask(state)
            for a, rules in BRANCHES[min(state[2], 2)][mask]:
                part = missing & rules
                if not part:
                    continue
                after, end = transition(state, a, left)
                if not end:
                    good |= self.fixed(after, left-1, part)
                elif end == "soft":
                    good |= part
            self.fixed_cache[key] = covered | missing, good
        return active & good

    def adaptive(self, state, left=HORIZON):
        """Quantify over all legal row choices. Return (universal, existential) only."""
        key = (state, left)
        seen = self.adaptive_cache.get(key)
        if seen is not None:
            return seen
        if len(self.adaptive_cache) % 4096 == 0:
            self.guard()
        mask = self.policy.mask(state)
        can, must = False, True
        for a in legal(state[2]):
            if mask and not (mask & 1 << a):
                continue
            after, end = transition(state, a, left)
            if end:
                low = high = end == "soft"
            else:
                low, high = self.adaptive(after, left-1)
            must &= low
            can |= high
            if can and not must:
                break
        require(can or not must, "no legal policy continuation")
        self.adaptive_cache[key] = (must, can)
        return must, can

    def replace(self, event, priority):
        """Try every affordable different thrust at one observed loss, then return to the policy.

        The caller supplies the loss location after the actual flight. Legal alternatives
        are enumerated without filtering for feasibility or changing future decisions.
        Return successful replacement thrusts as a three-bit set.
        """
        require(0 <= priority < 6 and 1 <= event.tick <= HORIZON, "unknown replacement")
        left = HORIZON + 1 - event.tick
        require(self.policy.mask(event.state) == event.mask and
                TABLES["both", ORDERS[priority]][min(event.state[2], 2)][event.mask] == event.thrust,
                "not an original decision")
        successful = 0
        for a in legal(event.state[2]):
            if a == event.thrust:
                continue
            self.attempts += 1
            after, end = transition(event.state, a, left)
            if end:
                landed = end == "soft"
            else:
                self.resumptions += 1
                landed = self.suffix.land(after, left-1, 1 << priority)
            if landed:
                successful |= 1 << a
        return successful
