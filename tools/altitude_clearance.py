"""Exhaustively compare an integer landing bound with the original recursion and reverse search."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.altitude import clearance
from autocurriculum.altitude.duration import distances
from autocurriculum.altitude.protocol import Budget
from autocurriculum.altitude.reverse import search
from autocurriculum.pools import INF, minimum_fuel
from autocurriculum.replication.enrollment import require
from autocurriculum.runtime import exclusive, working_set_peak
from autocurriculum.world import step


def witness(h, v):
    """Construct one minimum-duration velocity list for the proof, with no student present."""
    t, fuel = clearance.minimum(h, v)
    drop = (t-v+1)**2//4-v*(v-1)//2
    shortfall = drop-h
    width = (t-v+1)//2
    require(0 <= shortfall < width and t >= max(1, abs(v+1)), "unattainable bound")
    speeds = [v]
    shifted = t+1-width
    for i in range(1, t+1):
        fastest = max(v-i, i-t-1)
        speeds.append(fastest + int(shifted <= i < shifted+shortfall))
    actions = [1+u-w for w, u in zip(speeds[:-1], speeds[1:], strict=True)]
    require(len(actions) == t and speeds[-1] == -1 and sum(speeds[1:]) == -h
            and min(actions) >= 0 and max(actions) <= 2 and sum(actions) == fuel, "invalid certificate")
    state = (h, v, fuel)
    for j, thrust in enumerate(actions):
        state, _, outcome = step(state, thrust, t-j)
        require(state[1] == speeds[j+1] and state[2] >= 0, "unexpected speed or fuel")
        if j+1 < t:
            require(not outcome and 1 <= state[0] <= 40, "premature terminal")
        else:
            require(outcome == "soft" and state == (0,-1,0), "witness missed the surface")
    return bytes(actions)


def edge(state, left, action):
    """Compare the raw one-step inequality, the two resource deficits and direct dynamics."""
    h, v, f = state
    after, _, end = step(state, action, left)
    bound = clearance.limiting(v, f, left)
    before, charge = clearance.verify_charge(state, left, action, after)
    reason, time, fuel = clearance.classify(state, left, action)
    y, u, g = after
    require(bound == clearance.limiting(u, g, left-1), "relative resources changed")
    if end:
        require((end == "soft") == (reason is None), "wrong terminal classification")
    else:
        require((reason is None) == (minimum_fuel(y, u, left-1) <= g), "different successor viability")
    if action == 0:
        require(charge == 0 and reason in (None, "braking", "contact"), "loss at zero thrust")
    if action == 2:
        require(reason not in ("braking", "contact"), "braking failed at maximum thrust")
    if time is not None:
        require((reason is not None) == (charge > before) == (time+fuel > 0), "different height crossing")
        require(reason in (None, bound, "both"), "mismatched limiting resource")
    return reason


def exhaustive(timer):
    with timer.batch():
        graph = search(timer.check)
        paths = distances()
        cases = good = actions = checked = 0
        witnesses = sha256()
        reasons = [Counter(), Counter(), Counter()]
        high = [Counter(), Counter(), Counter()]
        launch = Counter()
        costs = Counter()
    for h in range(1, 41):
        with timer.batch():
            for v in range(-32, 32):
                timer.check()
                pair = clearance.minimum(h, v)
                d = paths.get((h, v))
                require((pair[0] if pair else None) == d, "different minimum time")
                if pair:
                    proof = witness(h, v)
                    witnesses.update(bytes((h,v+32,len(proof)))+proof)
                    costs[len(proof)] += 1
                for left in range(1, 25):
                    available = pair is not None and pair[0] <= left
                    required = pair[1] if available else INF
                    require(required == minimum_fuel(h, v, left), "different required fuel")
                    for f in range(25):
                        state = h,v,f
                        mask = graph.mask(state, left)
                        cap = clearance.allowance(v, f, left)
                        inequality = pair is not None and cap >= 0 and clearance.margin(h,v,f,left) >= 0
                        require((f >= required) == bool(mask) == inequality
                                == clearance.possible(h,v,f,left), "different decision viability")
                        cases += 1
                        actions += min(3,f+1)
                        if not mask:
                            continue
                        good += 1
                        is_high = 21 <= h <= 24 and -4 <= v <= 1 and left == 24
                        if is_high:
                            launch[mask] += 1
                        bits = 0
                        for a in range(min(3,f+1)):
                            barrier = edge(state, left, a)
                            reasons[a][barrier or "preserved"] += 1
                            checked += 1
                            if is_high:
                                high[a][barrier or "preserved"] += 1
                            if not barrier:
                                bits |= 1 << a
                        require(bits == mask, "different action boundaries")
    require((sum(costs.values()),cases,good,actions) == (528,1536000,131585,4423680), "incomplete proof")
    require(sum(launch.values()) == 394 and launch[7] == 356
            and high[0] == {"preserved":394} and all(sum(table.values()) == 394 for table in high),
            "changed high opportunity envelope")
    return dict(witnesses=sum(costs.values()), witness_sha256=witnesses.hexdigest(), shortest=costs,
                queries=cases, legal_actions=actions, viable=good, viable_actions_examined=checked,
                by_thrust=reasons, high_at_launch=high, high_viable_masks=launch)


def main():
    parser = ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--minutes", type=float, default=10)
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(args.minutes,start=start,allow_acceptance=True)
    with exclusive():
        timer.begin()
        result = exhaustive(timer)
    print(json.dumps(result, separators=(",",":"), sort_keys=True))
    print("Seconds", round(monotonic()-start,3), "| batches", timer.batches,
          "| longest s", round(timer.max_elapsed,3), "| peak B", working_set_peak())


if __name__ == "__main__":
    main()
