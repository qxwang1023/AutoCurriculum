"""Compute per-origin estimates independently from the 041 assessment bit strings."""
from collections import Counter, defaultdict
from math import isclose
from statistics import mean

from autocurriculum.codec import read_json


def check(ok, problem):
    if not ok:
        raise ValueError("origin audit: " + problem)


class OriginAudit:
    def __init__(self, inputs, methods):
        self.methods = methods
        self.hits = {}
        self.splits = defaultdict(set)
        self.counts = Counter()
        self.buckets = {}
        for role in ("train", "dev", "sealed"):
            for i, group in enumerate(read_json(inputs / "S01" / (role + ".json"))):
                for state in group:
                    key = tuple(state)
                    check(key not in self.buckets, "duplicate in population")
                    self.buckets[key] = i
                    self.hits[key] = defaultdict(lambda: [0, 0])

    def add(self, split, method, held, frames):
        check(len(frames) == 21, "checkpoint count")
        for b, states in enumerate(held):
            # Count a success once for each adjacent trapezoid using that endpoint.
            columns = [frame["bits"][b].encode("ascii") for frame in frames]
            for j, state in enumerate(states):
                key = tuple(state)
                check(self.buckets[key] == b, "changed bucket")
                self.splits[key].add(split)
                self.counts[key, method] += 1
                y = [row[j] - 48 for row in columns]
                hit = self.hits[key][method]
                hit[0] += sum(y[:-1]) + sum(y[1:])
                hit[1] += y[-1]

    def finish(self, origins, tables, comparisons):
        check(origins["denominator"] == 40, "trapezoid denominator")
        check(len(origins["cells"]) == len(self.buckets) == 1782, "unique grid size")
        by_state = {tuple(cell["state"]): cell for cell in origins["cells"]}
        check(set(by_state) == set(self.buckets), "missing grid position")
        hist = Counter()
        values = {}
        for state, b in self.buckets.items():
            actual = by_state[state]
            labels = sorted(self.splits[state])
            n = 8 * len(labels)
            hist[len(labels)] += 1
            check(actual["splits"] == labels and actual["n"] == n and actual["b"] == b, "coverage")
            check(actual["totals"] == self.hits[state], "wrong per-start successes")
            fields = dict(bucket=f"B{b+1}", appearances=len(labels), splits="|".join(labels), students_per_method=n)
            if n:
                values[state] = {}
            for m in self.methods:
                check(self.counts[state, m] == n, "incomplete student count")
                for j, endpoint in enumerate(("auc", "end")):
                    value = self.hits[state][m][j] / (n * (40, 1)[j]) if n else None
                    fields[m + "_" + endpoint] = value
                    if n:
                        values[state][m, endpoint] = value
            tables.check("origins", state, fields)
        check(hist == Counter(dict(enumerate(origins["appearances"]))), "appearance totals")
        check(sum(k * n for k, n in hist.items()) == 355 * 16, "slot count")
        check(origins["size"] == [536, 445, 356, 267, 178], "bucket sizes")
        sizes = Counter(self.buckets[s] for s in values)
        check(origins["observed"] == [sizes[i] for i in range(5)], "observed support")
        check(origins["effects"].keys() == comparisons.keys(), "missing comparisons")
        for name, pair in comparisons.items():
            a, b = name.split("-")
            for metric in ("auc", "end"):
                row = origins["effects"][name][metric]
                effect = {s: v[a, metric] - v[b, metric] for s, v in values.items()}
                bucket = [mean(d for s, d in effect.items() if self.buckets[s] == j) for j in range(5)]
                for observed, expected in zip(row["by_bucket"], bucket, strict=True):
                    check(isclose(observed, expected, abs_tol=1e-12), "within-bucket difference")
                check(isclose(mean(bucket), row["distinct"], abs_tol=1e-12), "distinct mean")
                check(isclose(mean(effect.values()), row["flat"], abs_tol=1e-12), "pooled mean")
                check(isclose(pair[metric]["mean"], row["original"], abs_tol=1e-12), "registered mean")
                signs = Counter("positive" if d > 0 else "negative" if d < 0 else "tied" for d in effect.values())
                check(all(signs[k] == row[k] for k in ("positive", "tied", "negative")), "direction counts")
        print(f"Verified {len(values):,} distinct assessed starts, {hist[0]} unobserved and all reweightings.", flush=True)
