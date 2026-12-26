"""Diagnostic only. Calculate influence by removing one launch everywhere at once."""
from collections import Counter
from fractions import Fraction

from .registry import CHALLENGE


MAPPING = {"end": 0, "firm": 1, "strict": 2, "path": 3, "auc": 4}


def contributions(result):
    """Count units, excluding no student. The area uses forty half-windows."""
    failures = {(e["b"], e["i"]) for e in result["errors"] if e["kind"] == "strict"}
    for b, flags in enumerate(result["curve"][-1]["bits"]):
        windows = [step["bits"][b] for step in result["curve"]]
        for i, sequence in enumerate(zip(*windows, strict=True)):
            won = int(flags[i])
            firm = won and (b, i) not in result["missing"]
            path = won and b == 4 and all(c in "124" for c in result["flights"][-1][i])
            area = 2*sequence.count("1")-won-int(sequence[0])
            yield b, i, (won, int(firm), int((b, i) in failures), int(path), area)


def divided(numerator, panel_size, students, width, metric):
    """Change = (total minus width times removed count) / width / (width-1)."""
    if width < 2:
        raise ValueError("cannot remove the only observation")
    buckets = 1 if metric == "path" else 5
    units = 40 if metric == "auc" else 1
    return Fraction(numerator, panel_size*students*width*(width-1)*units*buckets)


def influence(overall, changes):
    if not changes:
        raise ValueError("no physical launches for sensitivity check")
    def extreme(select):
        by = select(changes, key=changes.get)
        return dict(launch=list(by), change=float(changes[by]), remaining=float(overall+changes[by]))

    return dict(n=len(changes), low=extreme(min), high=extreme(max),
                positive=sum(v > -overall for v in changes.values()),
                tied=sum(v == -overall for v in changes.values()),
                negative=sum(v < -overall for v in changes.values()))


class Removal:
    def __init__(self, methods):
        self.totals = {m: {} for m in methods}
        self.counts = Counter()
        self.pools = {}

    def add(self, name, method, pool, result):
        self.pools.setdefault(name, pool)
        self.counts[method, name] += 1
        panel = self.totals[method]
        if name not in panel:
            panel[name] = [[[0]*len(bucket) for bucket in pool] for _ in MAPPING]
        dest = panel[name]
        for b, i, values in contributions(result):
            for j, value in enumerate(values):
                dest[j][b][i] += value

    def remove(self, timer, report, cfg):
        if report["panel"] != "SH" or list(self.pools) != list(cfg["splits"]):
            raise ValueError("removal is defined only for complete, unconditioned SH")
        n = len(self.pools)
        students = len(next(iter(cfg["splits"].values())))
        by_origin = {}
        for name, pool in self.pools.items():
            for b, bucket in enumerate(pool):
                for start in bucket:
                    origin = tuple(start)
                    if origin not in by_origin:
                        by_origin[origin] = dict(bucket=b, size=len(bucket), occurrences=0)
                    d = by_origin[origin]
                    if d["bucket"] != b or d["size"] != len(bucket):
                        raise ValueError("physical launch changed buckets")
                    d["occurrences"] += 1
        by_test = {}
        for left, right, metric in report["tests"]:
            timer.between()
            key = left+"-"+right
            summary = report["effects"][key][metric]
            baseline = Fraction(summary["exact_mean"])
            k = MAPPING[metric]
            sign = Counter()
            check = Fraction(0)
            for name, pool in self.pools.items():
                if self.counts[left, name] != students or self.counts[right, name] != students:
                    raise ValueError("missing launch contributions")
                for b, bucket in enumerate(pool):
                    if metric == "path" and b != 4:
                        continue
                    a = self.totals[left][name][k][b]
                    c = self.totals[right][name][k][b]
                    total = sum(a)-sum(c)
                    size = len(bucket)
                    check += divided(total*(size-1), n, students, size, metric)
                    for point, x, y in zip(bucket, a, c, strict=True):
                        sign[tuple(point)] += total-size*(x-y)
            if check != baseline:
                raise ValueError("per-launch contributions do not reproduce the registered mean")
            exact = {p: divided(v, n, students, by_origin[p]["size"], metric)
                     for p, v in sign.items()}
            result = influence(baseline, exact)
            result["focus"] = [{"launch": list(p), "remaining": float(baseline+exact[p]),
                                "splits": by_origin[p]["occurrences"]}
                               for p in CHALLENGE if p in exact]
            by_test.setdefault(key, {})[metric] = result
        return by_test
