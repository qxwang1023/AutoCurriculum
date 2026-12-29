"""Independent checks of pre-decision visits and the example selection rule.

A practice observer holds only one reconstructed split. It receives the paid
episode log and practice tasks after the learner process exits. A different
consumer joins it to the frozen-policy outcomes after the commitment check.
"""
from collections import Counter
from itertools import product


def check(valid, message):
    if not valid:
        raise ValueError(message)


def row_key(point):
    h, v, f = point
    if f < 4:
        return point
    slack = f*f+4*f+3-4*h-2*v*v
    return h, v, 4+int(slack >= 0)


def states(records, practice):
    """Integrate the action text without invoking the project simulator."""
    seen = set()
    steps = 0
    for j, (b, index, moves, outcome) in enumerate(records):
        h, v, f = practice[b][index]
        stop = ""
        for tick, thrust in enumerate(moves, 1):
            check(not stop and thrust in "012" and int(thrust) <= f, "illegal practice continuation")
            seen.add((h, v, f))
            steps += 1
            f -= int(thrust)
            v += int(thrust)-1
            h += v
            if h < 1:
                stop = "crash" if v < -1 else "soft"
            elif h > 40:
                stop = "escape"
            elif tick == 24:
                stop = "timeout"
        check(moves and outcome == stop and (stop or j+1 == len(records)), "practice terminal")
    return steps, seen


class Footprints:
    def __init__(self):
        self.entries = {}

    def add(self, raw, practice):
        key = raw["seed"], raw["method"]
        check(key not in self.entries and key[1] in ("live", "peer"), "repeated practice identity")
        steps, seen = states(raw["records"], practice)
        last = raw["snapshots"][-1]
        allocated = {tuple(r[:3]) for r in last["q"]}
        check(steps == raw["steps"] == last["step"] == 40000
              and len(allocated) == len(last["q"]) and set(map(row_key, seen)) == allocated,
              "paid visits and final table disagree")
        self.entries[key] = seen, allocated

    def kinds(self, seed, arm, launches):
        seen, allocated = self.entries.pop((seed, arm))
        return ["exact" if s in seen else "alias" if row_key(s) in allocated else "absent"
                for s in launches]


class Exposure:
    def __init__(self):
        levels = ("exact", "alias", "absent")
        self.groups = dict(visits=["/".join(pair) for pair in product(levels, repeat=2)],
                           tape=["padded", "partner_only", "neither_padded"],
                           member_order=["first", "second"])
        self.slots, self.mass = Counter(), Counter()
        self.tails, self.people = Counter(), Counter()

    def add(self, member, seed, tails, seen, launches, outcomes, weights):
        left, right = [seen.kinds(seed, arm, launches) for arm in ("live", "peer")]
        tail = tails[member]
        group = "padded" if tail else "partner_only" if tails[member ^ 1] else "neither_padded"
        self.tails[group] += tail
        self.people[group] += 1
        position = "second" if member % 2 else "first"
        for a, b, p, q, w in zip(left, right, *outcomes, weights, strict=True):
            for label in (a+"/"+b, group, position):
                self.slots[label, p, q] += 1
                self.mass[label, p, q] += w

    def compare(self, report):
        for name, labels in self.groups.items():
            records = report[name]
            check(sorted(r["label"] for r in records) == sorted(labels), "missing exposure group")
            for record in records:
                label = record["label"]
                for unit, data in (("slots", self.slots), ("mass", self.mass)):
                    values = dict(shared=data[label, True, True], neither=data[label, False, False],
                                  live_only=data[label, True, False], peer_only=data[label, False, True])
                    expected = dict(values, total=sum(values.values()),
                                    delta=values["live_only"]-values["peer_only"])
                    check(record[unit] == expected, "exposure differs for "+label+" "+unit)
                if name == "tape":
                    check(self.people[label] == record["students"] and self.tails[label] == record["tail_steps"],
                          "different number of recipients or extended steps")
        check(sum(self.people.values()) == 720 and sum(self.slots.values()) == 3*255600,
              "missing exposure slots")


class Selections:
    """Resolve ties by first occurrence in the natural data stream."""

    def __init__(self, prior):
        check(len(prior) == 3 and len(set(map(tuple, prior))) == 3, "prior coordinates")
        self.labels = {tuple(pt): "prior_"+str(j) for j, pt in enumerate(prior, 1)}
        self.best = {}
        self.regional = {}
        self.unique_arm = None

    def offer(self, key, rank, address):
        if key not in self.best or self.best[key][0] > rank:
            self.best[key] = rank, address
        if key in ("live_only", "peer_only"):
            group = self.regional[address["split"]]
            leader = key.split("_")[0]
            if leader not in group or group[leader][0] > rank:
                group[leader] = rank, address

    def member(self, name, number, seed, starts, locations, results, masks, misses):
        self.regional.setdefault(name, {})
        for j, (point, (b, i), live, peer, live_word, peer_word) in enumerate(
                zip(starts, locations, *results, *masks, strict=True)):
            if live == peer and point not in self.labels and j not in misses:
                continue
            item = dict(split=name, seed=seed, member=number, start=list(point), bucket=b+1, index=i)
            if point in self.labels:
                rank = 0 if live != peer else (2 if live else 1)
                self.offer(self.labels[point], rank, item)
            if live != peer:
                winner = "live" if live else "peer"
                common = (live_word & peer_word & 1) != 0
                mixed = (peer_word if live else live_word) != 0
                detail = dict(item, winner=winner, common_012=common, mixed=mixed)
                self.offer(winner+"_only", (not common, not mixed), detail)
            if j in misses and self.unique_arm is None:
                arm = misses.index(j)
                check(masks[arm][j] == 0, "the unambiguous failure passes an order")
                self.unique_arm = ("live", "peer")[arm]
                self.offer("unique_failure", 0, item)

    def compare(self, report):
        regional = {name: {k: entry[1] for k, entry in choices.items()}
                    for name, choices in self.regional.items()}
        check(report["by_split"] == regional, "different selected split examples")
        actual = report["examples"]
        check(self.best.keys() == actual.keys(), "missing example class")
        for key, (_, expected) in self.best.items():
            item = actual[key]["selection"]
            check(all(item[k] == v for k, v in expected.items() if k not in ("common_012", "mixed", "winner"))
                  and item["step"] == 40000 and item["scope"] == "both",
                  "different example selection "+key)
        if self.unique_arm is not None:
            check(actual["unique_failure"]["strict_arm"] == self.unique_arm, "ambiguous failure witness")
