"""Explain matched frozen flights after verifying their complete split."""
from dataclasses import dataclass, field

from ..orders.flight import SCOPES, TABLES, fly
from ..orders.inputs import Policy, checked_frames
from ..pools import minimum_fuel
from ..practice.decode import fuel_key
from ..retention.flight import six
from ..retention.timeline import timeline
from ..world import legal, step
from .blocks import preference
from .enrollment import ARMS, NAMES, WIDTHS, require
from .flights import BOUNDARIES
from .protocol import FRAMES, ORDERS


def selection(name, seed, b, index, frame=20, scope="both"):
    require(name in NAMES and scope in SCOPES, "unknown registered split or order scope")
    require(type(seed) is type(b) is type(index) is type(frame) is int and 1 <= b <= 5
            and 0 <= index < WIDTHS[b-1] and 0 <= frame < len(FRAMES), "unknown launch or checkpoint")
    return dict(split=name, seed=seed, bucket=b, index=index, frame=frame, scope=scope)


def viable(state, left):
    """Offline diagnostic only. A successful continuation need not follow a greedy order."""
    choices = []
    for a in legal(state[2]):
        (h, v, f), _, end = step(state, a, left)
        if end == "soft" or (not end and f >= minimum_fuel(h, v, left-1)):
            choices.append(a)
    return choices


def trace(flight):
    moves = []
    fatal = None
    for tick, state, mask, a in flight.positions():
        left = 25-tick
        after, _, label = step(state, a, left)
        options = viable(state, left)
        require(bool(options) == (fatal is None), "feasibility changed without a decision")
        if fatal is None and a not in options:
            fatal = tick
        moves.append(dict(tick=tick, state=list(state), after=list(after), mask=mask,
                          action=a, safe=options, end=label))
    require((fatal is None) == flight.landed, "wrong irrecoverable action")
    return dict(moves=moves, terminal=flight.outcome, strict=flight.strict, fatal=fatal)


def divergence(first, second):
    """Return the first different thrust along the still common history."""
    for a, b in zip(first["moves"], second["moves"]):
        require(a["state"] == b["state"] and a["tick"] == b["tick"], "prefix state mismatch")
        if a["action"] != b["action"]:
            return a["tick"]
    require(len(first["moves"]) == len(second["moves"]) and first["terminal"] == second["terminal"],
            "same actions with different terminal")
    return None


def matched(start, policy, word, scope):
    paths = {}
    for j, order in enumerate(ORDERS):
        f = fly(policy, start, TABLES[scope, order])
        require(f.landed == bool(word & (1 << j)), "different registered outcome")
        paths[order] = trace(f)
    return paths


def details(words, paths):
    patient = timeline(word == 63 for word in words)
    differences = {o: divergence(paths["012"], p) for o, p in paths.items()}
    return dict(success_count=[w.bit_count() for w in words], J=list(map(int, patient.hits)),
                S=list(patient.retained),
                losses=list(patient.losses), recoveries=list(patient.recoveries),
                first=patient.first, durable=patient.durable, relative_to_012=differences,
                paths=paths)


def recommended(paths_a, paths_b):
    for order in ORDERS:
        if (paths_a[order]["terminal"] == "soft") != (paths_b[order]["terminal"] == "soft"):
            return order
    return next((order for order in ORDERS if paths_a[order]["terminal"] != "soft"), "012")


def explain(study, training, outcomes, groups, address):
    """The caller supplies a split already checked against its Y-file by replay()."""
    item = selection(address["split"], address["seed"], address["bucket"], address["index"],
                     address.get("frame", 20), address.get("scope", "both"))
    name = item["split"]
    seeds = study.panel[name]["seeds"]
    require(training.name == outcomes.name == name and item["seed"] in seeds, "student outside split")
    j = seeds.index(item["seed"])
    b, i, tick, scope = item["bucket"]-1, item["index"], item["frame"], item["scope"]
    position = BOUNDARIES[b]+i
    start = tuple(groups[b][i])
    require(tuple(address.get("start", start)) == start, "different selected launch")
    item.update(member=j+1, partner=seeds[j ^ 1], start=list(start), step=FRAMES[tick])
    arms = {}
    for a, arm in enumerate(ARMS):
        row = training.rows[arm][j]
        require(row["method"] == arm and row["seed"] == item["seed"], "different case identity")
        frames = checked_frames(row["policy"], study.timer.check)
        policy = Policy(fuel_key(study.original["arms"][arm]["fuel"]), frames[tick])
        words = [six(frame[position], scope) for frame in outcomes.grid[j][a]]
        records = matched(start, policy, words[tick], scope)
        arms[arm] = details(words, records)
    a, b = [arms[k]["paths"] for k in ARMS]
    compared = {order: divergence(a[order], b[order]) for order in ORDERS}
    return dict(selection=item, arms=arms, first_between=compared, order=recommended(a, b),
                outcomes=outcomes.digest.hex())


def unique_failure(study, training, outcomes, groups):
    """First final miss with a unique stored maximizer at every visited state."""
    name = training.name
    for j, seed in enumerate(study.panel[name]["seeds"]):
        policies = {}
        for p, words in enumerate(zip(*(a[-1] for a in outcomes.grid[j]), strict=True)):
            for k, arm in enumerate(ARMS):
                if six(words[k]):
                    continue
                if arm not in policies:
                    frame = checked_frames(training.rows[arm][j]["policy"], study.timer.check)[-1]
                    policies[arm] = Policy(fuel_key(study.original["arms"][arm]["fuel"]), frame)
                bucket = next(b for b in range(5) if p < BOUNDARIES[b+1])
                offset = p-BOUNDARIES[bucket]
                start = tuple(groups[bucket][offset])
                path = fly(policies[arm], start)
                if path.strict:
                    require(not path.landed, "mismatched unique miss")
                    return selection(name, seed, bucket+1, offset), arm
    return None


def prior_address(name, seeds, groups, results, start):
    """Select the first discordant final slot, then the first missed slot, then the first slot."""
    for b, group in enumerate(groups):
        for offset, launch in enumerate(group):
            if tuple(launch) != tuple(start):
                continue
            index = BOUNDARIES[b]+offset
            best = None
            for j, seed in enumerate(seeds):
                words = [six(arm[-1][index]) for arm in results.grid[j]]
                hits = [w == 63 for w in words]
                rank = (hits[0] == hits[1], all(hits), name, j)
                if best is None or rank < best[0]:
                    best = rank, selection(name, seed, b+1, offset)
            return best
    return None


@dataclass
class Examples:
    study: object
    chosen: dict = field(default_factory=dict)
    ranks: dict = field(default_factory=dict)

    def accept(self, training, result, groups, block):
        name = training.name

        def offer(label, rank, address):
            if label in self.ranks and self.ranks[label] <= rank:
                return
            item = explain(self.study, training, result, groups, address)
            self.ranks[label] = rank
            self.chosen[label] = item

        for winner, address in block.examples.items():
            offer(winner+"_only", preference(address), address)
        if "unique_failure" not in self.chosen:
            found = unique_failure(self.study, training, result, groups)
            if found is not None:
                address, arm = found
                offer("unique_failure", (name,), address)
                item = self.chosen["unique_failure"]
                item["strict_arm"] = arm
                paths = item["arms"][arm]["paths"]
                require(all(p["strict"] and p["terminal"] != "soft" and p == paths["012"]
                            for p in paths.values()), "unique failure diverges")
        focus = self.study.plan["secondary"]["prior_coordinates"]
        for i, start in enumerate(focus):
            lookup = prior_address(name, self.study.panel[name]["seeds"], groups, result, start)
            if lookup is not None:
                rank, address = lookup
                offer("prior_"+str(i+1), rank, address)


def show(case, order=None):
    item = case["selection"]
    order = order or case["order"]
    print("1150", item["split"], "seed", item["seed"], "partner", item["partner"],
          "bucket", item["bucket"], "index", item["index"], "start", item["start"])
    print("Step", item["step"], "scope", item["scope"], "order", order,
          "first different thrust between arms", case["first_between"][order])
    for arm in ARMS:
        side = case["arms"][arm]
        paths = side["paths"]
        print(arm, "J", "".join(map(str, side["J"])), "S", "".join(map(str, side["S"])))
        print(" | ".join(k+" "+paths[k]["terminal"] for k in ORDERS))
        print("First thrust different from 012", side["relative_to_012"][order],
              "first irreversible miss", paths[order]["fatal"])
        print("tick  state  mask  thrust  next  terminal  physics permits")
        for row in paths[order]["moves"]:
            print(row["tick"], row["state"], row["mask"], row["action"], row["after"],
                  row["end"], row["safe"])
