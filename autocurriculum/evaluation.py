"""Pure offline scoring. Every evaluation consumes zero training steps."""
from .student import Student
from .world import HORIZON, step


def landing(policy, state):
    for left in range(HORIZON, 0, -1):
        nxt, _, outcome = step(state, policy(state), left)
        if outcome:
            return outcome
        state = nxt
    raise AssertionError("missing timeout")


def score(model, groups):
    # Each position refers to the sorted start-state list for this bucket.
    return ["".join("1" if landing(model.greedy, s) == "soft" else "0" for s in group)
            for group in groups]


def evaluate(raw, groups, *, guard=None, last_only=False):
    rows = []
    chosen = raw["snapshots"][-1:] if last_only else raw["snapshots"]
    for frame in chosen:
        if guard:
            guard()
        results = score(Student.restore(frame["q"]), groups)
        rows.append(dict(step=frame["step"], label=frame["label"], bits=results))
    return rows


def rates(row):
    return [bits.count("1") / len(bits) for bits in row["bits"]]
