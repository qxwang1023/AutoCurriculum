"""Reduce one independently scored split in memory. No writable evidence paths."""
from collections import Counter
from dataclasses import dataclass, field

from ..retention.flight import FULL
from .enrollment import ARMS, WIDTHS, require
from .flights import ALL_SIX, BOUNDARIES
from .patterns import CUTS, EVENTS, N, add_mass, curve, history, intersections, positions, sequence
from .statistics import PERSON, SPLIT, WEIGHTS

KEYS = ("early", "final", "area_J", "area_S")
SCOPES = ("empty", "tie", "both")


@dataclass(slots=True)
class Location:
    """Only signed sufficient totals for coordinate contributions and omissions."""
    start: tuple
    bucket: int
    early: int = 0
    final: int = 0
    area_J: int = 0
    area_S: int = 0
    live_only: int = 0
    peer_only: int = 0

    def pair(self, left, right):
        early = ((left >> CUTS[0]) & 1) - ((right >> CUTS[0]) & 1)
        last = (left >> CUTS[1]) - (right >> CUTS[1])
        self.early += early
        self.final += last
        a, b = history(left), history(right)
        self.area_J += a.area_j - b.area_j
        self.area_S += a.area_s - b.area_s
        self.live_only += last > 0
        self.peer_only += last < 0
        return last


@dataclass(slots=True)
class Margins:
    lanes: list = field(default_factory=lambda: [0]*16)
    joint: dict = field(default_factory=lambda: dict.fromkeys(SCOPES, 0))
    categories: list = field(default_factory=lambda: [0]*8)

    def record(self, word, weight):
        for lane in positions(word):
            self.lanes[lane] += weight
        if word & 1:
            pattern = 0
            for bit, scope in enumerate(SCOPES):
                if word & FULL[scope] == FULL[scope]:
                    self.joint[scope] += weight
                    pattern |= 1 << bit
            # Given that 012 landed, which complete sets of six still land?
            self.categories[pattern] += weight


def cells(groups):
    require(tuple(map(len, groups)) == WIDTHS, "wrong fully paired groups")
    rows = [Location(tuple(start), b) for b, group in enumerate(groups) for start in group]
    require(len(set(row.start for row in rows)) == 355, "duplicate launch")
    return rows


def candidate(name, j, seed, b, offset, cell, words, direction):
    """Prefer a common 012 landing, then a mixed failing arm, then enrollment order."""
    good = 0 if direction > 0 else 1
    other = words[1-good]
    require(words[good] & ALL_SIX == ALL_SIX and other & ALL_SIX != ALL_SIX, "ineligible example")
    common = all(word & 1 for word in words)
    mixed = bool(other & ALL_SIX)
    return dict(split=name, seed=seed, member=j+1, bucket=b+1, index=offset,
                start=list(cell.start), winner=ARMS[good], common_012=common, mixed=mixed)


def preference(item):
    return (not item["common_012"], not item["mixed"], item["split"],
            item["member"], item["bucket"], item["index"])


def student(buckets):
    weighted = curve(add_mass(buckets, WEIGHTS))
    require(weighted["total"] == PERSON, "incomplete member")
    j = weighted["J"]
    first = next((t for t in range(N-2) if min(j[t:t+3])*5 >= PERSON*4), None)
    endings = []
    decline = 0
    for b, hist in enumerate(buckets):
        row = curve(hist)["J"]
        endings.append(row[-1]*WEIGHTS[b]*5)
        decline += (max(row)-row[-1])*WEIGHTS[b]
    require(sum(endings) == 5*j[-1], "unweighted endpoint")
    return dict(early=j[CUTS[0]], final=j[-1], area_J=weighted["area_J"],
                area_S=weighted["area_S"], worst=min(endings), B5=endings[-1],
                decline=decline, first_three=first)


@dataclass(slots=True)
class Section:
    name: str
    people: list
    arms: tuple
    summaries: dict
    buckets: dict
    margins: dict
    points: list
    shared: dict
    raw_overlap: dict
    examples: dict

    def delta(self, key):
        require(self.arms == ARMS, "this measure requires both arms")
        return sum(p["live"][key]-p["peer"][key] for p in self.people)


def reduce_split(name, groups, seeds, grid, arms, guard):
    """Keep one slot paired across time, arms and whole-flight rules."""
    require(arms in (ARMS, ("clock",)) and len(seeds) == len(set(seeds)) == len(grid) == 20,
            "incomplete analysis roster")
    points = cells(groups)
    people, examples = [], {}
    pooled = {k: [Counter() for _ in WIDTHS] for k in arms}
    margins = {k: {tick: Margins() for tick in CUTS} for k in arms}
    pairs = [Counter() for _ in WIDTHS]
    for j, (seed, scores) in enumerate(zip(seeds, grid, strict=True)):
        guard()
        require(len(scores) == len(arms) and all(len(matrix) == N and
                all(len(row) == 355 for row in matrix) for matrix in scores),
                "missing frame or ordered observation")
        member = {k: [Counter() for _ in WIDTHS] for k in arms}
        for p, cell in enumerate(points):
            b = cell.bucket
            weight = WEIGHTS[b]
            codes = []
            last = []
            for k, matrix in zip(arms, scores, strict=True):
                words = [row[p] for row in matrix]
                code = sequence(words)
                member[k][b][code] += 1
                codes.append(code)
                last.append(words[-1])
                for tick in CUTS:
                    margins[k][tick].record(words[tick], weight)
            if arms == ARMS:
                pairs[b][tuple(codes)] += 1
                direction = cell.pair(*codes)
                if direction:
                    item = candidate(name, j, seed, b, p-BOUNDARIES[b], cell, last, direction)
                    key = item["winner"]
                    if key not in examples or preference(item) < preference(examples[key]):
                        examples[key] = item
        person = dict(split=name, seed=seed, member=j+1, dyad=1+j//2)
        for k in arms:
            person[k] = student(member[k])
            for bin_total, individual in zip(pooled[k], member[k], strict=True):
                bin_total.update(individual)
        people.append(person)
    buckets = {k: [curve(row) for row in rows] for k, rows in pooled.items()}
    summaries = {k: curve(add_mass(rows, WEIGHTS)) for k, rows in pooled.items()}
    shared, raw = {}, {}
    if arms == ARMS:
        shared = intersections(add_mass(pairs, WEIGHTS))
        raw = intersections(add_mass(pairs, (1,)*5))
        require(sum(x.final*WEIGHTS[x.bucket] for x in points)
                == summaries["live"]["J"][-1] - summaries["peer"]["J"][-1], "cell contributions")
        require(sum(x.live_only for x in points)+raw["J"][-1] ==
                sum(q["J"][-1] for q in buckets["live"]), "live-only count")
        require(sum(x.peer_only for x in points)+raw["J"][-1] ==
                sum(q["J"][-1] for q in buckets["peer"]), "peer-only count")
    for k in arms:
        summary = summaries[k]
        require(summary["total"] == SPLIT and all(row["total"] == 20*w for row, w in
                zip(buckets[k], WIDTHS, strict=True)), "bucket coverage")
        for field in EVENTS:
            require(summary["events"][field] == sum(r["events"][field]*w for r, w in
                    zip(buckets[k], WEIGHTS, strict=True)), "event normalization")
        for key, amount in zip(KEYS, (summary["J"][CUTS[0]], summary["J"][-1],
                                       summary["area_J"], summary["area_S"]), strict=True):
            require(amount == sum(person[k][key] for person in people), "lost student contributions")
        for tick, block in margins[k].items():
            require(block.joint["both"] == summary["J"][tick] and sum(block.categories) == block.lanes[0],
                    "scope intersection mismatch")
    return Section(name, people, arms, summaries, buckets, margins, points, shared, raw, examples)
