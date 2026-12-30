"""Post-flight arithmetic for integer landing feasibility, without a graph or a policy.

All heights are pre-action heights, except when classifying the observed transition.
A successful contact has height zero and velocity -1. The derivation and constructive
upper bound are in docs/altitude-clearance.md. No training or scoring code imports this file.
"""

from functools import lru_cache
from math import isqrt


@lru_cache(maxsize=4096)
def minimum(height, velocity):
    """(Shortest duration, least total fuel), or None for a geometric impossibility."""
    if not 1 <= height <= 40:
        return None
    drift = velocity*(velocity-1)//2
    if (velocity < 0 and height < drift+velocity) or (velocity >= 0 and height+drift > 40):
        return None
    root = 1+isqrt(4*(height+drift)-1)
    return root+velocity-1, root-2


def allowance(velocity, fuel, ticks):
    """This value decreases by exactly the current thrust during a legal step."""
    return min(ticks-velocity+1, fuel+2)


def margin(height, velocity, fuel, ticks):
    """Height units of slack under fuel and time alone. Also check the geometric bounds."""
    x = allowance(velocity, fuel, ticks)
    if x < 0:
        raise ValueError("negative time allowance cannot be squared")
    return x*x//4-height-velocity*(velocity-1)//2


def possible(height, velocity, fuel, ticks):
    d = minimum(height, velocity)
    return d is not None and d[0] <= ticks and d[1] <= fuel


def limiting(velocity, fuel, ticks):
    offset = velocity+fuel+1-ticks
    return "equal" if not offset else "fuel" if offset < 0 else "time"


def classify(state, ticks, action):
    """Explain an observed action. A null barrier means the flight can still succeed."""
    h, v, f = state
    if not 0 <= action <= min(f, 2) or not possible(h, v, f, ticks):
        raise ValueError("expected an affordable action on a viable prefix")
    u = v+action-1
    y = h+u
    g = f-action
    if y <= 0:
        return (None if u == -1 else "contact"), None, None
    if y > 40:
        return "ceiling", None, None
    required = minimum(y, u)
    if required is None:
        return ("braking" if u < 0 else "climb"), None, None
    time = max(0, required[0]-ticks+1)
    fuel = max(0, required[1]-g)
    barrier = "both" if time and fuel else "time" if time else "fuel" if fuel else None
    return barrier, time, fuel


def verify_charge(state, ticks, action, after):
    """Check the integer change of altitude slack even on the last step, before clipping."""
    h, v, f = state
    u = v+action-1
    y = h+u
    g = f-action
    if after != (max(0, y), u, g):
        raise ValueError("unequal successor")
    x = allowance(v, f, ticks)
    if x < 2 or allowance(u, g, ticks-1) != x-action:
        raise ValueError("different remaining fuel or time")
    charge = (0, x//2+v, x+2*v)[action]
    distance = margin(h, v, f, ticks)
    if min(charge, distance) < 0 or margin(y, u, g, ticks-1) != distance-charge:
        raise ValueError("unexpected change in altitude margin")
    return distance, charge


def check_loss(start, event, pressure):
    """Cross-check an irrevocable action against the independently derived constraints."""
    h, v, f = event.state
    ticks = 25-event.tick
    a = event.thrust
    code, time, fuel = classify(event.state, ticks, a)
    if not code or (code, time, fuel) != (pressure.barrier, pressure.time_short, pressure.fuel_short):
        raise ValueError("incompatible boundary classifications")
    if minimum(h, v)[1] != event.need:
        raise ValueError("different minimum fuel before loss")
    distance, charge = verify_charge(event.state, ticks, a, event.after)
    bound = limiting(start[1], start[2], 24)
    if bound != limiting(v, f, ticks):
        raise ValueError("relative resource limits changed in flight")
    if time is not None and (charge <= distance or (code != "both" and code != bound)):
        raise ValueError("inconsistent budget loss")
    if a == 0 and code not in ("contact", "braking"):
        raise ValueError("zero thrust cannot exhaust the duration or fuel margin")
    if a == 2 and code in ("contact", "braking"):
        raise ValueError("maximum braking cannot cause the first hard contact or braking shortfall")
    return bound
