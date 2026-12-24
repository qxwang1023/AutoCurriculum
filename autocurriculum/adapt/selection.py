"""Exact, prospective ranking of discovery candidates and fresh validation results."""
from fractions import Fraction

from ..codec import fingerprint, hash_file, read_json
from ..feedback.files import store
from ..feedback.metrics import balance
from .design import prepare, stage, trial
from .registration import registered
from .summaries import save


def mean(seq):
    values = list(seq)
    return sum(values, Fraction())/len(values)


def fraction_rows(result, key):
    return {name: {k: Fraction(v) for k, v in stats.items()}
            for name, stats in result["fractions"][key].items()}


def compare(answers, other):
    if not answers or set(answers) != set(other):
        raise ValueError("unpaired validation means")
    end = sorted(v["end"]-other[s]["end"] for s, v in answers.items())
    auc = mean(v["auc"]-other[s]["auc"] for s, v in answers.items())
    worst = mean(end[:2])
    score = (6*mean(end) + 3*auc + worst)/10
    return dict(score=str(score), area=float(auc), end=float(mean(end)), worst_two=float(worst))


def teacher(result, fixed, name="live", peer="peer"):
    observed = fraction_rows(result, name)
    personal = compare(observed, fraction_rows(result, peer))
    clock = compare(observed, fraction_rows(fixed, "clock"))
    if result["panel"] != fixed["panel"] or result["panel"] not in ("LD", "LT"):
        raise ValueError("different teacher and reference panels")
    return dict(score=str(min(Fraction(d["score"]) for d in (personal, clock))),
                personal=personal, clock=clock)


def fuel(result, name="cut"):
    if result["panel"] not in ("LD", "LF"):
        raise ValueError("not a fuel panel")
    vals = fraction_rows(result, name)
    score = mean(r["end"]-r["strict"]+r["auc"]/4 for r in vals.values())
    return dict(score=str(score))


def rank(items):
    if not items or len({d["id"] for d in items}) != len(items):
        raise ValueError("empty or duplicated ranking")
    return sorted(items, key=lambda d: (not d.get("matched", True), -Fraction(d["score"]), int(d["id"])))


def summarize_entry(plan, kind, number, result, fixed=None, suffix=""):
    if kind == "fuel":
        name = "cut"+suffix
        entry = fuel(result, name)
    else:
        name, peer = "live"+suffix, "peer"+suffix
        entry = teacher(result, fixed, name, peer)
        match = balance(result["table"][name], fixed["table"]["clock"], plan["match"])
        other = result["match"][name]
        entry.update(matched=match["adequate"] and other["adequate"],
                     peer_match=other["adequate"], fixed_match=match["adequate"],
                     step_gap=match["step"]["max_gap"], draw_gap=match["draw"]["max_gap"])
    data = result["table"][name]
    entry.update(id=number, area=data["auc"]["mean"], end=data["end"]["mean"],
                 errors=data["counts"], burn=data["burn"])
    return entry


def validation(root, number):
    plan, _, _ = registered(root)
    panel, kind = stage(number, plan)
    if panel not in ("LF", "LT"):
        raise ValueError("expected 1040 or 1041")
    return plan, kind


def discovery_ids(root, plan, kind):
    lo, hi = plan["discovery"][kind]
    nums = {str(i) for i in range(lo, hi+1)}
    trials = {n for n in nums if (root/"configs/adapt"/(n+".json")).is_file()}
    runs = {n for n in nums if (root/"runs"/n).exists()}
    if not trials or trials != runs:
        raise ValueError("missing discovery records or configurations")
    return sorted(trials)


def shortlist(timer, number):
    root = timer.root
    plan, kind = validation(root, number)
    folder = root/"runs"/number
    marker = folder/"shortlist.json"
    fresh = not marker.exists()
    if fresh and any((folder/n).exists() for n in ("config.json", "manifest.json", "batches")):
        raise ValueError("shortlist missing after validation enrollment")
    entries, trials, records, seen = [], {}, {}, set()
    fixed = save(timer, prepare(timer, plan["baseline"]), check=True)
    records[plan["baseline"]] = hash_file(root/"runs"/plan["baseline"]/"results.json")
    for num in discovery_ids(root, plan, kind):
        timer.between()
        spec = trial(root, num, plan, kind)
        signature = fingerprint(spec["fuel" if kind == "fuel" else "rule"])
        if signature in seen:
            raise ValueError("duplicate candidate")
        seen.add(signature)
        ctx = prepare(timer, num)
        result = save(timer, ctx, check=True)
        entries.append(summarize_entry(plan, kind, num, result, fixed))
        trials[num] = fingerprint(spec)
        records[num] = hash_file(root/"runs"/num/"results.json")
    order = rank(entries)
    result = dict(kind=kind, ranking=order, shortlist=[x["id"] for x in order[:3]],
                  trials=trials, results=records)
    result["digest"] = fingerprint(result)
    store(marker, result, timer, create=fresh)
    print("Frozen", kind, "shortlist", result["shortlist"], result["digest"], flush=True)
    return result


def select(timer, number):
    root = timer.root
    plan, kind = validation(root, number)
    context = prepare(timer, number)
    folder = context[0]
    marker = folder/"choice.json"
    fresh = not marker.exists()
    if fresh and (root/"runs"/plan["confirmation"]).exists():
        raise ValueError("cannot replace choice after confirmation enrollment")
    result = save(timer, context, check=True)
    ids = read_json(folder/"shortlist.json")["shortlist"]
    entries = [summarize_entry(plan, kind, n, result, result, n) for n in ids]
    order = rank(entries)
    decision = dict(kind=kind, ranking=order, winner=order[0]["id"],
                    shortlist=hash_file(folder/"shortlist.json"), results=hash_file(folder/"results.json"))
    decision["digest"] = fingerprint(decision)
    store(marker, decision, timer, create=fresh)
    print("Validated", kind, decision["winner"], decision["digest"], flush=True)
    return decision
