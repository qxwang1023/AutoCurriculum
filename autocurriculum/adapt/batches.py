"""One pair of adjacent, independent students in every preassigned arm."""
from time import perf_counter

from ..codec import fingerprint
from ..feedback.engine import train
from ..feedback.metrics import peer_match
from ..metrics import training_stats
from ..multi.failure import step_counts
from ..precision.policies import pack, verify
from ..training import learning_digest
from .transcript import inspect


def audited(cfg, job, tasks, history, donor, guard):
    proof, fit = inspect(cfg, job, tasks, history, donor, guard)
    records = history["records"]
    stats = training_stats(history, cfg)
    tape = [r[:2] for r in records]
    policy = pack(history["snapshots"])
    verify(history["snapshots"], policy)
    row = dict(seed=job[1], method=job[2], q=proof["q"], explored=proof["explored"],
               reasons=proof["reasons"], audit=fingerprint(proof), policy=policy,
               draws=stats["starts"], paid=step_counts(records, cfg["steps"], cfg["stride"]),
               episodes=stats["episodes"], wins=stats["wins"], distinct=len(set(map(tuple, tape))),
               cut=len(records[-1][2]) if not records[-1][3] else 0,
               learning=learning_digest(history), decisions=fingerprint(history["decisions"]),
               tape=fingerprint(tape))
    if fit:
        row["training_evidence"] = [[*key, *values] for key, values in sorted(fit.items())]
    if donor is not None:
        shared = sum(len(r[2]) for r in records[:len(donor)])
        row["peer"] = dict(donor=job[4], source=fingerprint(donor), common_steps=shared,
                           tail_steps=40000-shared, **peer_match(donor, tape))
    return row, tape


def dyad(cfg, group, tasks, guard):
    name, first, second = group
    rows, costs, donors = [], [], {}
    leaders = {a["donor"] for a in cfg["arms"].values() if a["mode"] == "yoked"}
    for method in cfg["order"]:
        arm = cfg["arms"][method]
        for seed, other in ((first, second), (second, first)):
            guard()
            donor = donors.pop((arm["donor"], other)) if arm["mode"] == "yoked" else None
            begin = perf_counter()
            history, teacher = train(cfg, tasks, method, seed, first, guard, tape=donor)
            elapsed = perf_counter()-begin
            job = name, seed, method, first, other
            row, tape = audited(cfg, job, tasks, history, donor, guard)
            if method in leaders:
                donors[method, seed] = tape
            rows.append(row)
            costs.append([elapsed, teacher, perf_counter()-begin])
            del history
    if donors:
        raise ValueError("unassigned donor")
    return rows, costs


def check_rows(cfg, group, rows):
    _, first, second = group
    order = [(m, k) for m in cfg["order"] for k in (first, second)]
    leaders = {a["donor"] for a in cfg["arms"].values() if a["mode"] == "yoked"}
    sources = {}
    for (method, seed), row in zip(order, rows, strict=True):
        arm = cfg["arms"][method]
        draws = sum(map(sum, row["draws"]))
        if ((method, seed) != (row["method"], row["seed"])
                or row["episodes"] + int(bool(row["cut"])) != draws
                or not 0 <= row["cut"] < 24 or not 0 < row["distinct"] <= min(draws, 1072)
                or len(row["wins"]) != 5 or not 0 <= sum(row["wins"]) <= row["episodes"]
                or not 0 <= row["explored"] <= 40000 or not row["policy"]
                or any(len(row[k]) != 64 for k in ("learning", "decisions", "tape", "q", "audit"))
                or len(row["draws"]) != 20 or len(row["paid"]) != 20
                or bool(row.get("training_evidence")) != (cfg["number"] == "1001" and method == "clock")):
            raise ValueError("invalid student metadata")
        for d, s in zip(row["draws"], row["paid"], strict=True):
            if (len(d) != 5 or len(s) != 5 or sum(s) != 2000 or not sum(d)
                    or any(type(v) is not int or v < 0 for v in d+s)):
                raise ValueError("invalid practice window")
        if arm["mode"] == "live" and sum(row["reasons"].values()) != draws:
            raise ValueError("incomplete training evidence")
        if method in leaders:
            sources[method, seed] = row["tape"], draws
        if arm["mode"] == "yoked":
            other = second if seed == first else first
            sha, n = sources.pop((arm["donor"], other))
            p = row["peer"]
            if (p["source"] != sha or p["donor"] != other or p["donor_draws"] != n
                    or p["draws"] != draws or p["overlap"] != min(n, draws)/max(n, draws)
                    or p["padded"] != max(0, draws-n) or p["unused"] != max(0, n-draws)
                    or not 0 <= p["task_tv"] <= 1 or not 0 <= p["tail_steps"] < 40000
                    or p["tail_steps"]+p["common_steps"] != 40000 or (draws > n) != bool(p["tail_steps"])):
                raise ValueError("incorrect donor or tape summary")
        elif "peer" in row:
            raise ValueError("unexpected transfer")
    if sources:
        raise ValueError("missing peer schedule")
