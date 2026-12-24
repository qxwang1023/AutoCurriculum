"""Apply previously saved maximizing sets. No training code or new exploration."""
from ..evaluation import score
from ..multi.failure import diagnose_path
from ..precision.policies import Frozen, STEPS, unpack

from .decoding import row_function


def evaluate(row, fuel, groups, guard, shift=None):
    key = row_function(fuel)
    curve, errors, traces = [], [], []
    for tick, frame in zip(STEPS, unpack(row["policy"]), strict=True):
        guard()
        policy = Frozen(key, frame)
        paths = [] if shift is not None or tick == STEPS[-1] else None
        curve.append(dict(step=tick, bits=score(policy, groups, traces=paths)))
        if shift is not None:
            traces.append(paths[4])  # preserve all B5 replays during the only evaluation pass
    for b, flags in enumerate(curve[-1]["bits"]):
        for i, flag in enumerate(flags):
            if flag == "1":
                continue
            path = paths[b][i]
            event = diagnose_path(groups[b][i], path)
            first = event["first_irreversible"]
            step = event["trace"][first-1]
            state = step["before"]
            mask = policy.mask(state)
            kind = "unvisited" if mask == 0 else "strict" if mask.bit_count() == 1 else "tie"
            if step["thrust"] != policy.greedy(state) or step["thrust"] in step["feasible"]:
                raise ValueError("irreversible action disagrees with policy")
            errors.append(dict(b=b, i=i, first=first, path=path, state=list(state), mask=mask,
                               action=step["thrust"], possible=step["feasible"], kind=kind))
    return dict(method=row["method"], seed=row["seed"], curve=curve, errors=errors, b5=traces,
                shift=score(policy, shift) if shift is not None else None)
