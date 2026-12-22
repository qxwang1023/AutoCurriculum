"""Apply the preregistered development and validation rankings without tuning on S."""
from ..codec import ROOT, fingerprint, read_json
from ..runtime import Budget, exclusive
from .design import load_run, plan, prepare, study
from .development import merit, pair, read_development
from .runner import receipt


def rank(candidates, limit=None):
    if len({c["id"] for c in candidates})!=len(candidates):
        raise ValueError("duplicate recipe ID")
    ordered=sorted(candidates,key=lambda c:(-c["score"],int(c["id"])))
    return ordered[:limit]


def checked_rows(number,root,timer):
    folder,cfg,meta=load_run(number,root)
    evidence=read_development(number,root)
    if cfg["stage"]=="development" and cfg!=plan(number,root):
        raise ValueError("historical recipe changed")
    for key in meta["jobs"]:
        timer.between()
        if not receipt(folder,meta,key):
            raise ValueError("unfinished input to model selection")
    expected=[(s,seed) for s,ss in cfg["splits"].items() for seed in ss]
    for rows in evidence["rows"].values():
        if [(r["split"],r["seed"]) for r in rows]!=expected:
            raise ValueError("incomplete seed roster")
    return cfg,evidence["rows"],dict(identity=meta["identity"],rows=evidence["digest"])


def shortlist(root,timer):
    reg,_=study(root)
    options=reg["candidates"]
    baseline=reg["development_run"]
    _,comparators,signature=checked_rows(baseline,root,timer)
    runs=sorted(p.stem for p in (root/"configs/design").glob("???.json"))
    if not options["shortlist"]<=len(runs)<=options["limit"]:
        raise ValueError("need a complete preregistered development sequence")
    if runs!=[f"{i:03d}" for i in range(16,16+len(runs))]:
        raise ValueError("non-contiguous candidate roster")
    candidates=[]
    inputs={baseline:signature}
    for number in runs:
        cfg,rows,inputs[number]=checked_rows(number,root,timer)
        name="a"+number
        effect=pair(rows[name],comparators["uniform"])
        score=merit(effect,options["balance_weight"])
        candidates.append(dict(id=number,score=score,delta=effect,recipe=cfg["trial"]["recipe"],
                               control=cfg["trial"]["control"]))
    ordered=rank(candidates)
    return dict(phase="shortlist",inputs=inputs,ranking=ordered,shortlist=ordered[:options["shortlist"]])


def choose(root,timer):
    reg,_=study(root)
    opts=reg["candidates"]
    number=reg["selection_run"]
    prior=read_json(root/"runs"/number/"decision.json")
    if shortlist(root,timer)!=prior:
        raise ValueError("shortlist no longer matches development evidence")
    cfg,rows,source=checked_rows(number,root,timer)
    if cfg!=plan(number,root,decision=prior):
        raise ValueError("selection configuration changed")
    final=[]
    for item in prior["shortlist"]:
        key=item["id"]
        active=rows["a"+key]
        vs_uniform=pair(active,rows["uniform"])
        vs_control=pair(active,rows["c"+key])
        score=(merit(vs_uniform,opts["balance_weight"])
               +opts["feedback_weight"]*merit(vs_control,opts["balance_weight"]))
        final.append(dict(id=key,score=score,delta=vs_uniform,feedback=vs_control,
                          recipe=item["recipe"],control=item["control"]))
    ordered=rank(final)
    return dict(phase="selection",source=source,prior=fingerprint(prior),ranking=ordered,winner=ordered[0])


def decide(phase,*,minutes=3,root=ROOT,start=None):
    timer=Budget(minutes,root,start=start)
    timer.between()
    with exclusive(root):
        registered,_=study(root)
        if phase=="shortlist":
            number=registered["selection_run"]
            result=shortlist(root,timer)
        elif phase=="choose":
            number=registered["study_run"]
            result=choose(root,timer)
        else:
            raise ValueError("unknown decision")
        folder,_,meta=prepare(number,root,resume=True,decision=result)
        if phase=="choose":
            from .seal import register_analysis
            register_analysis(folder,meta,result,registered)
        print(phase,"plan",number,"identity",meta["identity"])
        for entry in result["ranking"]:
            effect=entry["delta"]
            print(entry["id"], f"score={entry['score']:+.6f}", f"area={effect['auc']['mean']:+.6f}",
                  f"end={effect['end']['mean']:+.6f}")
        return result
