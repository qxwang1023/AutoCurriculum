"""Read development evidence only. No ability to score the sealed pool."""
from statistics import fmean

from ..codec import ROOT, fingerprint, read_json, write_json
from ..metrics import evaluate_curve, training_stats, column_means
from ..runtime import Budget, exclusive
from .design import batch_key, jobs, load_run, study
from .runner import load_batch


def row_for(info, stamp, split, seed, cfg):
    practice=training_stats(info["raw"],cfg)
    curve=evaluate_curve(info["dev"],cfg["target"])
    return dict(split=split,seed=seed,**curve,**practice,
                teacher_s=stamp["teacher_s"],training_s=stamp["training_s"])


def summary(rows):
    keys=("auc","end","b5","worst","forget","restricted_steps","train_success","length",
          "teacher_s","training_s","episodes")
    result={key:fmean(r[key] for r in rows) for key in keys}
    result["macro"]=column_means([r["macro"] for r in rows])
    result["buckets"]=[column_means(group) for group in zip(*(r["by_bucket"] for r in rows),strict=True)]
    result["reached"]=sum(r["reached"] is not None for r in rows)
    result["share"]=column_means([[n/sum(r["draws"]) for n in r["draws"]] for r in rows])
    return result


def read_development(number,root=ROOT):
    folder,cfg,meta=load_run(number,root)
    data=read_json(folder/"development.json")
    if (cfg["stage"]=="confirmation" or data["identity"]!=meta["identity"]
        or fingerprint(data["rows"])!=data["digest"]):
        raise ValueError("invalid development summary")
    return data


def pair(left,right):
    x={(r["split"],r["seed"]):r for r in left}
    y={(r["split"],r["seed"]):r for r in right}
    if x.keys()!=y.keys() or len(x)!=len(left) or len(y)!=len(right):
        raise ValueError("unmatched training pairs")
    out={}
    for stat in ("auc","end","b5","worst","forget","restricted_steps"):
        deltas={key:x[key][stat]-y[key][stat] for key in sorted(x)}
        splits={name:fmean(d for (s,_),d in deltas.items() if s==name)
                for name in sorted(set(s for s,_ in x))}
        out[stat]=dict(mean=fmean(splits.values()),splits=splits,wins=sum(v>0 for v in deltas.values()))
    return out


def merit(delta,weight):
    a,e=delta["auc"]["mean"],delta["end"]["mean"]
    return min(a,e)+weight*(a+e)


def summarize(number,minutes=3,*,start=None,root=ROOT):
    timer=Budget(minutes,root,start=start,allow_acceptance=True)
    timer.between()
    with exclusive(root):
        folder,cfg,meta=load_run(number,root)
        if cfg["stage"]=="confirmation":
            raise ValueError("confirmation is closed to development analysis")
        rows={m:[] for m in cfg["order"]}
        for split,seed,method in jobs(cfg):
            timer.between()
            info,stamp=load_batch(folder,meta,batch_key(split,seed,method))
            rows[method].append(row_for(info,stamp,split,seed,cfg))
        reg,assignment=study(root)
        if meta["assignment"]!=assignment["identity"]:
            raise ValueError("wrong partition manifest")
        ref=rows["uniform"] if "uniform" in rows else read_development(reg["development_run"],root)["rows"]["uniform"]
        effects={m:pair(group,ref) for m,group in rows.items()}
        scores={m:merit(v,reg["candidates"]["balance_weight"]) for m,v in effects.items()}
        table={m:summary(group) for m,group in rows.items()}
        data=dict(identity=meta["identity"],rows=rows,table=table,relative_to_uniform=effects,
                  merit=scores,digest=fingerprint(rows))
        path=folder/"development.json"
        if path.exists():
            if read_json(path)!=data:
                raise ValueError("previous development summary differs")
        else:
            timer.reserve(1024*1024)
            write_json(path,data)
        print("Dev only. Paired changes from partial uniform. Area and success as fractions.")
        for method,t in table.items():
            dx=effects[method]
            print(f"{method:10} auc={t['auc']:.5f} end={t['end']:.5f} B5={t['b5']:.5f} drop={t['forget']:.5f} "
                  f"dA={dx['auc']['mean']:+.5f} dE={dx['end']['mean']:+.5f} "
                  f"merit={scores[method]:+.5f} share="+"/".join(f"{q*100:.1f}" for q in t["share"]))
        return data
