"""Discrete, per-launch attainment and retention. Never condition on final success."""
from dataclasses import dataclass
from fractions import Fraction

from ..orders.inputs import Unknown


def trapezoid(samples):
    """Exact normalized area for values on an equally spaced grid."""
    if len(samples) < 2:
        raise ValueError("at least one interval required")
    return Fraction(2 * sum(samples) - samples[0] - samples[-1], 2 * (len(samples) - 1))


@dataclass(frozen=True, slots=True)
class Timeline:
    hits: tuple
    retained: tuple
    first: int | None
    durable: int | None
    losses: tuple
    recoveries: tuple

    @property
    def events(self):
        """Ever succeeded, lost, recovered and lost again, each counted once."""
        return (self.first is not None, bool(self.losses), bool(self.recoveries),
                len(self.losses) >= 2)


def timeline(hits):
    """Missing observations are errors. None in the result means not attained."""
    hits = tuple(hits)
    if not hits or any(type(x) not in (int, bool) or x not in (0, 1) for x in hits):
        raise Unknown("incomplete or nonbinary checkpoint sequence")
    retained = [0] * len(hits)
    keep = 1
    for t in range(len(hits) - 1, -1, -1):
        keep &= hits[t]
        retained[t] = keep
    first = hits.index(1) if 1 in hits else None
    durable = retained.index(1) if retained[-1] else None
    losses, recoveries = [], []
    for t in range(1, len(hits)):
        if hits[t - 1] > hits[t]:
            losses.append(t)
        elif hits[t] > hits[t - 1] and t != first:
            recoveries.append(t)
    return Timeline(hits, tuple(retained), first, durable, tuple(losses), tuple(recoveries))
