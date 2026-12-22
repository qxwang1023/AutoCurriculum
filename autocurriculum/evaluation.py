"""Pure offline scoring. Every evaluation consumes zero training steps."""
from .student import Student
from .world import HORIZON, step


def landing(policy, state, commands=None):
    for left in range(HORIZON, 0, -1):
        action = policy(state)
        if commands is not None:
            commands.append(str(action))
        nxt, _, outcome = step(state, action, left)
        if outcome:
            return outcome
        state = nxt
    raise AssertionError("missing timeout")


def score(model, groups, *, traces=None):
    # Each position refers to the sorted start-state list for this bucket.
    out = []
    for group in groups:
        bits, text = [], []
        for state in group:
            commands = [] if traces is not None else None
            outcome = landing(model.greedy, state, commands)
            bits.append("1" if outcome == "soft" else "0")
            if traces is not None:
                text.append("".join(commands))
        if traces is not None:
            traces.append(text)
        out.append("".join(bits))
    return out


def evaluate(raw, groups, *, guard=None, last_only=False, record_end=False):
    rows = []
    chosen = raw["snapshots"][-1:] if last_only else raw["snapshots"]
    for frame in chosen:
        if guard:
            guard()
        traces = [] if record_end and frame is chosen[-1] else None
        results = score(Student.restore(frame["q"], raw.get("encoding", "width3")), groups, traces=traces)
        rows.append(dict(step=frame["step"], label=frame["label"], bits=results))
        if traces is not None:
            rows[-1]["traces"] = traces
    return rows


def rates(row):
    return [bits.count("1") / len(bits) for bits in row["bits"]]
