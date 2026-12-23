"""One student per batch. No evaluation pool, reachability function or probe."""
from time import perf_counter

from ..training import epsilon, stream
from ..world import HORIZON, legal, step
from .classroom import Classroom
from .learner import Learner


def train(cfg, pool, method, seed, shared_seed, guard, *, tape=None, schedule=None, watch=None):
    """Act once per step. The teacher receives only completed training logs."""
    params = cfg["student"]
    arm = cfg["arms"][method]
    model = Learner(params, arm["fuel"])
    sizes = tuple(map(len, pool))
    rng = stream(seed, "student")
    teacher = Classroom(cfg, arm, sizes, shared_seed, tape) if schedule is None else None
    records, decisions, snapshots = [], [], []
    spent, budget = 0, cfg["steps"]
    teacher_s = 0.
    decision = None

    def save():
        snapshots.append(dict(step=spent, label="regular", q=model.snapshot()))
        decisions.append(decision)

    save()
    while spent < budget:
        if len(records) % 64 == 0:
            guard()
        if teacher is None:
            if len(records) >= len(schedule):
                raise ValueError("replay schedule exhausted")
            b, ix = schedule[len(records)]
        else:
            before = perf_counter()
            decision = teacher.draw(spent)
            teacher_s += perf_counter() - before
            b, ix = decision[1:3]
        if (type(b) is not int or type(ix) is not int or not 0 <= b < len(sizes)
                or not 0 <= ix < sizes[b]):
            raise ValueError("invalid training draw")
        state = origin = pool[b][ix]
        start, explored, actions = spent, 0, []
        for left in range(HORIZON, 0, -1):
            if rng.random() < epsilon(spent, budget, params):
                explored |= 1 << len(actions)
                a = rng.choice(legal(state[2]))
            else:
                a = model.greedy(state)
            nxt, reward, outcome = step(state, a, left)
            model.update(state, a, reward, nxt, bool(outcome))
            state = nxt
            spent += 1
            actions.append(str(a))
            if spent % cfg["stride"] == 0:
                save()
            if outcome or spent == budget:
                break
        text = "".join(actions)
        records.append([b, ix, text, outcome])
        if teacher is not None and outcome and tape is None:
            before = perf_counter()
            teacher.observe(b, ix, origin, text, explored, outcome == "soft", start)
            teacher_s += perf_counter() - before
        if watch is not None:
            watch(decision, origin, text, explored, outcome)
    if schedule is not None and len(schedule) != len(records):
        raise ValueError("unused replay lessons")
    guard()
    result = dict(method=method, seed=seed, fuel=arm["fuel"], steps=spent, records=records,
                  decisions=decisions, snapshots=snapshots)
    return result, teacher_s
