"""Exploratory height paths on common launches. Observe only completed six-order results.

Each of the 98 anchors occurs at every height 17 to 24 for the *same* learner. One
comparison holds initial fuel fixed. The other holds fuel above the minimum fixed.
They share a common reference weight assigned at 24, even when a fuel bucket changes.
"""

from collections import defaultdict
from math import lcm

from ..replication.enrollment import require
from .capacity import ARMS

HEIGHTS = tuple(range(17, 25))
SPEEDS = tuple(range(-4, 2))
MODES = ("fuel", "slack")
WIDTHS = (14, 30, 24, 18, 12)
WEIGHTS = tuple(lcm(*WIDTHS)//w for w in WIDTHS)


def design(groups):
    """Infer the support only from the double-checked grids. No policy input."""
    levels = defaultdict(list)
    keys = {}
    require(set(groups) == {"bridge", "high"}, "height comparison requires both grids")
    for label, buckets in groups.items():
        require(len(buckets) == 5 and all(buckets), "missing launch bucket")
        for j, starts in enumerate(buckets):
            for state in starts:
                h, v, f = state
                require(h in HEIGHTS and v in SPEEDS and 0 <= f <= 24 and state not in keys
                        and (h < 21) == (label == "bridge"), "unknown or duplicate matched state")
                levels[h, v].append(f)
                keys[state] = j
    require(len(keys) == 809 and len(levels) == 48, "changed common support")
    need = {pair: min(values) for pair, values in levels.items()}
    for pair, values in levels.items():
        require(sorted(values) == list(range(need[pair], 25)), "noncontiguous fuel range")
        for f in values:
            require(keys[(*pair, f)] == sum(f-need[pair] < cut for cut in (14, 9, 5, 2)),
                    "different slack bucket")
    require(all(need[24, v] == max(need[h, v] for h in HEIGHTS) for v in SPEEDS),
            "height 24 no longer defines the common support")
    references = [[] for _ in WIDTHS]
    for v in SPEEDS:
        for f in range(need[24, v], 25):
            slack = f - need[24, v]
            fixed = tuple((h, v, f) for h in HEIGHTS)
            adjusted = tuple((h, v, need[h, v]+slack) for h in HEIGHTS)
            j = keys[24, v, f]
            require(fixed[-2:] == adjusted[-2:] and all(x in keys for x in fixed)
                    and all(keys[x] == j for x in adjusted), "changed anchor alignment")
            references[j].append((fixed, adjusted))
    require(tuple(map(len, references)) == WIDTHS, "wrong common-support denominators")
    return keys, references


def reduce_paths(cells, count, denominator):
    """The low bit is height 17. A failure followed by a success is an upward reversal."""
    require(len(cells) == 256 and all(len(row) == 2 and all(type(x) is int and x >= 0 for x in row)
                                      for row in cells)
            and list(map(sum, zip(*cells, strict=True))) == [count, denominator], "incomplete path histogram")
    heights = []
    for i, h in enumerate(HEIGHTS):
        transitions = [0, 0, 0, 0]
        hits = 0
        for path, (_, mass) in enumerate(cells):
            hits += ((path >> i) & 1)*mass
            if i:
                transitions[(path >> (i-1)) & 3] += mass
        row = dict(height=h, success=hits)
        if i:
            # bits are ordered lower height first. 01 as an integer encodes pass then fail.
            neither, lost, gained, both = transitions
            require(sum(transitions) == denominator and both+lost == heights[-1]["success"]
                    and both+gained == hits, "lost paired transitions")
            row.update(lost=lost, gained=gained)
        heights.append(row)
    # 0, 1, 3, 7, ..., 255 are the nine paths with no fail-to-pass step.
    falling = sum(cells[2**i-1][1] for i in range(1, 8))
    never, always = cells[0][1], cells[-1][1]
    reversal = sum(mass for m, (_, mass) in enumerate(cells)
                   if any((m >> j) & 3 == 2 for j in range(7)))
    require(never+always+falling+reversal == denominator, "height pattern partition failed")
    return dict(paths=cells, heights=heights, never=never, always=always,
                falls_once=falling, any_rise=reversal)


class Matched:
    """Buffer two binary outcomes per launch for one student and discard them on completion."""

    def __init__(self, groups):
        self.keys, self.design = design(groups)
        self.current = {}
        self.people = set()
        self.seed = None
        self.hist = {mode: {a: [[0, 0] for _ in range(256)] for a in ARMS} for mode in MODES}
        self.pairs = {mode: [[0]*4 for _ in HEIGHTS] for mode in MODES}

    def begin(self, seed):
        require(self.seed is None and not self.current and type(seed) is int and seed not in self.people,
                "new or duplicate student during height comparison")
        self.seed = seed

    def observe(self, bucket, state, marks, trips=None, losses=None):
        require(self.seed is not None and state in self.keys and bucket == self.keys[state]
                and state not in self.current and len(marks) == 2
                and all(type(m) is int and 0 <= m <= 63 for m in marks), "invalid height observation")
        self.current[state] = (marks[0] == 63) + 2*(marks[1] == 63)

    def end(self, seed):
        require(self.seed is not None and self.seed == seed and self.current.keys() == self.keys.keys(),
                "unpaired student or missing height")
        for weight, anchors in zip(WEIGHTS, self.design, strict=True):
            for anchor in anchors:
                for mode, states in zip(MODES, anchor, strict=True):
                    x = y = 0
                    for i, start in enumerate(states):
                        status = self.current[start]
                        self.pairs[mode][i][status] += weight
                        x |= (status & 1) << i
                        y |= (status >> 1) << i
                    for side, word in zip(ARMS, (x, y), strict=True):
                        cell = self.hist[mode][side][word]
                        cell[0] += 1
                        cell[1] += weight
        self.people.add(self.seed)
        self.seed = None
        self.current.clear()

    def finish(self, bridge, high, *, people=720):
        require(len(self.people) == people > 0 and not self.current and self.seed is None
                and set(bridge) | set(high) == set(self.keys) and not set(bridge) & set(high),
                "incomplete paired height profiles")
        positions = sum(WIDTHS)*people
        denominator = 5*lcm(*WIDTHS)*people
        out = dict(reference=24, widths=list(WIDTHS), people=people, anchors=positions, denominator=denominator)
        # Independently recover every paired marginal from coordinate counts.
        observations = {**bridge, **high}
        for index, mode in enumerate(MODES):
            sides = {s: reduce_paths(self.hist[mode][s], positions, denominator) for s in ARMS}
            for i in range(8):
                expected = [0]*4
                for j, anchors in enumerate(self.design):
                    for path in anchors:
                        point = observations[path[index][i]]
                        a, b, both = point.live, point.peer, point.both
                        require(point.n == people and 0 <= both <= min(a, b) and a+b-both <= people,
                                "mismatched height coordinate")
                        for k, value in enumerate((people-a-b+both, a-both, b-both, both)):
                            expected[k] += value*WEIGHTS[j]
                require(sum(expected) == denominator and expected == self.pairs[mode][i]
                        and expected[1]+expected[3] == sides["live"]["heights"][i]["success"]
                        and expected[2]+expected[3] == sides["peer"]["heights"][i]["success"],
                        "mismatched height totals")
            out[mode] = dict(**sides, paired=self.pairs[mode])
        require(out["fuel"]["paired"][-2:] == out["slack"]["paired"][-2:],
                "reference heights must agree under either alignment")
        return out
