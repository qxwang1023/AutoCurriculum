"""Post hoc set equivalence. An order subset must agree at every observed slot."""
from ..orders.flight import ORDERS
from ..orders.paired import WEIGHTS
from .flight import SIX, six
from .protocol import ARMS, FOCUS, FRAMES, MECHANISM, SH, SIZES, require
from .statistics import DEN, PEOPLE


def names(mask):
    return [order for j, order in enumerate(ORDERS) if mask & (1 << j)]


def smallest(patterns, width=6):
    """Find the smallest nonempty subsets that exclude every partial success.

    A subset c produces a false positive on pattern m iff every bit of c is
    present in m. Neither the all-zero nor the all-one row constrains c.
    """
    full = (1 << width)-1
    present = set(patterns)
    require(all(type(m) is int and 0 <= m <= full for m in present), "bad success set")
    present.difference_update((0, full))
    valid = [c for c in range(1, full+1) if all(c & m != c for m in present)]
    n = min(map(int.bit_count, valid))
    return [c for c in valid if c.bit_count() == n]


def extras(rows, subset):
    require(type(subset) is int and 1 <= subset <= SIX, "bad order subset")
    count = units = 0
    for mask, n, mass in rows:
        if mask != SIX and mask & subset == subset:
            count += n
            units += mass
    return [count, units]


def build(arms):
    return {a: [Frame() for _ in FRAMES] for a in arms}


class Frame:
    """Only a 64-cell frequency table and one locator survive this reduction."""

    def __init__(self):
        self.hist = [[0, 0] for _ in range(SIX+1)]
        self.exception = None

    def tally(self, code, weight, loc, arm, t, failure, scope):
        cell = self.hist[code]
        cell[0] += 1
        cell[1] += weight
        if code < SIX and code & 32 and self.exception is None:
            name, seed, b, i, start = loc
            self.exception = dict(split=name, seed=seed, b=b+1, i=i, start=list(start), arm=arm,
                                  frame=failure, order="210", scope=scope, evaluated=t)

    def result(self, arm, t, kind, scope, slots, denominator, forecast=None):
        hist = [[m, n, w] for m, (n, w) in enumerate(self.hist) if n]
        require(sum(n for _, n, _ in hist) == slots and sum(w for _, _, w in hist) == denominator,
                "incomplete subset frequencies")
        extra = [extras(hist, 1 << j) for j in range(6)]
        require(bool(extra[-1][0]) == (self.exception is not None), "exception coverage")
        observed = self.hist[SIX]
        if forecast is not None:
            require(observed[1] == forecast, "all-order count differs from sealed reduction")
        return dict(arm=arm, steps=FRAMES[t], metric=kind, scope=scope, hist=hist, extra=extra,
                    smallest=smallest(m for m, _, _ in hist), first_210=self.exception,
                    joint=observed, denominator=denominator, slots=slots)


def pool(rows, label):
    """Union the partial patterns. A common subset must work in all the rows."""
    require(rows, "empty subset panel")
    patterns = sorted({m for r in rows for m, _, _ in r["hist"] if 0 < m < SIX})
    return dict(panel=label, metric=rows[0]["metric"], scope=rows[0]["scope"],
                cells=len(rows), partial=patterns, smallest=smallest(patterns),
                extra_210=sum(r["extra"][-1][0] for r in rows))


class OrderSets:
    """Intersect success sets over time before asking about order shortcuts."""

    def __init__(self):
        ordinary = list(ARMS["SH"])
        challenge = [f"{a}_{s[0]}" for a in ARMS["SC"] for s in FOCUS]
        self.labels = ordinary + challenge
        self.joint = {kind: build(self.labels) for kind in ("J", "S")}
        self.alternate = {scope: {a: {t: Frame() for t in MECHANISM} for a in ordinary[:2]}
                          for scope in ("empty", "tie")}
        self.challenge = None

    def observe(self, name, seed, b, i, start, words, paths):
        loc = name, seed, b, i, start
        ordinary = name in SH
        weight = WEIGHTS[b] if ordinary else 1
        if not ordinary and self.challenge is None and paths[0].hits[-1] and not paths[1].hits[-1]:
            code = six(words[1][-1])
            self.challenge = dict(split=name, seed=seed, b=b+1, i=i, start=list(start),
                                  arm="joint", frame=20, order=names(SIX ^ code)[0], scope="both")
        for arm, history, path in zip(ARMS[name[:2]], words, paths, strict=True):
            label = arm if ordinary else f"{arm}_{start[0]}"
            series, duration = self.joint["J"][label], self.joint["S"][label]
            suffix = SIX
            failure = None
            for t in range(len(FRAMES)-1, -1, -1):
                word = history[t]
                mask = (word & 1) | ((word >> 10) & 62)
                suffix &= mask
                if mask != SIX:
                    failure = t
                if (mask == SIX) != path.hits[t] or (suffix == SIX) != path.retained[t]:
                    require(False, "order set and timeline disagree")
                series[t].tally(mask, weight, loc, arm, t, t, "both")
                duration[t].tally(suffix, weight, loc, arm, t, failure, "both")
            if ordinary and arm != "clock":
                for scope, collection in self.alternate.items():
                    for t, frame in collection[arm].items():
                        frame.tally(six(history[t], scope), weight, loc, arm, t, t, scope)

    def finish(self, data):
        results, pools = [], []
        ordinary = ARMS["SH"]
        count = PEOPLE * sum(SIZES)
        for kind, series in self.joint.items():
            group = []
            for label, frames in series.items():
                for t, item in enumerate(frames):
                    if label in ordinary:
                        field = ("clock_" if label == "clock" else "") + kind
                        expected = data["curves"][t][field]["a" if label == "live" else "b"]
                        row = item.result(label, t, kind, "both", count, DEN, expected)
                        if kind == "J":
                            old = data["margins"][t]["ordered"][ordinary.index(label)]
                            new = [expected+x[1] for x in row["extra"]]
                            require(old == new, "set frequencies disagree with 031 margins")
                    else:
                        key = label + ("_S" if kind == "S" else "")
                        expected = data["sc"]["curves"][t][key]
                        n = data["sc"]["denominator"]
                        row = item.result(label, t, kind, "both", n, n, expected)
                    group.append(row)
            for key, labels in [(x, [x]) for x in self.labels] + [
                    ("SH_pair", ordinary[:2]), ("SH_all", ordinary), ("SC_all", self.labels[3:])]:
                rows = [r for r in group if r["arm"] in labels]
                pools.append(pool(rows, key))
                pools.append(pool([r for r in rows if r["steps"] == FRAMES[-1]], key+"_end"))
            results.extend(group)
        for scope, collection in self.alternate.items():
            for j, t in enumerate(MECHANISM):
                pair = [frames[t].result(arm, t, "J", scope, count, DEN)
                        for arm, frames in collection.items()]
                gap = pair[0]["joint"][1]-pair[1]["joint"][1]
                require(gap == data["mechanisms"][j]["single"][scope]["delta"],
                        "set frequencies disagree with single interventions")
                pools.append(pool(pair, "SH_pair_"+str(FRAMES[t])))
                results.extend(pair)
        return dict(rows=results, common=pools)
