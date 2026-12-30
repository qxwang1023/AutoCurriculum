"""Verify one dyad and replay one selected flight, including exact exposure as of a checkpoint."""

from dataclasses import asdict

from ..codec import canonical, read_json
from ..orders.flight import Flight, TABLES
from ..orders.inputs import Policy, checked_frames
from ..pools import INF, minimum_fuel
from ..practice.decode import fuel_key
from ..precision.policies import STEPS
from ..replication.enrollment import dyads, materialize, require
from ..replication.protocol import configuration
from ..replication.visited import Visits, observe_pair, observe_visits, read_batch
from ..world import HORIZON, legal, step
from .capacity import ARMS
from .duration import earliest, pressure
from .examples import describe, first_difference
from .loss import Inspector, options, paid, row_type
from .review import pair_seal
from .scoring import FUEL, ORDERS, all_orders, successes
from .support import address
from .variants import Variants


def prefix(raw, tasks, policy, limit, guard):
    """Only decisions already paid at the checkpoint, including a partial last episode."""
    require(type(limit) is int and limit in STEPS and raw["steps"] >= limit, "incomplete prefix")
    seen, keys = set(), set()
    steps = 0
    for bucket, index, actions, terminal in raw["records"]:
        if steps >= limit:
            break
        state = tuple(tasks[bucket][index])
        for tick, code in enumerate(actions):
            if steps >= limit:
                break
            if steps % 512 == 0:
                guard()
            seen.add(state)
            keys.add(address(policy.key, state))
            steps += 1
            state, _, end = step(state, int(code), HORIZON-tick)
            require(not end or tick+1 == len(actions) and terminal == end, "continuation after termination")
    require(steps == limit and keys == policy.rows.keys(), "visits and checkpoint rows differ")
    return Visits(seen, frozenset(keys), policy.key)


def verified_pair(timer, original, spec, name, student, expected):
    """Rebuild the reciprocal pair and check all actions and all snapshots before choosing a frame."""
    with timer.batch():
        require(type(student) is int and 1 <= student <= len(spec["seeds"]), "unknown student")
        j = (student-1)//2
        pair = (name, *spec["seeds"]) if name == "PT01" else dyads(name, spec["seeds"])[j]
        require(len(pair) == 3 and expected["seed"] == spec["seed"] and expected["seeds"] == spec["seeds"]
                and expected["train"] == spec["files"]["train"], "case enrollment mismatch")
        cfg = configuration(original, ARMS)
        mapping = fuel_key(FUEL)
        tasks = materialize(spec, "train")
    rows, costs, _, pending = read_batch(
        timer, name+" case", 160000, lambda: observe_pair(cfg, pair, tasks, timer.check, False))
    with timer.batch():
        visits = observe_visits(rows, pending, tasks, mapping, timer.check)
        seal = pair_seal(pair, rows, pending, visits, timer.check)
        require(seal == expected["seals"][j], "different practice seal for selected pair")
        texts = {(row["seed"], row["method"]): row["policy"] for row in rows}
        require(len(costs) == len(texts) == 4, "incomplete case costs")
        return texts, pending, tasks, visits, seal


def members(timer, original, spec, name, student, expected, step_number):
    require(type(step_number) is int and step_number in STEPS, "unknown step")
    texts, pending, tasks, visits, seal = verified_pair(timer, original, spec, name, student, expected)
    with timer.batch():
        seed = spec["seeds"][student-1]
        mapping = fuel_key(FUEL)
        players, views = [], []
        for arm in ARMS:
            frames = checked_frames(texts[seed, arm], timer.check)
            player = Policy(mapping, frames[STEPS.index(step_number)])
            view = prefix(pending[seed, arm], tasks, player, step_number, timer.check)
            require(view.states <= visits[seed, arm].states
                    and (step_number < STEPS[-1] or view.states == visits[seed, arm].states),
                    "inconsistent checkpoint exposure")
            players.append(player)
            views.append(view)
        return tuple(players), tuple(views), seal


def changed(player, start, order, tick, move):
    """Force one affordable decision, even outside the maximizers, then re-query each new row."""
    require(order in ORDERS and type(tick) is int and 1 <= tick <= HORIZON, "unknown intervention")
    masks, actions = bytearray(), bytearray()
    state = start
    for i in range(1, HORIZON+1):
        mask = player.mask(state)
        thrust = TABLES["both", order][min(2, state[2])][mask]
        if i == tick:
            require(type(move) is int and move in legal(state[2]) and move != thrust, "illegal intervention")
            thrust = move
        actions.append(thrust)
        masks.append(mask)
        state, _, end = step(state, thrust, HORIZON+1-i)
        if end:
            require(i >= tick, "intervention after landing")
            return Flight(start, bytes(masks), bytes(actions), state, end)
    raise ValueError("missing intervention terminal")


def annotated(trip, visits, inspector, possible):
    """Viability is evaluated only after the simulation returned a complete flight."""
    timeline = []
    alive = possible
    loss = None
    for tick, state, mask, action in trip.positions():
        left = HORIZON+1-tick
        edge = inspector.edge(state, left, action)
        require(alive == bool(edge.viable), "inconsistent opportunity")
        lost = alive and not edge.keeps
        if lost:
            loss = tick
        cost = minimum_fuel(*state[:2], left)
        next_cost = minimum_fuel(*edge.after[:2], left-1) if not edge.outcome else INF
        timeline.append(dict(tick=tick, before=state, after=edge.after, left=left, action=action, mask=mask,
                             row=row_type(mask), group=visits.key(*state), exposure=paid(visits, state, mask),
                             need=None if cost == INF else cost, next_need=None if next_cost == INF else next_cost,
                             viable=edge.viable, keeps=edge.keeps, lost=lost, end=edge.outcome,
                             safe_in_set=bool(edge.viable & options(mask, state[2]))))
        alive = edge.keeps
    require(alive == trip.landed and (loss is not None) == (possible and not alive),
            "inconsistent post-flight annotation")
    return dict(actions="".join(map(str, trip.actions)), outcome=trip.outcome, finish=trip.finish,
                first_loss=loss, steps=timeline)


def changes(player, visits, inspector, trip, loss, order):
    if not loss:
        return []
    results = []
    mask = 0
    for a in legal(loss.state[2]):
        if a == loss.thrust:
            continue
        trial = changed(player, trip.start, order, loss.tick, a)
        require(first_difference(trip, trial) == loss.tick, "different prefix before substitution")
        if trial.landed:
            mask |= 1 << a
        permitted = bool(options(loss.mask, loss.state[2]) & (1 << a))
        results.append(dict(thrust=a, offered=permitted, **annotated(trial, visits, inspector, True)))
    engine = Variants(player, lambda: None)
    require(engine.replace(loss, ORDERS.index(order)) == mask and not mask & ~loss.viable,
            "different independent replacement outcome")
    return results


def paired(start, order, players, views, inspector, *, replacements=False, reference=None):
    require(len(start) == 3 and all(type(x) is int for x in start)
            and 1 <= start[0] <= 24 and -4 <= start[1] <= 1 and 0 <= start[2] <= 24
            and order in ORDERS and len(players) == len(views) == 2, "unsupported launch or priority")
    actual = tuple(all_orders(player, start) for player in players)
    scores = tuple(map(successes, actual))
    need = minimum_fuel(*start[:2])
    possible = need <= start[2]
    failure = (tuple(inspector.observe(t, view, ORDERS) for t, view in zip(actual, views, strict=True))
               if possible else ((None,)*6, (None,)*6))
    require(possible or scores == (0, 0), "infeasible launch was scored")
    idx = ORDERS.index(order)
    result = dict(start=start, order=order, possible=possible, need=need if need < INF else None,
                  first_physical=earliest(start) if possible else None,
                  first_difference=first_difference(actual[0][idx], actual[1][idx]))
    for i, arm in enumerate(ARMS):
        trip, event = actual[i][idx], failure[i][idx]
        details = annotated(trip, views[i], inspector, possible)
        require(details["first_loss"] == (event.tick if event else None), "first loss differs")
        details.update(mark=scores[i], all_six=scores[i] == 63 if possible else None,
                       losses=[p.tick if p else None for p in failure[i]],
                       pressure=asdict(pressure(start, event)) if event else None)
        if replacements:
            details["replacements"] = changes(players[i], views[i], inspector, trip, event, order)
        result[arm] = details
    if reference is not None:
        require(possible and tuple(reference["start"]) == start
                and scores == (reference["live_mask"], reference["peer_mask"]), "different selected launch")
        for path in reference["paths"]:
            j = ORDERS.index(path["order"])
            require(first_difference(actual[0][j], actual[1][j]) == path["first_difference"],
                    "changed example divergence")
            for i, arm in enumerate(ARMS):
                check = describe(actual[i][j], failure[i][j], views[i], inspector)
                require(canonical(check) == canonical(path[arm]), "different reference path " + arm)
    return result


def one_case(store, report, name, student, start, order, step_number, replacements, reference=None):
    timer = store.timer
    cohort = name[:2]
    with timer.batch():
        old = store.program.previous.study
        spec = (old.panel[name] if cohort == "NH" else
                read_json(timer.root / "runs/1100/manifest.json")["splits"][name])
        proof = report["panels"][cohort]["enrollment"][name]
        index = student-1
        require(0 <= index < 20, "student out of range")
        if reference is not None:
            require(reference["split"] == name and reference["student"] == student
                    and reference["seed"] == spec["seeds"][index], "different case")
    players, views, seal = members(timer, old.original, spec, name, student, proof, step_number)
    with timer.batch():
        result = paired(start, order, players, views, Inspector(timer.check), replacements=replacements,
                        reference=reference if step_number == 40000 else None)
        h = start[0]
        if not result["possible"]:
            band = "infeasible"
        elif h >= 21:
            band = "high"
        elif h >= 17:
            band = "bridge"
        else:
            band = ("original" if any(start in bucket for bucket in materialize(spec, "sealed"))
                    else "outside_holdout")
        result.update(split=name, student=student, seed=spec["seeds"][index], step=step_number, band=band,
                      primary=cohort == "NH" and band == "high" and step_number == 40000,
                      binding=seal, replay_steps=160000)
        if reference is not None:
            require(band == reference["band"], "changed reference band")
            result["selection_at_40000"] = reference["direction"]
        return result
