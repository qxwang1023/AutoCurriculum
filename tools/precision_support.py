"""Verify launch deletion by rebuilding integer-weighted bucket totals."""
from collections import Counter, defaultdict
from math import lcm
from statistics import mean

from feedback_exposure import close
from feedback_physics import require
from precision_checks import METHODS, SIZES


def additions(ledger, packet, name):
    """Accumulate both statistics independently from embedded launch flags."""
    states = [tuple([v[0]+1]+v[1:]) for v in packet["starts"]]
    require(len(set(states)) == len(states) == 355, "Z launch list")
    local = ledger[name] = {}
    for m in METHODS:
        final = Counter()
        area = Counter()
        for student in packet["students"]:
            flags = student[m]["flags"]
            for j, seq in enumerate(flags):
                weight = 1 if j in (0,20) else 2
                for index, bit in enumerate(seq):
                    if bit == "0":
                        area[index] += weight
                        if j == 20:
                            final[index] += 1
        # Counts of misses give the complementary form of the landing rates.
        local[m] = {state:(area[i],final[i]) for i,state in enumerate(states)}


def direction(csv, view):
    failures = defaultdict(Counter)
    for (arm,*_), r in csv.items():
        kind = r["kind"]
        if kind == "strict":
            viable = set(r["viable"].split())
            require(r["action"] not in viable and viable, "viability at failure")
            kind = "burn" if "0" in viable else ("coast" if r["action"]=="0" else "other")
        failures[arm][kind] += 1
        failures[arm]["first"] += r["step"] == "1"
    for m in METHODS:
        require(failures[m] == Counter(view["errors"][m]), "Z error direction")


def omissions(ledger, sheet, view, effects, timer):
    # Use a common integer denominator for both the full and reduced supports.
    # The primary computation instead adds fractions of the change.
    base = lcm(*SIZES, *(n-1 for n in SIZES))
    for control in ("clock","yoked"):
        for offset, metric in enumerate(("auc","end")):
            units = 40 if offset == 0 else 1
            added = Counter()
            tally = Counter()
            appearance = defaultdict(list)
            full = []
            denominator = base * 5 * 32 * units
            key = "live-"+control
            for name, split in ledger.items():
                timer.between()
                gaps = {state:split[control][state][offset]-live[offset] for state,live in split["live"].items()}
                sums = Counter()
                for state, gap in gaps.items():
                    sums[state[0]] += gap
                    appearance[state].append(gap/(32*units))
                terms = [sums[b+1]*(base//n) for b,n in enumerate(SIZES)]
                old = sum(terms)
                full.append(old)
                close(old/denominator, effects[key][metric]["splits"][name], "original mean by masks")
                for state, gap in gaps.items():
                    b = state[0]
                    replacement = (sums[b]-gap)*(base//(SIZES[b-1]-1))
                    revised = old-terms[b-1]+replacement
                    added[state] += revised-old
                    tally[state] += int(revised>0)-int(old>0)
            means, votes = [], []
            for state in appearance:
                r = sheet[tuple(map(str,state))]
                x = (sum(full)+added[state])/(len(full)*denominator)
                y = sum(v>0 for v in full)+tally[state]
                close(x, r["without_"+control+"_"+metric], "omit a launch")
                require(y == int(r["positive_"+control+"_"+metric]), "omit a launch votes")
                means.append(x)
                votes.append(y)
            info = view["contrasts"][key][metric]
            eq = mean(mean(mean(d) for s,d in appearance.items() if s[0] == b) for b in range(1,6))
            close(eq, info["equal"], "equal weight per individual launch")
            require(info["vote_range"] == [min(votes),max(votes)] and len(appearance)==len(sheet),
                    "launch sensitivity range")
            close(min(means), info["mean_range"][0], "omission minimum")
            close(max(means), info["mean_range"][1], "omission maximum")
