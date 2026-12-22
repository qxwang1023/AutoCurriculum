"""Small standalone example and executable numerical checks."""
from random import Random
from time import perf_counter

from .pools import build, minimum_fuel
from .student import Student
from .world import HORIZON, rollout, step


def demo():
    start_time = perf_counter()
    data = build()
    rng, actions = Random(1001), Random(1002)
    student = Student()
    budget, ticks, episodes, wins = 2400, 0, 0, 0
    while ticks < budget:
        state = rng.choice(rng.choice(data["train"]))
        for left in range(HORIZON, 0, -1):
            action = student.act(state, 0.8 - 0.75 * ticks / budget, actions)
            nxt, reward, outcome = step(state, action, left)
            student.update(state, action, reward, nxt, bool(outcome))
            ticks += 1
            state = nxt
            if outcome:
                episodes += 1
                wins += int(outcome == "soft")
                break
            if ticks >= budget:
                break
    probes = [s for group in data["dev"] for s in group]
    count = sum(rollout(student.greedy, s)[-1]["outcome"] == "soft" for s in probes)
    print("buckets/train-dev-sealed", {k: list(map(len, g)) for k, g in data.items()})
    print(f"uniform_bucket steps={ticks} train={wins}/{episodes} dev_tasks={count}/{len(probes)}")
    for item in rollout(student.greedy, (4, -1, 9)):
        print(item["before"], "thrust", item["action"], "->", item["after"], item["outcome"])
    print(f"elapsed={perf_counter()-start_time:.3f}s")


def smoke():
    assert step((1, 0, 0), 0, 1).outcome == "soft"
    assert step((1, -2, 2), 2, 1).outcome == "soft"
    assert step((1, -3, 2), 2, 1).outcome == "crash"
    assert step((3, 0, 1), 1, 1).outcome == "timeout"
    assert minimum_fuel(1, -3) > 24
    pools = build()
    states = [s for groups in pools.values() for group in groups for s in group]
    assert len(states) == len(set(states)) > 0
    print("smoke ok", len(states), "feasible starts")
