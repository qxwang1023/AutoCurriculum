"""Show how often an observed B5 landing relied on a tie or the default action."""
from .atlas import restore
from .coverage import support


def empty():
    return dict(attempts=0, landings=0, strict=0, tie=0, unvisited=0, strict_success=0,
                tie_success=0, unvisited_success=0, unique_path_success=0, coast=0, one=0, two=0)


def observe(row, token):
    """Read the launch and complete-path evidence already in an endpoint packet."""
    head, slash, rest = token.partition("/")
    if (not 3 <= len(head) <= 26 or head[0] not in "01234567" or head[1] not in "01"
            or any(c not in "012" for c in head[2:])):
        raise ValueError("invalid B5 launch record")
    if slash and (len(rest) != len(head)-3 or any(c not in "01234567" for c in rest)
                  or all(c in "124" for c in rest)):
        raise ValueError("invalid B5 mask suffix")
    mask, landed, a = int(head[0]), int(head[1]), int(head[2])
    for code, digit in zip(head[0]+rest, head[2:] if slash else head[2:3], strict=True):
        bits = int(code)
        if ((bits & -bits) or 1) != 1 << int(digit):
            raise ValueError("recorded choice differs from stored preference")
    kind = support(mask)
    row["attempts"] += 1
    row["landings"] += landed
    row[kind] += 1
    row[kind+"_success"] += landed
    row["unique_path_success"] += int(landed and kind == "strict" and not slash)
    row[("coast", "one", "two")[a]] += 1


def profiles(streams, methods, guard, origins=None):
    """Aggregate positions referring to the same physical launch across partitions."""
    states = {}
    for split, packet in sorted(streams.items()):
        guard()
        indices = []
        for xyz in packet["tasks"]:
            state = tuple(xyz)
            if state not in states:
                states[state] = dict(state=list(xyz), splits=[], arms={m: empty() for m in methods})
            item = states[state]
            if split in item["splits"]:
                raise ValueError("duplicated B5 launch on one split")
            item["splits"].append(split)
            indices.append(item["arms"])
        for student, _ in zip(restore(packet), packet["seeds"], strict=True):
            for method, timeline in zip(methods, student, strict=True):
                if len(timeline) != 21:
                    raise ValueError("missing B5 checkpoint")
                for counts, token in zip(indices, timeline[-1].split(), strict=True):
                    observe(counts[method], token)
    for state, item in states.items():
        for name, r in item["arms"].items():
            if (r["attempts"] != sum(len(streams[s]["seeds"]) for s in item["splits"])
                    or r["attempts"] != r["strict"]+r["tie"]+r["unvisited"]
                    or r["attempts"] != r["coast"]+r["one"]+r["two"]
                    or r["landings"] != r["strict_success"]+r["tie_success"]+r["unvisited_success"]
                    or r["unique_path_success"] > r["strict_success"]):
                raise ValueError("inconsistent B5 launch counts")
            if origins is not None:
                n, _, wins, _ = origins[(4, *state)][name]
                if (n, wins) != (r["attempts"], r["landings"]):
                    raise ValueError("B5 trajectory and outcome counts disagree")
    return [item for state, item in sorted(states.items())]


def export(view):
    for row in view["launches"]:
        h, v, f = row["state"]
        for m in view["config"]["order"]:
            yield dict(height=h, speed=v, fuel=f, method=m, partitions=len(row["splits"]), **row["arms"][m])
