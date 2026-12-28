"""Requery both frozen histories at one original launch, for command-line or page checks."""
from urllib.parse import urlencode

from ..orders.flight import ORDERS, RULES, SCOPES, TABLES, fly
from ..orders.inputs import Panel
from ..orders.replay import locations
from ..world import HORIZON, step
from .protocol import ARMS, FRAMES, SC, SH, STUDY, require
from .timeline import timeline

FIELDS = ("split", "seed", "b", "i", "arm", "vs", "frame", "scope", "order")


def selection(item):
    split = item["split"]
    require(split in SH + SC, "unknown split")
    arm = item.get("arm", "live")
    other = item.get("vs") or ("joint" if split in SC else "clock" if arm == "clock" else "peer")
    require(other in ARMS[split[:2]][1:] and arm in ("live", other), "incorrect arm or comparator")
    out = {**item, "arm": arm, "vs": other}
    require(out["scope"] in SCOPES and out["order"] in ORDERS, "unknown intervention")
    require(all(type(out[k]) is int for k in ("seed", "b", "i", "frame"))
            and 1 <= out["b"] <= 5 and out["i"] >= 0 and 0 <= out["frame"] < len(FRAMES),
            "unknown launch or frame")
    return {k: out[k] for k in FIELDS}


def link(item):
    return "retention.html#" + urlencode(selection(item))


def trace(flight):
    moves = []
    for tick, state, mask, action in flight.positions():
        left = HORIZON + 1 - tick
        after, _, end = step(state, action, left)
        moves.append(dict(tick=tick, left=left, state=list(state), mask=mask,
                          action=action, after=list(after), end=end))
    return dict(moves=moves, terminal=flight.outcome)


def first_change(a, b):
    """Two trajectories from one launch cannot end differently on identical actions."""
    for u, v in zip(a["moves"], b["moves"]):
        require(u["tick"] == v["tick"] and u["state"] == v["state"], "different arrival before change")
        if u["action"] != v["action"]:
            return u["tick"]
    require(len(a["moves"]) == len(b["moves"]) and a["terminal"] == b["terminal"],
            "terminal conflict")
    return None


def history(member, item, misses):
    """Replay from the start even when a prefix or complete order outcome is shared."""
    masks, paths = [], {}
    b, i, scope = item["b"]-1, item["i"], item["scope"]
    for t, tick in enumerate(FRAMES):
        old = member.original["curve"][t]
        policy = member.policy(t)
        bits = 0
        for j, order in enumerate(ORDERS):
            flight = fly(policy, tuple(item["start"]), TABLES[scope, order])
            bits |= int(flight.landed) << j
            if t == item["frame"]:
                paths[order] = trace(flight)
            if t == len(FRAMES)-1:
                lane = RULES.index(("both", "012") if j == 0 else (scope, order))
                require(flight.landed != bool(misses & (1 << lane)), "old final order conflict")
        require(old["step"] == tick and old["bits"][b][i] == str(bits & 1),
                "old saved landing conflict")
        masks.append(bits)
    path = timeline(int(mask == 63) for mask in masks)
    differences = [first_change(paths["012"], paths[o]) for o in ORDERS]
    return dict(masks=masks, J=list(path.hits), S=list(path.retained), first=path.first,
                durable=path.durable, losses=list(path.losses), recoveries=list(path.recoveries),
                last_loss=path.losses[-1] if path.losses else None, paths=paths,
                first_order=min((x for x in differences if x is not None), default=None),
                first_selected=differences[ORDERS.index(item["order"])])


def explain(archive, address, source=None):
    item = selection(address)
    name = item["split"]
    arms = ["live", item["vs"]]
    if source is None:
        source = Panel(archive.timer, name[:2])
    require(name in source.splits and item["seed"] in source.splits[name], "unknown student")
    row = source.splits[name].index(item["seed"])
    pool = locations(source.starts(name), name in SC)
    chosen = [k for k, (b, i, _) in enumerate(pool) if (item["b"]-1, item["i"]) == (b, i)]
    require(len(chosen) == 1, "unregistered start")
    pos = chosen[0]
    item["start"] = list(pool[pos][2])
    require(address.get("start", item["start"]) == item["start"], "changed coordinates")
    old = archive.read("replay", name)
    counted = {}
    for student in source.members(source.jobs[name][row//2]):
        if student.seed == item["seed"] and student.arm in arms:
            require(student.arm not in counted, "duplicate classroom record")
            misses = dict(old[student.arm]["misses"]).get(row*len(pool)+pos, 0)
            counted[student.arm] = history(student, item, misses)
    require(set(counted) == set(arms), "unpaired example")
    a, b = (counted[k]["paths"][item["order"]] for k in arms)
    return dict(study=STUDY, selection=item, arms=arms, series=counted, first_between=first_change(a, b))


def describe(case):
    item = case["selection"]
    print(link(item))
    print("Original start", item["start"], "| steps", FRAMES[item["frame"]], "| first differing",
          "action across arms", case["first_between"])
    for arm in case["arms"]:
        series = case["series"][arm]
        print(arm, "J", "".join(map(str, series["J"])), "S", "".join(map(str, series["S"])))
        for order in ORDERS:
            print(order, "".join(str((word >> ORDERS.index(order)) & 1) for word in series["masks"]))
        print("First success, last loss, durable from (step, missing = None)",
              [None if series[key] is None else FRAMES[series[key]]
               for key in ("first", "last_loss", "durable")])
        print("First action differing across orders", series["first_order"],
              "| selected vs 012", series["first_selected"])
        print("tick  state  mask  action  next state  result")
        for m in series["paths"][item["order"]]["moves"]:
            print(m["tick"], m["state"], m["mask"], m["action"], m["after"], m["end"])
