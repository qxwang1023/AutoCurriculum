"""Human-readable exports from the same score records as the interface."""
from ..multi.exports import split_rows
from .metrics import MAIN, SCALARS
from .sensitivity import CONTRASTS


def columns(values, prefix):
    return {prefix+str(i+1): v for i,v in enumerate(values)}


def students(rows,cfg):
    for method in cfg["order"]:
        for row in rows[method]:
            yield dict(split=row["split"],seed=row["seed"],method=method,
                       shared_teacher_seed=row["shared"],partner_seed=row["partner"],
                       steps=cfg["steps"],extra_steps=0,
                       **{k:row[k] for k in SCALARS},shift=row["shift"],
                       reached=row["reached"],censored=row["censored"],
                       **{"n_"+k:v for k,v in row["counts"].items()},
                       **columns(row["by_bucket"][-1],"end_B"),
                       **columns(row["draws"],"draws_B"),**columns(row["wins"],"wins_B"),
                       **columns([round(x*cfg["steps"]) for x in row["step_share"]],"steps_B"))


def timelines(rows,cfg):
    for m in cfg["order"]:
        for row in rows[m]:
            for j,step in enumerate(row["steps"]):
                counts = row["starts"][j-1] if j else [0]*5
                paid = [round(v*cfg["stride"]) for v in row["step_windows"][j-1]] if j else [0]*5
                yield dict(method=m,split=row["split"],seed=row["seed"],step=step,
                           macro=row["macro"][j],forget=row["forgetting"][j],
                           **columns(row["by_bucket"][j],"B"),
                           **columns(counts,"draws_B"),**columns(paid,"paid_B"))


def pairs(rows):
    reference = {(m,r["split"],r["seed"]):r for m,group in rows.items() for r in group}
    for left,right in CONTRASTS:
        for a in rows[left]:
            b = reference[right,a["split"],a["seed"]]
            yield dict(contrast=left+"-"+right,split=a["split"],seed=a["seed"],
                       **{k:float(a["exact"][k]-b["exact"][k]) for k in MAIN},
                       **{k:float(a[k]-b[k]) for k in ("b5","worst","forget","shift")})


def interval_rows(payload):
    for name,results in payload["effects"].items():
        for k,x in results.items():
            yield dict(contrast=name,metric=k,primary=int(x["primary"]),
                       **{f:x.get(f) for f in ("mean","sd","low","high","adjusted_low","adjusted_high",
                           "verdict","positive","ties","negative","pair_positive","pair_ties","pair_negative",
                           "worst","best")},**x["splits"])


def exposures(payload):
    table = payload["table"]
    cfg = payload["config"]
    for m in cfg["order"]:
        for j,(x,y) in enumerate(zip(table[m]["draw_windows"],table[m]["step_windows"],strict=True)):
            yield dict(method=m,from_step=j*cfg["stride"],until_step=(j+1)*cfg["stride"],
                       **columns(x,"starts_B"),**columns(y,"paid_B"))


def failures(misses):
    for e in misses:
        h,v,f = e["start"]
        x,y,z = e["state"]
        a,b,c = e["row"] or (None,)*3
        yield dict(split=e["split"],seed=e["seed"],method=e["method"],bucket=e["b"]+1,
                   bucket_index=e["i"],task=e["task"],height=h,velocity=v,fuel=f,
                   actions=" ".join(e["path"]),loss_step=e["first"],at_height=x,
                   at_velocity=y,at_fuel=z,group=e["group"],kind=e["kind"],
                   action=e["action"],feasible=" ".join(map(str,e["possible"])),q0=a,q1=b,q2=c)


def per_origin(origins,cfg):
    scale = 2*(cfg["steps"]//cfg["stride"])
    for (b,h,v,f),arms in sorted(origins.items()):
        row = dict(bucket=b+1,height=h,velocity=v,fuel=f,pairs=arms["live"][0])
        for m in cfg["order"]:
            n,units,wins = arms[m]
            row[m+"_auc"] = units/(scale*n)
            row[m+"_wins"] = wins
            row[m+"_end"] = wins/n
        yield row


def development_rows(payload):
    dev = payload["development"]
    for stage,items in [("E",dev["E"]),("G",dev["G"]["ranking"])]:
        for row in items:
            a,b,c,d = row["effects"]
            yield dict(panel=stage,trial=row["id"],matched=int(row["adequate"]),score=row["score"],
                       auc_over_peer=a,end_over_peer=b,auc_over_clock=c,end_over_clock=d)


def exports(rows,peers,origins,misses,payload):
    cfg = payload["config"]
    yield "students",students(rows,cfg)
    yield "timeline",timelines(rows,cfg)
    yield "means",split_rows(payload)
    yield "pairs",pairs(rows)
    yield "intervals",interval_rows(payload)
    yield "shares",exposures(payload)
    yield "peers",iter(peers)
    if misses:
        yield "errors",failures(misses)
    yield "origins",per_origin(origins,cfg)
    yield "development",development_rows(payload)
