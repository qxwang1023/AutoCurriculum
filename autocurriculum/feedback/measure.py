"""Offline greedy outcomes and retrospective error classification only."""
from fractions import Fraction

from ..evaluation import score
from ..multi.failure import diagnose_path
from ..world import legal
from .learner import Learner

KINDS = ("strict", "tie", "unvisited")


def mistake(model, start, commands):
    event = diagnose_path(start, commands)
    first = event["first_irreversible"]
    if first is None:
        raise ValueError("no irreversible action on a miss")
    tick = event["trace"][first-1]
    state = tick["before"]
    key = model.key(state)
    row = model.q.get(key)
    if row is None:
        kind = "unvisited"
    else:
        values = [row[i] for i in legal(state[2])]
        kind = "strict" if values.count(max(values)) == 1 else "tie"
    if model.greedy(state) != tick["thrust"]:
        raise ValueError("recorded move disagrees with final learner")
    return dict(first=first, kind=kind, state=state, group=key[2], row=row,
                action=tick["thrust"], possible=tick["feasible"])


def evaluate(cfg, raw, groups, guard, *, shift=None, keep=False):
    curve, errors = [], []
    for frame in raw["snapshots"]:
        guard()
        last = frame["step"] == cfg["steps"]
        model = Learner(cfg["student"], raw["fuel"], frame["q"])
        paths = [] if last or keep else None
        bits = score(model, groups, traces=paths)
        row = dict(step=frame["step"], bits=bits)
        if paths is not None:
            row["paths"] = paths
        curve.append(row)
        if last:
            for b, flags in enumerate(bits):
                for i, flag in enumerate(flags):
                    if flag == "0":
                        entry = mistake(model, groups[b][i], paths[b][i])
                        errors.append(dict(b=b, i=i, **entry))
    if [r["step"] for r in curve] != list(range(0, cfg["steps"]+1, cfg["stride"])):
        raise ValueError("wrong checkpoint schedule")
    return dict(curve=curve, errors=errors, shift=score(model, shift) if shift else None)


def exact(measurement):
    """Compute signs before any floating point conversion."""
    curve = measurement["curve"]
    macro = [sum(Fraction(bits.count("1"), len(bits)) for bits in row["bits"])/5
             for row in curve]
    total = sum(macro) - (macro[0]+macro[-1])/2
    last = curve[-1]["bits"]
    result = dict(auc=total/(len(curve)-1), end=macro[-1])
    for kind in KINDS:
        result[kind] = sum(Fraction(1, 5*len(last[e["b"]])) for e in measurement["errors"]
                           if e["kind"] == kind)
    if sum(result[k] for k in KINDS) + result["end"] != 1:
        raise ValueError("failure classification does not balance")
    return result
