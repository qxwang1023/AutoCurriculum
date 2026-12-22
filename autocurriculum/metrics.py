"""Seed-level statistics. Never count probes as independent trained students."""
from collections import Counter
from math import floor
from statistics import fmean, stdev

from .evaluation import rates
from .training import stream


def auc(x, y):
    if len(x) != len(y) or len(x) < 2 or any(b <= a for a, b in zip(x, x[1:])):
        raise ValueError("integrate at strictly increasing checkpoints")
    return sum((b - a) * (u + v) / 2 for a, b, u, v in zip(x, x[1:], y, y[1:])) / (x[-1] - x[0])


def attainment(steps, values, threshold, consecutive):
    run = 0
    for step, rate in zip(steps, values):
        run = run + 1 if rate >= threshold else 0
        if run == consecutive:
            return step
    return None


def column_means(matrix):
    return [fmean(xs) for xs in zip(*matrix, strict=True)]


def forget_curve(series):
    """Average peak-to-current drop, one running peak for each bucket."""
    peaks = [0.0] * len(series[0])
    out = []
    for row in series:
        peaks = list(map(max, peaks, row))
        out.append(fmean(best - x for best, x in zip(peaks, row)))
    return out


def evaluate_curve(curve, target):
    steps = [r["step"] for r in curve]
    b = list(map(rates, curve))
    mean = [fmean(row) for row in b]
    forget = forget_curve(b)
    hit = attainment(steps, mean, target["rate"], target["consecutive"])
    return dict(steps=steps, by_bucket=b, macro=mean, forgetting=forget,
                auc=auc(steps, mean), end=mean[-1], b5=b[-1][-1], worst=min(b[-1]),
                forget=forget[-1], peak_drop=max(mean) - mean[-1],
                reached=hit, restricted_steps=steps[-1] if hit is None else hit)


def training_stats(raw, config):
    n, stride = 5, config["stride"]
    starts = [[0] * n for _ in range(config["steps"] // stride)]
    draws, hits = [0] * n, [0] * n
    first = [None] * n
    steps = complete = length = 0
    outcomes = Counter()
    for b, _, a, result in raw["records"]:
        if first[b] is None:
            first[b] = steps
        starts[steps // stride][b] += 1
        draws[b] += 1
        if result:
            outcomes[result] += 1
            complete += 1
            length += len(a)
            hits[b] += int(result == "soft")
        steps += len(a)
    if steps != config["steps"]:
        raise ValueError("mismatched interaction count")
    return dict(first=first, starts=starts, draws=draws, wins=hits, episodes=complete,
                outcomes=dict(outcomes), censored=sum(draws) - complete,
                train_success=outcomes["soft"] / complete if complete else 0,
                length=length / complete if complete else 0)


def shock_stats(curve, release):
    if curve[0]["label"] != "pre" or curve[1]["label"] != "post" or release != curve[1]["step"]:
        raise ValueError("invalid intervention log")
    comparisons = [r for r in curve if r["label"] in ("post", "recovery")]
    x = [r["step"] - release for r in comparisons]
    y = [rates(r)[0] for r in comparisons]
    pre = rates(curve[0])[0]
    hit = attainment(x, y, pre, 2)
    return dict(pre=pre, post=y[0], drop=pre-y[0], recovery_steps=x, recovery_rates=y,
                recovery=hit, restricted_recovery=x[-1] if hit is None else hit,
                block_steps=release-curve[0]["step"], easy_end=y[-1],
                loss_area=auc(x, [max(0.0, pre-v) for v in y]))


def summary(values):
    return dict(n=len(values), mean=fmean(values), sd=stdev(values) if len(values) > 1 else None,
                min=min(values), max=max(values))


def paired(left, right, *, draws=5000):
    """Paired percentile interval from resampled seed indices, with fixed RNG."""
    if left.keys() != right.keys() or not left or draws < 1:
        raise ValueError("need the same nonempty seed set")
    seeds = sorted(left)
    diff = [left[s] - right[s] for s in seeds]
    n = len(diff)
    rng = stream(71237, "paired-bootstrap")
    boot = sorted(sum(rng.choices(diff, k=n))/n for _ in range(draws))
    return dict(**summary(diff), diffs=diff, seeds=seeds, wins=sum(d > 0 for d in diff),
                ties=diff.count(0), low=boot[floor(0.025 * draws)], high=boot[floor(0.975 * draws)])
