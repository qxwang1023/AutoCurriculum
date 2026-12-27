"""Post hoc identity on the same six endpoint paths and exact per-step probabilities."""
from collections import Counter, defaultdict
import csv
from fractions import Fraction
from io import StringIO

from ..world import step
from .flight import ORDERS, TABLES, eligible, fly
from .paired import PAIRS, SCALE, WEIGHTS, indices, require
from .uniform import DEN, POWERS, Value
from .synchronized import Synchronized

CELLS = ("EE", "ET", "TE", "TT")
UNIT = 6*DEN


def difference(policy, start, guard):
    """Credit each whole-order step with V(before) - V(after). V(end) is binary."""
    value = Value(policy, guard)
    initial = value(start)
    first = None
    credit = Counter()
    opening = changes = 0
    results = []
    opportunities = []
    for order in ORDERS:
        guard()
        path = fly(policy, start, TABLES["both", order])
        results.append(int(path.landed))
        before = initial
        free = 0
        for i, (t, state, mask, action) in enumerate(path.positions()):
            now = value(state, 25-t)*POWERS[i]
            require(now == before, "inconsistent prefix")
            if t == len(path.actions):
                after = DEN*path.landed
            else:
                # The following prefix state is determined by the actual action.
                nxt, _, end = step(state, action, 25-t)
                require(not end, "premature terminal")
                after = value(nxt, 24-t)*POWERS[t]
            increment = now-after
            before = after
            if len(eligible(mask, state[2])) == 1:
                require(increment == 0, "deterministic choice changed expected value")
                continue
            current = "T" if mask else "E"
            free += 1
            if free == 1:
                key = (t, state, mask, current)
                if first is None:
                    first = key
                require(key == first, "first flexible move differs")
                opening += increment
            credit[first[-1]+current] += increment
            changes += increment
        opportunities.append(free)
    require(first and min(opportunities) >= 1 and opening == 0, "unindexed first flexibility")
    require(changes == 6*initial-DEN*sum(results) == sum(credit.values()), "telescoping mismatch")
    if changes:
        require(max(opportunities) >= 2, "a single choice cannot explain a difference")
    return initial, results, first, opportunities, credit


class Breakdown:
    """One derived row per distinct flexible launch, including all zero differences."""

    def __init__(self):
        self.buffer = StringIO(newline="")
        self.writer = csv.writer(self.buffer, lineterminator="\n")
        self.writer.writerow(("panel", "split", "arm", "seed", "bucket", "index0", "h", "v", "fuel",
                              "first_flexible1", "first_type", "first_mask", "n_flexible_by_order",
                              "hits_by_order", "fresh", "whole", "gap", *CELLS, "link"))
        self.counters = defaultdict(Counter)
        self.units = defaultdict(Counter)
        self.proof = defaultdict(Counter)
        self.synchronized = Synchronized()

    def add(self, member, start, bucket, index, make_link, guard):
        v, hits, first, times, credits = difference(member.policy(), start, guard)
        name, arm = member.split, member.arm
        stress = name.startswith("SC")
        if not stress:
            self.synchronized.add(member, start, bucket, index, v, hits, guard)
        gap = sum(credits.values())
        weight = 1 if stress else WEIGHTS[bucket]
        key = name[:2]+"-"+arm+("-h"+str(start[0]) if stress else "")
        check = self.proof[name, arm]
        check["fractional"] += int(0 < v < DEN)
        check["different"] += int(bool(gap))
        check[start[0] if stress else "all"] += gap*weight
        check["n"] += 1
        stats = self.counters[key]
        stats["flexible"] += 1
        stats["repeated"] += int(max(times) >= 2)
        stats["positive"] += int(gap > 0)
        stats["negative"] += int(gap < 0)
        stats["zero"] += int(gap == 0)
        for tag in CELLS:
            self.units[key][tag] += credits[tag] * weight
        # Prefer an order on which more than one nontrivial choice can actually be seen.
        example = ORDERS[times.index(max(times))]
        address = make_link(name, arm, member.seed, bucket, index, "both", example)
        self.writer.writerow((name[:2], name, arm, member.seed, bucket+1, index, *start, first[0],
                              first[-1], first[2], " ".join(map(str, times)), " ".join(map(str, hits)),
                              str(Fraction(v, DEN)), str(Fraction(sum(hits), 6)), str(Fraction(gap, UNIT)),
                              *(str(Fraction(credits[k], UNIT)) for k in CELLS), address))

    def verify(self, name, records, random):
        if name.startswith("SH"):
            self.synchronized.include(name, records, random["arms"])
        for arm, row in records.items():
            proof = self.proof[name, arm]
            source = random["arms"][arm]
            require(proof["n"] == row["checks"].get("changed", 0)
                    and all(proof[k] == source[k] for k in ("fractional", "different")),
                    "different coverage of flexible launches")
            deterministic = [row["hits"][j] for j in indices("both")]
            if name.startswith("SC"):
                for i, h in enumerate((14, 15)):
                    target = source["scores"][i]
                    require(target % DEN == 0 and
                            proof[h] == 6*(target // DEN)-DEN*sum(x[i] for x in deterministic),
                            "incorrect stress probability difference")
            else:
                units = sum(n*w for d in deterministic for n, w in zip(d, WEIGHTS, strict=True))
                require(proof["all"] == 6*source["scores"][0]-DEN*units,
                        "incorrect SH probability difference")

    def result(self, registered):
        effects = {}
        for panel in ("SH", "SC"):
            for a, b in (PAIRS if panel == "SH" else (("joint", "live"),)):
                for metric in (("h14", "h15") if panel == "SC" else (a+"-"+b,)):
                    def key(k):
                        return panel+"-"+k+("-"+metric if panel == "SC" else "")
                    left, right = self.units[key(a)], self.units[key(b)]
                    denom = UNIT*(96 if panel == "SC" else 720*SCALE)
                    data = {k: Fraction(left[k]-right[k], denom) for k in CELLS}
                    require(sum(data.values()) == Fraction(registered[panel][metric]["difference"]),
                            "incorrect fresh-choice component")
                    effects[metric] = {k: str(v) for k, v in data.items()}
        return (dict(post_hoc=True, counts=dict(self.counters), terms=effects,
                     synchronized=self.synchronized.result(registered["SH"])),
                self.buffer.getvalue().encode("utf-8"))
