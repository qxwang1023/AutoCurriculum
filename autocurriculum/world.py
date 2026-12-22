"""Integer toy world. No search routines in the student-facing environment."""
from typing import NamedTuple

HORIZON = 24
CEILING = 40
ACTIONS = ((0,), (0, 1), (0, 1, 2))
State = tuple[int, int, int]


class Transition(NamedTuple):
    state: State
    reward: int
    outcome: str


def legal(fuel: int) -> tuple[int, ...]:
    if type(fuel) is not int or fuel < 0:
        raise ValueError("fuel must be a nonnegative integer")
    return ACTIONS[min(2, fuel)]


def step(state: State, action: int, left: int) -> Transition:
    """Take one step with 'left' ticks including this one. Clip height on impact."""
    h, v, f = state
    if type(h) is not int or type(v) is not int or type(left) is not int:
        raise ValueError("integer height, speed and tick count required")
    if not (1 <= h <= CEILING and left >= 1):
        raise ValueError("cannot step this state")
    if action not in legal(f) or type(action) is not int:
        raise ValueError("unaffordable or invalid thrust")
    f -= action
    v += action - 1
    h += v
    if h <= 0:
        if v >= -1:
            return Transition((0, v, f), 1, "soft")
        return Transition((0, v, f), -1, "crash")
    if h > CEILING:
        return Transition((h, v, f), -1, "escape")
    if left == 1:
        return Transition((h, v, f), -1, "timeout")
    return Transition((h, v, f), 0, "")


def rollout(policy, start: State, horizon: int = HORIZON) -> list[dict]:
    """Return a replay with states before and after each actual command."""
    state, trace = start, []
    for left in range(horizon, 0, -1):
        action = policy(state)
        nxt, reward, outcome = step(state, action, left)
        trace.append(dict(before=state, action=action, after=nxt, outcome=outcome, reward=reward))
        if outcome:
            return trace
        state = nxt
    raise ValueError("horizon must be positive")
