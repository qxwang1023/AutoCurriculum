"""Single-threaded environment interaction. No import of data generation or evaluation."""
from random import Random
from time import perf_counter

from .codec import fingerprint
from .student import Student
from .teachers import choose, make
from .world import HORIZON, step


def stream(seed, role):
    # Stable across processes, independent of hash randomization.
    return Random(int(fingerprint([int(seed), role]), 16))


def epsilon(tick, budget, params):
    fraction = min(1.0, tick / max(1, params["anneal_fraction"] * budget - 1))
    return (1 - fraction) * params["epsilon_start"] + fraction * params["epsilon_end"]


def job_id(method, seed, variant):
    return f"{variant}-{method}-{seed}"


def jobs(config):
    for variant in config["variants"]:
        for seed in config["seeds"]:
            for method in config["methods"]:
                yield method, seed, variant


def train(config, train_pool, method, seed, variant="base", *, guard=None, schedule=None):
    """Run exactly the requested steps, retaining every action and lossless snapshots.

    A row is [bucket, within-bucket index, thrust string, outcome]. A blank outcome
    means budget censoring, never a terminal transition. Replaying bypasses teachers.
    """
    budget = config["steps"]
    size = list(map(len, train_pool))
    params, shock = config["student"], config["shock"]
    treatment = variant == "shock"
    teacher = make(method, size, config["teacher"]) if schedule is None else None
    student = Student(params["alpha"], params["gamma"], params.get("encoding", "width3"))
    policy_rng = stream(seed, "student")
    teacher_rng = stream(seed, "teacher")
    task_rng = [stream(seed, f"start-{i}") for i in range(len(size))]
    forced_rng = stream(seed, "intervention")
    ticks = 0
    teacher_time = 0.0
    records, checkpoints, snapshots = [], [], []
    remaining, released = 0, None
    last_decision = None

    def save(label):
        snapshots.append({"step": ticks, "label": label, "q": student.snapshot()})
        checkpoints.append(last_decision)

    def check():
        if guard is not None:
            guard()

    check()
    if not treatment:
        save("regular")
    while ticks < budget:
        if len(records) % 64 == 0:
            check()
        if treatment and ticks == shock["at"]:
            save("pre")
            remaining = shock["episodes"]
        forced = remaining > 0
        if schedule is not None:
            if len(records) >= len(schedule):
                raise ValueError("schedule ended early")
            b, ix = schedule[len(records)]
            if not (0 <= b < len(size) and 0 <= ix < size[b]):
                raise ValueError("invalid scheduled task")
        elif forced:
            b = len(size) - 1
            ix = forced_rng.randrange(size[b])
            last_decision = [ticks, b, ix, "shock", 1.0, []]
        else:
            stamp = perf_counter()
            probs, rule, evidence = teacher.plan(ticks, budget)
            b = choose(probs, teacher_rng)
            teacher_time += perf_counter() - stamp
            ix = task_rng[b].randrange(size[b])
            last_decision = [ticks, b, ix, rule, probs[b], evidence]
        state = train_pool[b][ix]
        commands = []
        for left in range(HORIZON, 0, -1):
            a = student.act(state, epsilon(ticks, budget, params), policy_rng)
            nxt, reward, outcome = step(state, a, left)
            student.update(state, a, reward, nxt, bool(outcome))
            commands.append(str(a))
            ticks += 1
            state = nxt
            if not treatment:
                if ticks % config["stride"] == 0 or ticks == budget:
                    save("regular")
            elif released is not None:
                offset = ticks - released
                if offset <= shock["until"] and offset % shock["stride"] == 0:
                    save("recovery")
                elif ticks == budget:
                    save("end")
            # An unfinished lesson is censored at a budget edge. Bootstrap above
            # still used the next state, and no synthetic win/loss is reported.
            if outcome or ticks == budget or (treatment and ticks == shock["at"]):
                break
        records.append([b, ix, "".join(commands), outcome])
        if forced:
            remaining -= 1
            if remaining == 0:
                released = ticks
                save("post")
        elif outcome and teacher is not None:
            stamp = perf_counter()
            teacher.record(b, outcome == "soft")
            teacher_time += perf_counter() - stamp
    check()
    if schedule is not None and len(records) != len(schedule):
        raise ValueError("unused scheduled tasks")
    if treatment and (released is None or released + shock["until"] > budget):
        raise ValueError("insufficient steps for controlled recovery")
    raw = dict(method=method, seed=seed, variant=variant, steps=ticks, records=records,
               snapshots=snapshots, decisions=checkpoints, released=released)
    if student.encoding != "width3":
        raw["encoding"] = student.encoding
    return raw, teacher_time


def learning_digest(raw):
    """Teacher-independent replay certificate, including all Q values and actions."""
    return fingerprint({key: value for key, value in raw.items() if key != "decisions"})
