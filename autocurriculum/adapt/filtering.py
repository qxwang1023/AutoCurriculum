"""Fit a sparse boundary only where the lower side shows an observed conflict."""
from .fit import fit, old_boundary


def estimate(stats, estimator, filter_by=None):
    fitted = fit(stats, **estimator)
    if filter_by is None:
        return fitted
    cutoff = filter_by["percent"]
    mode = filter_by["mode"]
    if type(cutoff) is not int or not 1 <= cutoff <= 100 or mode not in ("burn", "failed", "upper"):
        raise ValueError("invalid fuel grouping filter")
    kept = []
    for h, v, threshold in fitted["cuts"]:
        base = old_boundary(h, v)
        attempts = [0, 0, 0]
        successes = [0, 0, 0]
        for f in range(base, 25 if mode == "upper" else base+1):
            row = stats.get((h, v, f))
            if row is None:
                continue
            for a in range(3):
                attempts[a] += row[a*4]
                successes[a] += row[a*4+1]
        if successes[0] == 0:
            continue
        trials = sum(attempts)
        ambiguous = sum(attempts[a] for a in (1, 2) if mode != "failed" or successes[a] == 0)
        if 100*ambiguous >= cutoff*trials:
            kept.append([h, v, threshold])
    return dict(fitted, cuts=kept, filter_by=filter_by)
