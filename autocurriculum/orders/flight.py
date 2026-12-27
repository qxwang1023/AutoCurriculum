"""Apply one common priority list to a whole flight. No solver access here."""
from dataclasses import dataclass
from itertools import permutations

from ..world import HORIZON, legal, step
from .inputs import Unknown, valid_mask

ORDERS = tuple("".join(p) for p in permutations("012"))
SCOPES = ("empty", "tie", "both")
DEFAULT = "012"


def kind(mask):
    if type(mask) is not int or not 0 <= mask <= 7:
        raise Unknown("invalid decision mask")
    if not mask:
        return "empty"
    return "tie" if mask & (mask - 1) else "strict"


def eligible(mask, fuel):
    """A missing row and a stored all-way tie remain distinct evidence."""
    allowed = legal(fuel)
    if type(mask) is not int or (mask and not valid_mask(mask, fuel)):
        raise Unknown("illegal maximizers")
    return tuple(a for a in allowed if not mask or mask & (1 << a))


def choose(mask, fuel, order, scope):
    if order not in ORDERS or scope not in SCOPES:
        raise ValueError("unknown action order or scope")
    actions = eligible(mask, fuel)
    if scope != "both" and kind(mask) != scope:
        return actions[0]
    return next(int(x) for x in order if int(x) in actions)


def table(order, scope):
    return tuple(tuple(choose(m, f, order, scope) if m < (2 << f) else None
                       for m in range(8)) for f in range(3))


# Checked policies alone may use these lookup tables. Invalid cells stay invalid.
TABLES = {(scope, order): table(order, scope) for scope in SCOPES for order in ORDERS}
BASE = TABLES["both", DEFAULT]
# All three 012 conditions are identical by definition.
RULES = (("both", DEFAULT),) + tuple((scope, order) for scope in SCOPES for order in ORDERS[1:])


@dataclass(frozen=True, slots=True)
class Flight:
    start: tuple
    masks: bytes
    actions: bytes
    finish: tuple
    outcome: str

    @property
    def landed(self):
        return self.outcome == "soft"

    @property
    def strict(self):
        return all(m in (1, 2, 4) for m in self.masks)

    def positions(self):
        state = self.start
        for j, (mask, a) in enumerate(zip(self.masks, self.actions, strict=True)):
            yield j + 1, state, mask, a
            state, _, end = step(state, a, HORIZON - j)
            if end and j + 1 != len(self.actions):
                raise ValueError("continuation past terminal event")
        if not self.actions or not end or end != self.outcome or self.finish != state:
            raise ValueError("incorrect recorded terminal event")


def fly(policy, start, decisions=BASE, *, once=None):
    """Query each reached state. 'once' is one eligible override on a 1-based tick."""
    state = start
    actions, masks = bytearray(), bytearray()
    used = False
    for tick in range(1, HORIZON + 1):
        mask = policy.mask(state)
        fuel = state[2]
        a = decisions[min(2, fuel)][mask]
        if a is None:
            raise Unknown("illegal action table cell")
        if once is not None and tick == once[0]:
            if type(once[1]) is not int or once[1] not in eligible(mask, fuel):
                raise ValueError("impossible one-decision override")
            a = once[1]
            used = True
        actions.append(a)
        masks.append(mask)
        state, _, outcome = step(state, a, HORIZON + 1 - tick)
        if outcome:
            if once is not None and not used:
                raise ValueError("requested tick was never reached")
            return Flight(start, bytes(masks), bytes(actions), state, outcome)
    raise RuntimeError("flight did not terminate")


def launch_control(policy, start):
    """The SC local control changes no ties or later decisions."""
    if start != (15, -4, 8):
        raise ValueError("one-step control restricted to the designated launch")
    return fly(policy, start, once=(1, 1) if policy.mask(start) == 0 else None)
