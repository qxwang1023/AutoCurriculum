"""Streaming descriptive analyses. Never retain a second copy of the policy observations."""
from collections import Counter, defaultdict

from ..orders.flight import ORDERS
from ..orders.paired import SCALE, WEIGHTS, signs
from .flight import FULL, six
from .protocol import ARMS, FRAMES, MECHANISM, SH, SIZES, require
from .sensitivity import concentration, coordinate_checks, describe_omissions, sparse
from .statistics import DEN, PEOPLE

NAMES = ARMS["SH"]
TIMES = ("first", "first_loss", "last_loss", "first_recovery", "durable")
FINAL_GROUPS = ("neither", "peer_only", "live_only", "both")
EARLIER = ("live", "same", "peer")


def area(t):
    return 0 if t is None else 40 if t == 0 else 41-2*t


def profile(word):
    """012 success followed by empty, tie and common-order intersection indicators."""
    return str(word & 1) + "".join(str(int((word & FULL[s]) == FULL[s])) for s in ("empty", "tie", "both"))


def address(name, seed, b, i, start, arm, frame, order):
    return dict(split=name, seed=seed, b=b+1, i=i, start=list(start), arm=arm,
                frame=frame, order=order, scope="both")


def missing_order(word):
    return next(o for j, o in enumerate(ORDERS) if not (six(word) & (1 << j)))


def new_student(name, seed):
    return dict(split=name, seed=seed, rates=[0, 0, 0], single=[0]*6, area_S=0,
                slots=0, live_only=0, peer_only=0, addresses={})


def new_cell(start):
    return dict(start=start, early=0, final=0)


def reversals(rows):
    def category(net, six_margins):
        require(len(six_margins) == 6, "marginal inventory")
        if all(net*m < 0 for m in six_margins):
            return "opposite_all"
        if any(net*m < 0 for m in six_margins):
            return "opposite_some"
        if net == 0 and any(six_margins):
            return "intersection_tie"
        if net and not any(six_margins):
            return "marginal_ties"
        return "other"
    groups, examples = Counter(), {}
    for who, net, ordered in rows:
        kind = category(net, ordered)
        groups[kind] += 1
        examples.setdefault(kind, dict(id=who, intersection=net, ordered=ordered))
    return {"counts": dict(groups), "first": examples}


class Diagnostics:
    """Consume checked SH positions in registered order. Keep aggregates and addresses only."""

    def __init__(self):
        self.people = {}
        self.locations = {key: {} for key in SH}
        self.ranks, self.examples, self.local_ranks = {}, {}, {}
        self.transitions = {a: {k: [[0, 0] for _ in range(22)] for k in TIMES} for a in NAMES}
        self.groups = {g: [0, 0, 0] for g in FINAL_GROUPS}
        self.timing = {g: [0, 0, 0] for g in EARLIER}
        self.profiles = defaultdict(lambda: [0, 0])
        self.paired = defaultdict(lambda: [0, 0])
        self.early_followup = defaultdict(lambda: [0, 0])
        self.paired_onset = defaultdict(lambda: [0, 0])

    def prefer(self, label, rank, item):
        if label not in self.ranks or rank < self.ranks[label]:
            self.ranks[label] = rank
            self.examples[label] = item

    def record_times(self, arm, path, weight):
        markers = (path.first, path.losses[0] if path.losses else None,
                   path.losses[-1] if path.losses else None,
                   path.recoveries[0] if path.recoveries else None, path.durable)
        for label, tick in zip(TIMES, markers, strict=True):
            row = self.transitions[arm][label][21 if tick is None else tick]
            row[0] += 1
            row[1] += weight

    def example(self, key, person, loc, words, paths, last):
        if last:
            tag, loser = ("help", 1) if last > 0 else ("harm", 0)
            word = words[loser][-1]
            rank = (not (word & 1), not six(word))
            item = address(*loc, NAMES[loser], 20, missing_order(word))
            self.prefer(tag, rank, item)
            if (key, tag) not in self.local_ranks or rank < self.local_ranks[key, tag]:
                self.local_ranks[key, tag] = rank
                person["addresses"][tag] = item
        for n, path in enumerate(paths[:2]):
            if path.losses:
                frame = path.losses[-1]
                name = "recovered" if path.durable is not None else "lost"
                order = missing_order(words[n][frame])
                self.prefer(name, (-frame, n), address(*loc, NAMES[n], frame, order))
        a, b = (six(w[3]) for w in words[:2])
        before, after = (a & 1) - (b & 1), (a >> 5) - (b >> 5)
        if after > before:
            self.prefer("early", (before, -after), address(*loc, "live", 3, "210"))
        if loc[-1] == (15, 1, 6):
            self.prefer("focus", (-last,), address(*loc, "live", 20, "201"))

    def observe(self, name, seed, b, i, start, words, paths):
        require(name in self.locations and len(words) == len(paths) == 3, "non-SH diagnostics")
        key = (name, seed)
        if key not in self.people:
            self.people[key] = new_student(name, seed)
        person = self.people[key]
        require(person["slots"] == sum(SIZES[:b]) + i, "out of order launch")
        person["slots"] += 1
        group = self.locations[name]
        if (b, i) not in group:
            group[b, i] = new_cell(start)
        cell = group[b, i]
        require(cell["start"] == start, "misaligned launches")
        weight = WEIGHTS[b]
        a, p, c = (path.hits[-1] for path in paths)
        net = a-p
        cell["final"] += net
        cell["early"] += paths[0].hits[3]-paths[1].hits[3]
        for j, path in enumerate(paths):
            self.record_times(NAMES[j], path, weight)
            person["rates"][j] += weight*path.hits[-1]
        person["live_only"] += int(net > 0)
        person["peer_only"] += int(net < 0)
        x, y = (six(arm[-1]) for arm in words[:2])
        for j in range(6):
            person["single"][j] += weight*(((x >> j) & 1) - ((y >> j) & 1))
        contribution = weight * (area(paths[0].durable) - area(paths[1].durable))
        person["area_S"] += contribution
        self._contribute(self.groups[FINAL_GROUPS[2*a+p]], weight, contribution)
        if a and p:
            label = "live" if contribution > 0 else "peer" if contribution < 0 else "same"
            self._contribute(self.timing[label], weight, contribution)
        for t in MECHANISM:
            arm_profiles = [profile(row[t]) for row in words[:2]]
            for arm, code in zip(NAMES[:2], arm_profiles, strict=True):
                self._contribute(self.profiles[FRAMES[t], arm, code], weight)
            self._contribute(self.paired[FRAMES[t], *arm_profiles], weight)
        outcome = tuple(int(pt.hits[3]) for pt in paths[:2]) + (int(a), int(p))
        self._contribute(self.early_followup[outcome], weight)
        for metric in ("first", "durable"):
            u, v = (getattr(path, metric) for path in paths[:2])
            # Frame 21 is an export code for the unobserved event, never an imputed time.
            self._contribute(self.paired_onset[metric, 21 if u is None else u,
                                               21 if v is None else v], weight)
        self.example(key, person, (name, seed, b, i, start), words, paths, net)

    @staticmethod
    def _contribute(row, weight, contribution=None):
        row[0] += 1
        row[1] += weight
        if contribution is not None:
            row[2] += contribution

    def account(self, data):
        size = PEOPLE * sum(SIZES)
        require(len(self.people) == PEOPLE and all(p["slots"] == 355 for p in self.people.values()),
                "incomplete student histories")
        for name, hist in self.transitions.items():
            for items in hist.values():
                require(sum(row[0] for row in items) == size and sum(row[1] for row in items) == DEN,
                        "missing transition times")
            require(hist["durable"][-1][0] == data["events"][name]["unattained"]["total"],
                    "wrong unattained count")
            require(hist["first"][-1][0] == data["events"][name]["never"]["total"],
                    "wrong never count")
            for t, row in enumerate(data["curves"]):
                key, field = ("clock_S", "b") if name == "clock" else ("S", "a" if name == "live" else "b")
                require(sum(x[1] for x in hist["durable"][:t+1]) == row[key][field],
                        "retained curve does not match first durable times")
        require(sum(n[0] for n in self.groups.values()) == size, "discordance coverage")
        require(sum(n[2] for n in self.groups.values()) == data["areas"]["S"]["delta"],
                "coverage area decomposition")
        require(list(map(sum, zip(*self.timing.values(), strict=True))) == self.groups["both"],
                "common success timing")
        for label, counts in self.groups.items():
            column = {"live_only":"a_only", "peer_only":"b_only"}.get(label, label)
            require(counts[:2] == [data["unweighted_counts"]["J"][column], data["primary"][column]],
                    "discordant pairs do not balance")
        for t in MECHANISM:
            entries = [v for k, v in self.paired.items() if k[0] == FRAMES[t]]
            require(sum(v[0] for v in entries) == size and sum(v[1] for v in entries) == DEN,
                    "incomplete intervention profiles")
        require(sum(x[1] for x in self.early_followup.values()) == DEN, "incomplete follow-up")
        for metric in ("first", "durable"):
            for j, arm in enumerate(NAMES[:2]):
                counts = [[0, 0] for _ in range(22)]
                for (name, *point), (slots, units) in self.paired_onset.items():
                    if name == metric:
                        counts[point[j]][0] += slots
                        counts[point[j]][1] += units
                require(counts == self.transitions[arm][metric], "paired timing margin")

    def students(self, data):
        people = list(self.people.values())
        ids = [[p["split"], p["seed"]] for p in people]
        deltas = [p["rates"][0]-p["rates"][1] for p in people]
        split_rows = []
        for j, name in enumerate(SH):
            start = j*20
            group = people[start:start+20]
            d = sum(deltas[start:start+20])
            require(all(p["split"] == name for p in group) and d == data["primary"]["split"][j],
                    "student totals and split disagree")
            require(sum(p["area_S"] for p in group) == data["areas"]["S"]["split"][j],
                    "student retention areas and split disagree")
            margins = list(map(sum, zip(*(p["single"] for p in group), strict=True)))
            split_rows.append((name, d, margins))
        details = dict(students=concentration(deltas, ids),
                       splits=concentration(data["primary"]["split"], list(SH)),
                       perfect={arm: sum(p["rates"][i] == SCALE for p in people)
                                for i, arm in enumerate(NAMES)},
                       all_starts=dict(Counter(FINAL_GROUPS[2*int(p["rates"][0] == SCALE)
                                                            + int(p["rates"][1] == SCALE)]
                                              for p in people)),
                       mixed=dict(Counter(FINAL_GROUPS[2*int(p["live_only"] > 0)
                                                       + int(p["peer_only"] > 0)]
                                         for p in people)),
                       area_signs=signs([p["area_S"] for p in people]),
                       split_reversals=reversals(split_rows),
                       student_reversals=reversals(zip(ids, deltas, (p["single"] for p in people), strict=True)))
        require(details["students"]["total"] == details["splits"]["total"] == data["primary"]["delta"],
                "signed student contributions")
        for term, tag in (("negative", "harm"), ("positive", "help")):
            first = details["students"][term]["first"]
            if first:
                self.examples["student_"+tag] = self.people[tuple(first)]["addresses"][tag]
            name = details["splits"][term]["first"]
            if name:
                choices = [p for p in people if p["split"] == name and tag in p["addresses"]]
                pick = min if term == "negative" else max
                person = pick(choices, key=lambda p: p["rates"][0]-p["rates"][1])
                self.examples["split_"+tag] = person["addresses"][tag]
        return people, details

    def finish(self, timer, data, spec):
        with timer.batch():
            self.account(data)
            people, influence = self.students(data)
        with timer.batch():
            coords = coordinate_checks(self.locations, data["primary"]["split"],
                                       data["curves"][3]["J"]["split"], timer.check)
            omissions = describe_omissions(coords, spec["focus"])
        with timer.batch():
            thinning, draws = sparse(self.locations, spec["sparse"], timer.check)
        with timer.batch():
            def table(source):
                return [[*keys, *values] for keys, values in sorted(source.items())]
            detail = dict(examples=self.examples, attainment=self.transitions,
                          final_groups=self.groups, common_timing=self.timing,
                          profiles=table(self.profiles), paired_profiles=table(self.paired),
                          early_followup=table(self.early_followup), paired_onset=table(self.paired_onset),
                          influence=influence,
                          omit=omissions, sparse=thinning)
            return detail, people, coords, draws
