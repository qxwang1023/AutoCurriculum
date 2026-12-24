"""Exchange a completed instructor's suffix at the next whole-lesson boundary."""
from collections import Counter
from time import perf_counter

from ..adapt.batches import audited, check_rows
from ..adapt.efficient import exploration, train
from ..codec import fingerprint
from ..feedback.engine import train as reference
from ..feedback.metrics import peer_match


def boundary(records, switch, budget):
    """Keep the full lesson that crosses S. Independently locate it from the end."""
    tick, cut = 0, None
    for k, (_, _, actions, _) in enumerate(records):
        if tick >= switch:
            cut = k
            break
        tick += len(actions)
    if not cut or not switch <= tick < switch+24 or len(records)-cut < 256:
        raise ValueError("missing paid lesson boundary or short donor tail")
    end, reverse = budget, len(records)
    for k in range(len(records)-1, -1, -1):
        start = end-len(records[k][2])
        if start < switch:
            break
        end, reverse = start, k
    if (end, reverse) != (tick, cut):
        raise ValueError("inconsistent suffix offset")
    return cut, tick


def splice(own, partner, full):
    """Return the mandated tape and the ordinal position of its first foreign suffix draw."""
    first = partner if full else own
    pos = first["cut"]
    return first["tape"][:pos]+partner["tape"][partner["cut"]:], pos


def compare_pool(left, right, first, second):
    """The two planned tapes must exactly preserve the multiset of the two sources."""
    expected = Counter(map(tuple, left))
    expected.update(map(tuple, right))
    actual = Counter(map(tuple, first))
    actual.update(map(tuple, second))
    if expected != actual:
        raise ValueError("the intervention changed pooled lesson counts before truncation")


def make_pair(cfg, group, tasks, guard, *, replay=False):
    """Deterministic reconstruction is possible with the original training engine."""
    split, first, second = group
    params = cfg["student"]
    if not replay:
        exploration(cfg["steps"], params["epsilon_start"], params["epsilon_end"], params["anneal_fraction"])
    source, rows, costs = {}, [], []
    for method in cfg["order"]:
        arm = cfg["arms"][method]
        donor, planned = arm.get("donor"), {}
        for seed, partner in ((first, second), (second, first)):
            guard()
            begin = perf_counter()
            assigned = None
            if donor:
                own, other = source[donor, seed], source[donor, partner]
                assigned, pos = splice(own, other, arm["full"])
                planned[seed] = assigned
            prepare = perf_counter()-begin
            history, teaching = (reference if replay else train)(
                cfg, tasks, method, seed, first, guard, tape=assigned)
            elapsed = perf_counter()-begin
            job = split, seed, method, first, partner
            row, tape = audited(cfg, job, tasks, history, assigned, guard)
            raw = history["records"]
            k, paid = boundary(raw, cfg["switch"], cfg["steps"])
            digest = fingerprint(raw[:k])
            before = [item for item in history["snapshots"] if item["step"] <= cfg["switch"]]
            prefix = dict(draws=k, paid=paid, history=digest, q=fingerprint(before),
                          tape=fingerprint(tape[:k]), suffix=fingerprint(tape[k:]))
            row["prefix"] = prefix
            if donor:
                # The exchange is fixed before this student's first draw.
                if len(tape) <= pos or tape[:pos] != assigned[:pos] or len(assigned)-pos < 256:
                    raise ValueError("incomplete frozen prefix")
                if not arm["full"] and (raw[:k] != own["records"] or prefix["q"] != own["q"]):
                    raise ValueError("personal prefix mismatch before exchange")
                if assigned[pos:] != other["tape"][other["cut"]:]:
                    raise ValueError("the wrong suffix was assigned")
                late = peer_match(assigned[pos:], tape[pos:])
                row["exchange"] = dict(
                    at=pos, prefix_source=partner if arm["full"] else seed, suffix_source=partner,
                    source_prefix=fingerprint(assigned[:pos]), source_suffix=fingerprint(assigned[pos:]),
                    paid_at=sum(len(r[2]) for r in raw[:pos]), suffix_match=late)
            else:
                source[method, seed] = dict(tape=tape, cut=k, records=raw[:k], q=prefix["q"])
                if method == "bridge" and (source["live", seed]["records"] != raw[:k]
                                           or source["live", seed]["q"] != prefix["q"]):
                    raise ValueError("the two instructors have different openings")
            rows.append(row)
            costs.append([elapsed, teaching+prepare, perf_counter()-begin])
            del history, raw, before
        if donor:
            compare_pool(source[donor, first]["tape"], source[donor, second]["tape"],
                         planned[first], planned[second])
    validate(cfg, group, rows)
    return rows, costs


def verify_match(info, n, m):
    if (min(n, m) <= 0 or info["draws"] != m or info["donor_draws"] != n
            or not 0 <= info["task_tv"] <= 1 or info["overlap"] != min(m, n)/max(m, n)
            or info["padded"] != max(0, m-n) or info["unused"] != max(0, n-m)):
        raise ValueError("inconsistent recipient exposure")


def validate(cfg, group, rows):
    """Check all links again on reload. Reuse the full-tape receipt checker for live and peer."""
    roster = [(m, seed) for m in cfg["order"] for seed in group[1:]]
    if [(x["method"], x["seed"]) for x in rows] != roster:
        raise ValueError("incorrect W roster")
    by_id = dict(zip(roster, rows, strict=True))
    subset = dict(cfg, order=["live", "peer"], arms={m: cfg["arms"][m] for m in ("live", "peer")})
    check_rows(subset, group, [r for r in rows if r["method"] in subset["order"]])
    for key, r in by_id.items():
        name, seed = key
        partner = group[1] if group[2] == seed else group[2]
        n = sum(map(sum, r["draws"]))
        prefix = r["prefix"]
        if (len(r["paid"]) != 20 or len(r["draws"]) != 20 or len(r["wins"]) != 5
                or not all(len(v) == 5 and sum(v) == 2000 for v in r["paid"])
                or not all(len(v) == 5 and min(v) >= 0 and sum(v) > 0 for v in r["draws"])
                or n != r["episodes"]+int(bool(r["cut"])) or not 0 <= r["cut"] < 24
                or not 0 <= sum(r["wins"]) <= r["episodes"] or not 0 < r["distinct"] <= 1072
                or not 0 < prefix["draws"] <= n-256 or not cfg["switch"] <= prefix["paid"] < cfg["switch"]+24
                or prefix["draws"] != sum(map(sum, r["draws"][:cfg["switch"]//cfg["stride"]]))
                or not r["policy"] or any(len(r[k]) != 64 for k in ("learning", "decisions", "tape", "q", "audit"))):
            raise ValueError("invalid W training evidence")
        arm = cfg["arms"][name]
        if name != "peer":
            opening = by_id["live", seed]["prefix"]
            if any(prefix[k] != opening[k] for k in ("draws", "paid", "history", "q", "tape")):
                raise ValueError("expected identical initial training")
        if arm["mode"] == "live":
            if sum(r["reasons"].values()) != n or "exchange" in r or "peer" in r:
                raise ValueError("bad instructor evidence")
            continue
        link, match = r["exchange"], r["peer"]
        owner = partner if arm["full"] else seed
        early = by_id[arm["donor"], owner]["prefix"]
        donor = by_id[arm["donor"], partner]
        late = donor["prefix"]
        pos = early["draws"]
        suffix_len = sum(map(sum, donor["draws"]))-late["draws"]
        if (link["at"] != pos or link["prefix_source"] != owner or link["suffix_source"] != partner
                or link["source_prefix"] != early["tape"] or link["source_suffix"] != late["suffix"]
                or match["donor"] != partner or not 0 < link["paid_at"] < 40000
                or not arm["full"] and link["paid_at"] != early["paid"]
                or match["tail_steps"]+match["common_steps"] != 40000
                or (match["tail_steps"] > 0) != (match["padded"] > 0)):
            raise ValueError("bad W schedule link")
        verify_match(match, pos+suffix_len, n)
        verify_match(link["suffix_match"], suffix_len, n-pos)
    for seed in group[1:]:
        if by_id["late", seed]["exchange"]["source_suffix"] != by_id["peer", seed]["exchange"]["source_suffix"]:
            raise ValueError("different late tapes in early comparison")
