"""Evaluate a grouping centered on observed landing support, without action labels."""
from .fit import observed_minima, old_boundary
from .filtering import estimate


def calibrate(stats, estimator, filter_by=None, support=None):
    fitted = estimate(stats, estimator, filter_by)
    if support is None:
        return fitted
    if support not in ("observed", "lower", "combine"):
        raise ValueError("unknown support contrast")
    changes = {}
    for (h, v), observed in observed_minima(stats).items():
        levels = [n for n in observed if n is not None]
        if not levels:
            continue
        first = min(levels)
        old = old_boundary(h, v)
        cut = max(old-1, min(first, old+1))
        if cut != old and (support != "lower" or cut < old):
            changes[h, v] = cut
    if support == "combine":
        changes.update({(h, v): q for h, v, q in fitted["cuts"]})
    return dict(fitted, cuts=[[*k, v] for k, v in sorted(changes.items())], support=support)
