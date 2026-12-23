"""CSV tables use the same complete student records as the Z viewer."""
from ..feedback.tables import students,interval_rows,exposures,per_origin,columns
from ..multi.exports import split_rows
from .statistics import CONTROLS,METRICS
from .subsets import export as subset_rows


def blocks(payload):
    for key,series in payload["blocks"].items():
        for metric,levels in series.items():
            for r in levels:
                yield dict(contrast=key,metric=metric,size=r["size"],first=r["offset"]+1,
                           last=r["size"]+r["offset"],mean=r["mean"],positive=r["positive"],
                           tied=r["ties"],negative=r["negative"],**r["splits"])


def pairs(rows):
    for base in CONTROLS:
        for a,b in zip(rows["live"],rows[base],strict=True):
            if (a["split"],a["seed"])!=(b["split"],b["seed"]):
                raise ValueError("mismatched student pair")
            yield dict(split=a["split"],seed=a["seed"],control=base,
                       **{k:float(a["exact"][k]-b["exact"][k]) for k in METRICS+("strict",)},
                       **{k:a[k]-b[k] for k in ("b5","forget","shift","worst","restricted_steps")})


def errors(misses):
    for e in misses:
        h,v,f=e["start"]
        x,y,g=e["state"]
        yield dict(split=e["split"],seed=e["seed"],method=e["method"],task=e["task"],bucket=e["b"]+1,
                   index=e["i"],height=h,velocity=v,fuel=f,path=" ".join(e["path"]),step=e["first"],
                   at_height=x,at_velocity=y,at_fuel=g,action=e["action"],kind=e["kind"],
                   maximizers=" ".join(str(a) for a in range(3) if (1<<a)&e["mask"]),
                   viable=" ".join(map(str,e["possible"])))


def curves(payload):
    for m in payload["config"]["order"]:
        table=payload["table"][m]
        for i,rate in enumerate(table["macro"]):
            yield dict(method=m,step=i*2000,macro=rate,forget=table["forgetting"][i],
                       **columns(table["by_bucket"][i],"B"))


def with_omissions(origins,cfg,omissions):
    for entry in per_origin(origins,cfg):
        key=entry["bucket"]-1,entry["height"],entry["velocity"],entry["fuel"]
        yield dict(entry,**omissions[key])


def exports(payload,rows,peers,misses,origins,omissions):
    cfg=payload["config"]
    yield "students",students(rows,cfg)
    yield "means",split_rows(payload)
    yield "pairs",pairs(rows)
    yield "intervals",interval_rows(payload)
    yield "blocks",blocks(payload)
    yield "subsets",subset_rows(payload)
    yield "shares",exposures(payload)
    yield "local",iter(payload["local"])
    yield "peers",iter(peers)
    yield "origins",with_omissions(origins,cfg,omissions)
    yield "checkpoints",curves(payload)
    if misses:
        yield "errors",errors(misses)
