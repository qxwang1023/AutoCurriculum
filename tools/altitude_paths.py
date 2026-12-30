"""A small independent reader of the selected 034 paths. Pure Python, no learner or policy imports.

The supplied paths cannot prove which table was learned or which example came first in the roster.
Those checks require replay. Here we recover the actions from the published candidate sets first,
then audit their feasibility, their first irreversible action and the unmodified tail to termination.
"""

from itertools import permutations


ORDERS = tuple("".join(p) for p in permutations("012"))
EXAMPLES = ("both", "live_only", "peer_only", "neither", "both_zero")
HEIGHTS = {"original": (1, 16), "bridge": (17, 20), "high": (21, 24)}


def ensure(value, reason):
    if not value:
        raise ValueError(reason)


def same(actual, expected):
    """Compare JSON records without conflating integer ticks, booleans and floats."""
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(same(a, b) for a, b in zip(actual, expected))
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(same(actual[k], v) for k, v in expected.items())
    return actual == expected


def charges(guard):
    """Bit j means some successful suffix costs exactly j units. Extend only nonterminal prefixes."""
    layers = [{}]
    frontier = {(0, -1): 1}
    for steps in range(1, 25):
        guard()
        before = {}
        for (y, u), bits in frontier.items():
            h = y-u
            if 1 <= h <= 40:
                for a in (0, 1, 2):
                    key = h, u+1-a
                    before[key] = before.get(key, 0) | (bits << a)
        cumulative = layers[-1].copy()
        for key, bits in before.items():
            # At a fixed duration and initial velocity the fuel charge is unique.
            ensure(bits == 1 << (steps-key[1]-1), "inconsistent suffix charge")
            cumulative[key] = cumulative.get(key, 0) | bits
        layers.append(cumulative)
        frontier = before
    return layers


def required(layers, ticks, state):
    costs = layers[ticks].get(tuple(state[:2]), 0)
    return (costs & -costs).bit_length()-1 if costs else None


def move(state, action, left):
    h, v, f = state
    u = v-1+action
    y = h+u
    if y <= 0:
        outcome = "soft" if u == -1 else "crash"
    else:
        outcome = "escape" if y > 40 else "timeout" if left == 1 else ""
    return [max(0, y), u, f-action], outcome


def row_key(state):
    h, v, f = state
    # 089 has four singleton bins, followed by two sides of the energy cut.
    return h, v, f if f < 4 else 4+int((f+2)**2 > 4*h+2*v*v)


def recorded_path(start, order, path, rows, exposure):
    """Replay priorities from observed masks. No query about future viability is allowed here."""
    sequence = path["actions"]
    ensure(order in ORDERS and isinstance(sequence, str) and 1 <= len(sequence) <= 24
           and all(type(path[key]) is list for key in ("masks", "exposure", "viable"))
           and set(sequence) <= set("012") and
           len(sequence) == len(path["masks"]) == len(path["exposure"]) == len(path["viable"]),
           "invalid priority or length")
    state = list(start)
    decisions = []
    for tick, symbol in enumerate(sequence, 1):
        mask, kind = path["masks"][tick-1], path["exposure"][tick-1]
        allowed = (1 << min(3, state[2]+1))-1
        ensure(type(mask) is int and 0 <= mask <= allowed, "illegal candidate")
        ensure(kind in ("absent", "exact", "alias") and (mask==0) == (kind=="absent"),
               "different allocated-row label")
        address = row_key(state)
        ensure(rows.setdefault(address,mask) == mask and exposure.setdefault(tuple(state),kind) == kind,
               "changed table or exposure on a repeated state")
        if kind == "alias":
            ensure(any(f != state[2] and row_key((*state[:2],f)) == address for f in range(25)),
                   "alias impossible in this fuel row")
        options = mask or allowed
        command = next(int(a) for a in order if options & (1 << int(a)))
        ensure(symbol == str(command), "action differs from fixed priority")
        after, end = move(state, command, 25-tick)
        ensure(bool(end) == (tick == len(sequence)), "missing tail or post-terminal action")
        decisions.append((tick, state, mask, options, command, after, end, kind))
        state = after
    ensure(same(path["finish"], state) and end == path["outcome"], "different landing record")
    return decisions


def viability(layers, state, left):
    choice = 0
    for a in range(min(3,state[2]+1)):
        y, end = move(state, a, left)
        if end:
            keeps = end=="soft"
        else:
            cost = required(layers,left-1,y)
            keeps = cost is not None and cost <= y[2]
        if keeps:
            choice += 1 << a
    return choice


def boundary(layers, path, decisions):
    loss = None
    for tick, state, mask, options, action, after, end, kind in decisions:
        left = 25-tick
        safe = viability(layers,state,left)
        need = required(layers,left,state)
        ensure(type(path["viable"][tick-1]) is int and path["viable"][tick-1] == safe
               and bool(safe) == (loss is None) == (need is not None and need <= state[2]),
               "different viable prefix")
        if safe and not safe & (1 << action):
            cost = None if end else required(layers,left-1,after)
            cause = end or ("no_suffix" if cost is None else "insufficient_fuel")
            row = "absent" if not mask else "unique" if mask in (1,2,4) else "tie"
            ensure(cost is None or cost > after[2], "loss still has a successful suffix")
            loss = dict(tick=tick, state=state, mask=mask, thrust=action, viable=safe, after=after,
                        outcome=end, practice=kind, need=need, next_need=cost, left=left, row=row,
                        cause=cause, safe_alternative_in_choice_set=bool(options & safe))
    ensure((loss is None) == (path["outcome"]=="soft") and same(path["loss"], loss), "wrong first loss")
    return loss


def selected_order(kind, a, b):
    """Recompute the prescribed tie-break tier and the displayed order for the selected position."""
    left = {i for i in range(6) if not a & (1 << i)}
    right = {i for i in range(6) if not b & (1 << i)}
    if kind=="both_zero":
        ensure(a==b==0, "joint zero label")
        return 0,0
    if not left and not right:
        ensure(kind=="both", "joint pass label")
        return 0,0
    if left and right:
        ensure(kind=="neither", "joint failure label")
        common = left & right
        if not common:
            return 2,min(left|right)
        return int(0 in (left|right)),min(common)
    ensure(kind == ("peer_only" if left else "live_only"), "one-sided outcome label")
    failed = left | right
    return (2 if len(failed)==6 else int(0 in failed)),min(failed)


def verify_examples(report, guard):
    """Read all examples across all three bands, retaining only their aggregate audit counts."""
    layers = charges(guard)
    examples = routes = flights = moves = losses = 0
    seen = {}
    for code in ("NH","SH"):
        panel = report["panels"][code]
        kinds = {k: [] for k in EXAMPLES}
        for label in ("high","bridge","original"):
            band = panel["bands"][label]
            groups = band["accounts"]["paired"]
            ensure(set(band["cases"]) == set(EXAMPLES), "missing example label")
            for kind,item in band["cases"].items():
                guard()
                n = groups["neither"]["both_zero"] if kind=="both_zero" else groups[kind]["n"]
                ensure(type(n) is int and n >= 0 and (item is None) == (n==0), "missing example or group")
                if not n:
                    continue
                kinds[kind].append(label)
                examples += 1
                name, student = item["split"], item["student"]
                ensure(item["direction"]==kind and item["band"]==label and name.startswith(code)
                       and type(student) is int and 1 <= student <= 20
                       and same(item["seed"],panel["enrollment"][name]["seeds"][student-1]), "example identity")
                start = item["start"]
                h,v,f = start
                need = required(layers,24,start)
                lo,hi = HEIGHTS[label]
                ensure(all(type(k) is int for k in start) and lo<=h<=hi and -4<=v<=1 and need is not None
                       and 0<=need<=f<=24 and same(item["bucket"],1+sum(f-need<cut for cut in (14,9,5,2))),
                       "different example launch")
                masks = [item[k+"_mask"] for k in ("live","peer")]
                ensure(all(type(k) is int and 0<=k<64 for k in masks), "invalid six-order mask")
                tier, index = selected_order(kind,*masks)
                expected = [ORDERS[index]] + (["012"] if index else [])
                ensure(same(item["tier"],tier) and expected==[row["order"] for row in item["paths"]],
                       "wrong displayed priority")
                for route in item["paths"]:
                    routes += 1
                    order = route["order"]
                    for side,mask in zip(("live","peer"),masks,strict=True):
                        path = route[side]
                        tables = seen.setdefault((name,student,side), ({},{}))
                        trace = recorded_path(start,order,path,*tables)
                        problem = boundary(layers,path,trace)
                        ensure(bool(mask & 1 << ORDERS.index(order)) == (problem is None),
                               "path disagrees with the six-order outcome")
                        flights += 1
                        losses += int(problem is not None)
                        moves += len(trace)
                    left, right = route["live"]["actions"], route["peer"]["actions"]
                    diff = next((i for i,(a,b) in enumerate(zip(left,right),1) if a!=b),None)
                    ensure(same(route["first_difference"],diff) and (diff is not None or left==right),
                           "different first divergence")
        ensure(same(panel["examples"], {k:dict(band=v[0] if v else None,in_high="high" in v)
                                        for k,v in kinds.items()}), "different fallback example band")
    return dict(examples=examples, routes=routes, flights=flights, actions=moves, first_losses=losses)


def all_sites(guard):
    """An event is possible only if some viable prefix on the registered grid reaches it."""
    layers = charges(guard)
    frontier = set()
    for h in range(21, 25):
        for v in range(-4, 2):
            need = required(layers, 24, [h, v])
            if need is not None:
                frontier.update((h, v, f) for f in range(need, 25))
    ensure(len(frontier) == 394, "independent high-start count")
    possible = set()
    edges = 0
    for tick in range(1, 25):
        guard()
        later = set()
        for state in frontier:
            for action in range(min(2, state[2])+1):
                edges += 1
                after, end = move(state, action, 25-tick)
                if end == "soft":
                    continue
                cost = None if end else required(layers, 24-tick, after)
                if cost is not None and cost <= after[2]:
                    later.add(tuple(after))
                else:
                    possible.add((tick, *state, action))
        frontier = later
    ensure(not frontier and edges == 88_680 and len(possible) == 18_579, "independent irreversible sites")
    return possible


def joint_sites(panel, possible):
    """Check timing and exposure for joint failures. Never pool arms or cohorts."""
    shared = panel["exploration"]["shared"]
    sites = panel["exploration"]["sites"]
    timing = panel["bands"]["high"]["timing"]["arms"]
    fields = ["live", "peer", "live_zero", "peer_zero"]
    ensure(sites["columns"] == ["tick", "height", "velocity", "fuel", "thrust", *fields]
           and same(sites["unit"], 60), "joint site schema")
    rows = sites["rows"]
    totals = [[0]*4 for _ in range(25)]
    keys = []
    for row in rows:
        ensure(len(row) == 9 and all(type(x) is int for x in row), "expected integer locations and units")
        key = tuple(row[:5])
        keys.append(key)
        ensure(key in possible and any(row[5:]) and all(0 <= b <= a for a,b in zip(row[5:7], row[7:])),
               "impossible loss location or invalid subset")
        for j in range(4):
            totals[key[0]][j] += row[5+j]
    ensure(keys == sorted(set(keys)), "duplicate or unordered sites")
    classes = sites["by_row"]
    for label, counts in classes.items():
        early, kind, exposure = label.split("/")
        ensure(early in ("first","later") and kind in ("absent","tie","unique")
               and exposure in ("absent","alias","exact") and (kind=="absent") == (exposure=="absent")
               and len(counts) == 4 and all(type(x) is int for x in counts)
               and all(0 <= counts[i+2] <= counts[i] <= timing[a]["earliest_units"].get(label,0)
                       for i,a in enumerate(("live","peer"))), "inconsistent row or paid-state exposure")
    ranked = {}
    for j, key in enumerate(fields):
        field = ("live_tick", "peer_tick")[j%2]
        subset = 1 if j<2 else 3
        for tick, masses in enumerate(totals):
            ensure(masses[j] == 60*shared["by"][field][str(tick)][subset], "different tick margin")
        for first in (True, False):
            obs = sum(m[j] for t,m in enumerate(totals) if (t==1)==first)
            labels = sum(m[j] for k,m in classes.items() if k.startswith("first/")==first)
            ensure(obs == labels, "different time and row margins")
        mass = sum(x[j] for x in totals)
        ensure(mass == 60*shared["neither"][subset], "incomplete location accounting")
        ordered = sorted([[-r[5+j], *r[:5]] for r in rows if r[5+j]])
        top = [[*pos, -negative] for negative,*pos in ordered[:5]]
        ranked[key] = dict(sites=len(ordered), units=mass, top=top)
    return ranked
