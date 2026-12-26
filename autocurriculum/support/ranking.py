"""Rank discovery and validation trials using the precommitted rules."""
from fractions import Fraction

from ..codec import fingerprint, hash_file, read_json
from ..feedback.files import store
from ..feedback.metrics import balance
from .design import prepare, stage, trial, verify
from .registry import registered
from .results import summarize
from .workflow import envelope


def mean(values):
    data = list(values)
    if not data:
        raise ValueError("empty average")
    return sum(data, Fraction(0)) / len(data)


def fraction_rows(result, method):
    return {split: {k: Fraction(x) for k, x in metrics.items()}
            for split, metrics in result["fractions"][method].items()}


def compare(answers, other):
    if len(answers) < 2 or answers.keys() != other.keys():
        raise ValueError("unpaired confirmation of development ranking")
    gains = sorted(r["end"]-other[k]["end"] for k, r in answers.items())
    area = mean(r["auc"]-other[k]["auc"] for k, r in answers.items())
    final, tail = mean(gains), mean(gains[:2])
    return dict(score=str((6*final+3*area+tail)/10), area=float(area),
                end=float(final), worst_two=float(tail))


def rank(items):
    if not items or len({item["id"] for item in items}) != len(items):
        raise ValueError("missing or repeated candidates")
    return sorted(items, key=lambda r: (not r.get("matched", True), -Fraction(r["score"]), int(r["id"])))


def validation(timer, number):
    plan, _, _ = registered(timer.root)
    panel, kind = stage(plan, number)
    if panel not in ("SF", "ST"):
        raise ValueError("only an independent validation panel can make a selection")
    return plan, kind


def candidate_ids(root, plan, kind):
    lo, hi = plan["discovery"][kind]
    possible = [str(i) for i in range(lo, hi+1)]
    docs = [x for x in possible if (root / "configs/support" / (x+".json")).exists()]
    runs = [x for x in possible if (root / "runs" / x).exists()]
    if not docs or docs != runs:
        raise ValueError("at least one trial and a record for every proposed candidate are required")
    return docs


def fuel_score(ratios):
    return mean(r["end"] + r["firm"] - r["strict"] + r["auc"]/4 for r in ratios.values())


def entry(plan, kind, tag, result, baseline, suffix=""):
    method = ("live" if kind == "teacher" else "cut")+suffix
    data = result["table"][method]
    values = fraction_rows(result, method)
    out = dict(id=tag, area=data["auc"]["mean"], end=data["end"]["mean"],
               firm=data["firm"]["mean"], path=data["path"]["mean"],
               errors=data["counts"], burn=data["burn"])
    if kind == "fuel":
        if result["panel"] not in ("SD", "SF"):
            raise ValueError("fuel selection cannot read another panel")
        out["score"] = str(fuel_score(values))
    else:
        if result["panel"] not in ("SD", "ST") or result["panel"] != baseline["panel"]:
            raise ValueError("teacher selection requires the same development roster")
        peer = compare(values, fraction_rows(result, "peer"+suffix))
        fixed = compare(values, fraction_rows(baseline, "clock"))
        pc = result["match"][method]
        fc = balance(data, baseline["table"]["clock"], plan["match"])
        out.update(peer=peer, fixed=fixed, feedback_match=pc["adequate"], fixed_match=fc["adequate"],
                   maximum_gap=fc["step"]["max_gap"], matched=pc["adequate"] and fc["adequate"],
                   score=str(min(Fraction(d["score"]) for d in (peer, fixed))))
    return out


def discovery(timer, plan, kind):
    fixed = summarize(timer, prepare(timer, plan["baseline"]), verbose=False)
    source = {plan["baseline"]: hash_file(timer.root / "runs" / plan["baseline"] / "results.json")}
    candidates, specs, seen = [], {}, set()
    for tag in candidate_ids(timer.root, plan, kind):
        timer.between()
        spec = trial(timer.root, plan, tag, kind)
        seen_key = fingerprint(spec["rule"] if kind == "teacher" else spec["fuel"])
        if seen_key in seen:
            raise ValueError("duplicated candidate")
        seen.add(seen_key)
        specs[tag] = fingerprint(spec)
        ctx = prepare(timer, tag)
        result = summarize(timer, ctx, verbose=False)
        source[tag] = hash_file(ctx.folder / "results.json")
        candidates.append(entry(plan, kind, tag, result, fixed))
    return candidates, source, specs


def shortlist(timer, number):
    plan, kind = validation(timer, number)
    folder = timer.root / "runs" / number
    path = folder / "shortlist.json"
    fresh = not path.exists()
    if fresh and any((folder / name).exists() for name in ("config.json", "manifest.json", "batches")):
        raise ValueError("shortlisting is closed")
    entries, results, specs = discovery(timer, plan, kind)
    order = rank(entries)
    summary = envelope(dict(kind=kind, ranking=order, shortlist=[v["id"] for v in order[:3]],
                            trials=specs, results=results))
    store(path, summary, timer, create=fresh)
    print("Frozen", kind, summary["shortlist"], summary["digest"], flush=True)
    return summary


def select(timer, number):
    plan, kind = validation(timer, number)
    ctx = prepare(timer, number)
    folder = ctx.folder
    path = folder / "choice.json"
    fresh = not path.exists()
    if fresh and any((timer.root / "runs" / plan[s]).exists() for s in ("confirmation", "stress")):
        raise ValueError("cannot replace a lost choice")
    source = folder / "shortlist.json"
    shortlist_info = verify(read_json(source))
    result = summarize(timer, ctx, verbose=False)
    ranking = rank([entry(plan, kind, n, result, result, n) for n in shortlist_info["shortlist"]])
    response = envelope(dict(kind=kind, ranking=ranking, winner=ranking[0]["id"],
                             shortlist=hash_file(source), results=hash_file(folder / "results.json")))
    store(path, response, timer, create=fresh)
    print("Selected", kind, response["winner"], response["digest"], flush=True)
    return response
