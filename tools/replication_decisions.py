"""Audit why the losing policy fails on every discordant final position.

Physical viability is computed only on detached policies. The JavaScript
interpreter searches affordable continuations directly. Python uses the
minimum fuel needed with the remaining time. The classification is purely
descriptive and the paired endpoint must be recovered exactly.
"""
from collections import Counter
from hashlib import sha256
import json
from math import lcm
from struct import Struct

from autocurriculum.codec import atomic, canonical, hash_file
from autocurriculum.orders.flight import TABLES, fly
from autocurriculum.orders.inputs import Policy, checked_frames
from autocurriculum.replication.cases import divergence, trace
from autocurriculum.replication.protocol import plain
from tools.replication_observer import check, row_key


PLAN = "4b835af8c9b66bfddb7b7e2a5b9c4c5ec8f85ad0536d2da77a7858c1987cd55a"
SPLITS = 36
ARMS = ("live", "peer")
PRIORITIES = ("012", "021", "102", "120", "201", "210")
BITS = (0, 11, 12, 13, 14, 15)
JOINT = sum(1 << k for k in BITS)
FRAME = Struct(">355H")
WIDTHS = (107, 89, 71, 53, 35)
LOCATIONS = tuple((b+1, i) for b, n in enumerate(WIDTHS) for i in range(n))
SCALE = lcm(*WIDTHS)
DENOMINATOR = 3600*SCALE
SHARE = lcm(*range(1, 7))
PARTITIONS = {
    "timing": ("at_divergence", "later"),
    "flight_phase": ("opening", "subsequent"),
    "mask_classes": ("absent", "unique", "tied_with_safe_alternative", "tied_without_safe_alternative"),
    "ambiguity": ("strict_throughout", "forced_empty_only", "multiple_choices"),
}


def diagnosis(winning, losing, start, k):
    order = PRIORITIES[k]
    good, bad = (trace(fly(rule, start, TABLES["both", order])) for rule in (winning, losing))
    check(good["fatal"] is None and bad["fatal"] is not None, "unexpected discordance")
    different = divergence(good, bad)
    tick = bad["fatal"]
    check(different and different <= tick, "impossible first difference")
    event = bad["moves"][tick-1]
    safe = sum(1 << a for a in event["safe"])
    ambiguity = 0
    for move in bad["moves"]:
        mask = move["mask"]
        options = mask.bit_count() if mask else min(3, move["state"][2]+1)
        if options > 1:
            ambiguity = 2
            break
        if not mask:
            ambiguity = 1
    check((ambiguity == 0) == bad["strict"], "unique path disagreement")
    return [k, different, tick, *event["state"], event["action"], event["mask"], safe,
            ambiguity, bad["terminal"]]


def check_split(timer, name, starts, members, streams, reply):
    """Re-enumerate every discordance and losing priority in the enrolled order."""
    check(reply["name"] == name and len(starts) == 355 and len(members) == 20, "flight coverage")
    if (members[0][0], "peer") not in streams:
        check(reply.pop("failures") is None, "wrong control for the paired audit")
        return
    expected = []
    for i, (seed, encoded) in enumerate(members):
        with timer.batch():
            pair = [FRAME.unpack(streams[seed, arm][0][-FRAME.size:]) for arm in ARMS]
            policies = None
            for index, (a, b) in enumerate(zip(*pair, strict=True)):
                landed = (a & JOINT == JOINT, b & JOINT == JOINT)
                if landed[0] == landed[1]:
                    continue
                timer.check()
                if policies is None:
                    policies = [Policy(lambda h, v, f: row_key((h, v, f))[2], checked_frames(code, timer.check)[-1])
                                for code in encoded[:2]]
                better = landed.index(True)
                poorer = 1-better
                origin = tuple(starts[index])
                paths = [diagnosis(policies[better], policies[poorer], origin, k)
                         for k, bit in enumerate(BITS) if not (pair[poorer][index] & (1 << bit))]
                check(paths, "missing failed paths")
                expected.append([i, index, better, paths])
    with timer.batch():
        check(canonical(reply.pop("failures")) == canonical(expected),
              "different first divergence, masks or viability in "+name)
        # Keep only the tallies and selected example addresses in the parent.
        reply["decision_audit"] = summarize(name, starts, [r[0] for r in members], expected)


def classes(path):
    priority, first, tick, h, v, fuel, thrust, mask, safe, ambiguity, end = path
    legal = (2 << min(2, fuel))-1
    check(0 <= priority < 6 and 1 <= first <= tick <= 24 and h > 0 and 0 <= thrust <= min(2, fuel)
          and 0 <= mask <= legal and (not mask or mask & (1 << thrust)) and 0 < safe <= legal
          and not (safe & (1 << thrust)) and 0 <= ambiguity <= 2 and end in ("crash", "escape", "timeout"),
          "malformed failure explanation")
    case = 0 if mask == 0 else 1 if mask.bit_count() == 1 else 2 if mask & safe else 3
    check(ambiguity == 2 or case == 1, "a forced action cannot rule out a viable alternative")
    return dict(timing=PARTITIONS["timing"][int(first < tick)],
                flight_phase=PARTITIONS["flight_phase"][int(tick != 1)],
                mask_classes=PARTITIONS["mask_classes"][case],
                ambiguity=PARTITIONS["ambiguity"][ambiguity])


def tally():
    return dict(positions=0, units=0, failed_priorities=0, same_state_and_action=0, same_class=0,
                frequencies=Counter(), flights=Counter(), position_mass=Counter(),
                weighted_mass=Counter(), examples={})


def summarize(name, starts, seeds, entries):
    sides = {arm: tally() for arm in ARMS}
    for member, index, direction, paths in entries:
        winner = ARMS[direction]
        b, offset = LOCATIONS[index]
        n = len(paths)
        check(1 <= n <= 6 and sorted(set(p[0] for p in paths)) == [p[0] for p in paths],
              "priority multiplicity")
        amount, portion = SCALE//WIDTHS[b-1], SHARE//n
        row = sides[winner]
        row["positions"] += 1
        row["units"] += amount
        row["failed_priorities"] += n
        row["frequencies"][n] += 1
        row["same_state_and_action"] += len({tuple(p[2:8]) for p in paths}) == 1
        row["same_class"] += len({classes(p)["mask_classes"] for p in paths}) == 1
        for path in paths:
            group = classes(path)
            for label in group.values():
                row["flights"][label] += 1
                row["position_mass"][label] += portion
                row["weighted_mass"][label] += amount*portion
            for label in (group["timing"], group["ambiguity"]):
                if label in ("at_divergence", "later", "strict_throughout") and label not in row["examples"]:
                    row["examples"][label] = dict(split=name, seed=seeds[member], bucket=b, index=offset,
                                                   start=list(starts[index]), priority=PRIORITIES[path[0]],
                                                   first_between=path[1], fatal=path[2], thrust=path[6],
                                                   mask=path[7], safe_mask=path[8], terminal=path[-1])
    return dict(sides=sides, digest=sha256(canonical([name, entries])).hexdigest())


def merge(cases):
    out = tally()
    for row in cases:
        for key, accumulator in out.items():
            if key == "examples":
                for label, address in row[key].items():
                    accumulator.setdefault(label, address)
            elif isinstance(accumulator, Counter):
                accumulator.update(row[key])
            else:
                out[key] += row[key]
    check(sum(out["frequencies"].values()) == out["positions"]
          and sum(n*m for n, m in out["frequencies"].items()) == out["failed_priorities"]
          and out["same_state_and_action"] <= out["same_class"] <= out["positions"],
          "inconsistent failed priority totals")
    out["frequencies"] = [out["frequencies"][j] for j in range(1, 7)]
    for field, target in (("flights", out["failed_priorities"]),
                          ("position_mass", out["positions"]*SHARE),
                          ("weighted_mass", out["units"]*SHARE)):
        for labels in PARTITIONS.values():
            check(sum(out[field][k] for k in labels) == target, "incomplete mechanism partition")
        out[field] = {k: out[field][k] for labels in PARTITIONS.values() for k in labels}
    return out


def complete(rows, panel, point, raw):
    check(panel in ("NH", "SH") and [r["name"] for r in rows] ==
          [panel+f"{i:02d}" for i in range(1, SPLITS+1)], "need the complete ordered panel")
    audits = [r["decision_audit"] for r in rows]
    streams = [r["digest"] for r in audits]
    both = {arm: merge([r["sides"][arm] for r in audits]) for arm in ARMS}
    check(point["denominator"] == DENOMINATOR and raw["denominator"] == 255600, "wrong denominators")
    for side, label in zip(ARMS, ("a_only", "b_only"), strict=True):
        check(both[side]["positions"] == raw[label] and both[side]["units"] == point[label],
              "different gross contribution")
    signed = {k: v-both["peer"]["weighted_mass"][k] for k, v in both["live"]["weighted_mass"].items()}
    check([a["sides"]["live"]["units"]-a["sides"]["peer"]["units"] for a in audits] == point["split"]
          and all(sum(signed[k] for k in group) == SHARE*point["delta"] for group in PARTITIONS.values()),
          "mechanisms do not recover the paired estimate")
    return dict(schema=1, design=PLAN, exploratory=True, panel=panel, steps=40000, scope="both",
                ordered_digest=sha256(canonical(streams)).hexdigest(), partitions=PARTITIONS,
                denominator=DENOMINATOR, scale=SHARE, signed=signed, by_winner=both)


def publish(timer, rows, panel, point, raw, mode):
    with timer.batch():
        folder = timer.root/"docs"
        path = folder/("replication-decisions-"+panel.lower()+".json")
        design = timer.root/"configs/replication-decisions.json"
        check(plain(design) and hash_file(design) == PLAN, "different decision audit plan")
        summary = complete(rows, panel, point, raw)
        doc = json.loads(design.read_bytes())
        check(tuple(doc["priority"]) == PRIORITIES and
              all(tuple(doc["events"][k]) == labels for k, labels in PARTITIONS.items()),
              "different priorities or classes")
        content = (json.dumps(summary, sort_keys=True, indent=2)+"\n").encode("ascii")
        if mode is not None:
            temp = path.with_name("."+path.name+".tmp")
            check(mode in ("write", "check") and all(map(plain, (folder, path, temp))) and not temp.exists(),
                  "unsafe decision destination")
            if mode == "write" and not path.exists():
                timer.check()
                atomic(path, content)
            check(path.read_bytes() == content, "different decision summary")
        print("First irreversible actions verified for", panel,
              sum(r["positions"] for r in summary["by_winner"].values()), "discordant positions.",
              "Summary", sha256(content).hexdigest())
