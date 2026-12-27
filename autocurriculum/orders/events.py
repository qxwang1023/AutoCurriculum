"""Cross-tabulate changes in individual paired outcomes without counting flights as trials."""
from bisect import bisect_right
from collections import Counter

from .flight import ORDERS
from .paired import CUMULATIVE, PAIRS, WEIGHTS, WIDTH, indices, require
from .replay import FULL


def landing(failures, order_index):
    return 1 - (failures >> order_index & 1)


def locator(source, split, position):
    person, task = divmod(position, WIDTH)
    b = bisect_right(CUMULATIVE, task)
    i = task - (CUMULATIVE[b-1] if b else 0)
    return dict(split=split, seed=source.splits[split][person], bucket=b+1, index=i)


def change_patterns(source, baselines, results):
    """Keep cancellations visible even if a net interaction or a mean vanishes."""
    all_effects = {}
    groups = {s: {a: dict(r["misses"]) for a, r in rows.items()}
              for s, rows in results.items() if s.startswith("SH")}
    for a, b in PAIRS:
        name = a + "-" + b
        pair = baselines["effects"][name]
        rows = []
        for i, order in enumerate(ORDERS):
            empty, tie, both = (indices(k)[i] for k in ("empty", "tie", "both"))
            table = [[0] * 3 for _ in range(3)]
            patterns = {k: Counter() for k in (a, b)}
            count = units = reaction = 0
            examples = {}
            crossings = []
            person_transitions = [[0] * 3 for _ in range(3)]
            for split, arm in groups.items():
                source.timer.check()
                n = WIDTH * len(source.splits[split])
                # The complement landed in both arms and in every condition.
                cases = set(arm[a]) | set(arm[b])
                table[1][1] += n - len(cases)
                people = [[0, 0] for _ in source.splits[split]]
                witnesses = {}
                for key in (a, b):
                    patterns[key]["1111"] += n - len(cases)
                for pos in sorted(cases):
                    person, offset = divmod(pos, WIDTH)
                    weight = WEIGHTS[bisect_right(CUMULATIVE, offset)]
                    states = {}
                    for key, sign in ((a, 1), (b, -1)):
                        missing = arm[key].get(pos, 0)
                        require(0 <= missing <= FULL, "invalid event bitset")
                        old, x, y, joint = (landing(missing, j) for j in (0, empty, tie, both))
                        patterns[key][f"{old}{x}{y}{joint}"] += 1
                        reaction += sign * (joint - x - y + old) * weight
                        states[key] = old, joint
                        if old != joint:
                            k = key + ("_gain" if joint else "_loss")
                            if k not in examples:
                                examples[k] = dict(arm=key, **locator(source, split, pos))
                    before, after = (u-v for u, v in zip(states[a], states[b], strict=True))
                    table[before+1][after+1] += 1
                    people[person][0] += before * weight
                    people[person][1] += after * weight
                    units += (after - before) * weight
                    if before != after:
                        count += 1
                        label = "narrows" if after < before else "widens"
                        side = a if states[a][0] != states[a][1] else b
                        witnesses.setdefault((person, after > before), (pos, side))
                        if label not in examples:
                            examples[label] = dict(arm=side, **locator(source, split, pos))
                for person, (before, after) in enumerate(people):
                    person_transitions[1+(before>0)-(before<0)][1+(after>0)-(after<0)] += 1
                    if before*after < 0:
                        pos, side = witnesses[person, after > before]
                        crossings.append(dict(arm=side, before=before, after=after,
                                              **locator(source, split, pos)))
            target = pair["both"]["rows"][i]
            require(sum(map(sum, table)) == WIDTH * 720
                    and all(sum(x.values()) == WIDTH*720 for x in patterns.values())
                    and units == target["delta"] - pair["both"]["d0"]
                    and reaction == target["interaction"], "unbalanced order transitions")
            require(list(map(sum, zip(*person_transitions, strict=True)))[::-1] == target["students"],
                    "student transition signs differ")
            require(len(crossings) == person_transitions[0][2]+person_transitions[2][0],
                    "missing student reversal")
            rows.append(dict(order=order, paired=table, persons=person_transitions, changed=count,
                             patterns=patterns, examples=examples, crossings=crossings))
        all_effects[name] = rows
    return all_effects
