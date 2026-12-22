"""One paired student. Only training tasks enter this module."""
from importlib import import_module
import re
from time import perf_counter

from ..student import Student
from ..teachers import choose, make
from ..training import epsilon, stream
from ..world import HORIZON, step

BASE = {"original", "uniform", "fixed", "progress", "rolling"}


def family_name(spec):
    name = spec.get("family")
    if not isinstance(name,str) or not re.fullmatch("[a-z][a-z0-9_]{1,32}", name):
        raise ValueError("invalid policy module name")
    return "policy_" + name


def teacher_for(method, spec, sizes, settings):
    if method in BASE:
        return make("uniform" if method == "original" else method, sizes, settings)
    module = import_module("." + family_name(spec), __package__)
    return module.Policy(sizes, spec)


def train(cfg, pool, method, seed, *, guard=None, schedule=None, observe=None):
    """Save exact training decisions at checkpoints and every executed action.

    The performance observer, when supplied for diagnostics, receives only a
    completed training lesson. The teacher never receives the pool or Q table.
    """
    size = list(map(len,pool))
    params = cfg["student"]
    enc = "width3" if method == "original" else "partial"
    model = Student(params["alpha"], params["gamma"], enc)
    teacher = None if schedule is not None else teacher_for(method, cfg["methods"][method], size, cfg["teacher"])
    student_rng, teacher_rng = stream(seed,"student"), stream(seed,"teacher")
    tasks = [stream(seed, f"start-{i}") for i in range(len(size))]
    replay_rng = stream(seed,"revisit")
    records, frames, decisions = [], [], []
    spent, budget = 0, cfg["steps"]
    teacher_s = 0.
    last = None
    custom = method not in BASE
    def snapshot():
        frames.append(dict(step=spent,label="regular",q=model.snapshot()))
        decisions.append(last)
    snapshot()
    while spent < budget:
        if guard and len(records)%64 == 0:
            guard()
        if schedule is None:
            start = perf_counter()
            probs, rule, evidence = teacher.plan(spent,budget)
            if custom and (len(probs)!=5 or not abs(sum(probs)-1)<1e-10 or min(probs)<0):
                raise ValueError("invalid adaptive draw")
            b = choose(probs,teacher_rng)
            ix = teacher.revisit(b,replay_rng) if custom else None
            teacher_s += perf_counter() - start
            if ix is None:
                ix = tasks[b].randrange(size[b])
            else:
                rule += "_revisit"
            last = [spent,b,ix,rule,probs[b],evidence]
        else:
            if len(records) >= len(schedule):
                raise ValueError("schedule exhausted")
            b,ix = schedule[len(records)]
        if type(b) is not int or not 0<=b<5 or type(ix) is not int or not 0<=ix<size[b]:
            raise ValueError("invalid training index")
        state = origin = pool[b][ix]
        commands = []
        for left in range(HORIZON,0,-1):
            a = model.act(state, epsilon(spent,budget,params), student_rng)
            nxt, reward, outcome = step(state, a, left)
            model.update(state,a,reward,nxt,bool(outcome))
            state = nxt
            commands.append(str(a))
            spent += 1
            if spent % cfg["stride"] == 0:
                snapshot()
            if outcome or spent == budget:
                break
        text = "".join(commands)
        records.append([b,ix,text,outcome])
        if outcome and teacher is not None:
            start = perf_counter()
            if custom:
                teacher.record_lesson(b, ix, origin, text, outcome == "soft")
            else:
                teacher.record(b,outcome == "soft")
            teacher_s += perf_counter() - start
            if observe is not None:
                observe(last, origin, text, outcome)
    if schedule is not None and len(schedule)!=len(records):
        raise ValueError("schedule has unused starts")
    if guard:
        guard()
    raw = dict(method=method, seed=seed, variant="base", steps=spent, records=records, snapshots=frames,
               decisions=decisions, released=None)
    if enc != "width3":
        raw["encoding"] = enc
    return raw, teacher_s
