"""Read-only R exports. Clock remains an alias, with five student groups."""
from ..feedback.metrics import MAIN
from ..feedback.tables import (students,timelines,interval_rows,exposures,failures,
                                per_origin)
from ..multi.exports import split_rows
from .sensitivity import resolve


def differences(rows,payload):
    lookup={(m,r["split"],r["seed"]):r for m,group in rows.items() for r in group}
    for label in payload["effects"]:
        x,y=(resolve(k,payload["clock"]) for k in label.split("-"))
        for a in rows[x]:
            b=lookup[y,a["split"],a["seed"]]
            yield dict(contrast=label,left=x,right=y,split=a["split"],seed=a["seed"],
                       **{k:float(a["exact"][k]-b["exact"][k]) for k in MAIN},
                       **{k:a[k]-b[k] for k in ("b5","worst","forget","restricted_steps","shift")})


def history(misses):
    for row,e in zip(failures(misses),misses,strict=True):
        data=e["support"]
        yield dict(**row,opens_at=e["opens"],higher_tried=e["higher_tried"],higher_soft=e["higher_soft"],
                   visits=data["visits"],initial=data["initial"],same_fuel=data["same"],
                   lower_fuel=data["lower"],**{"visits_a"+str(i):v for i,v in enumerate(data["actions"])},
                   **{"won_a"+str(i):v for i,v in enumerate(data["soft"])})


def intermediate(rows):
    for m,group in rows.items():
        for row in group:
            for bucket,(seen,seen_miss,new,new_miss) in enumerate(row["coverage"],1):
                yield dict(method=m,split=row["split"],seed=row["seed"],bucket=bucket,
                           intermediate_seen=seen,seen_misses=seen_miss,never_seen=new,unseen_misses=new_miss)


def development(payload):
    entry=payload["development"]
    for stage in ("W","Y"):
        trial=entry[stage]
        for panel,ranked in (("U",[x["rank"] for x in trial["trials"]]),(stage,trial["shortlist"])):
            for r in ranked:
                a,b,c,d=r.get("effects",[None]*4)
                yield dict(stage="fuel" if stage=="W" else "teacher",panel=panel,trial=r["id"],
                           matched=int(r["adequate"]) if stage=="Y" else None,score=r["score"],
                           auc_over_peer=a,end_over_peer=b,auc_over_clock=c,end_over_clock=d)


def reasons(rows):
    keys=sorted({k for r in rows["live"] for k in r["reasons"]})
    for x in rows["live"]:
        yield dict(split=x["split"],seed=x["seed"],draws=x["draw_count"],
                   **{k:x["reasons"].get(k,0) for k in keys})


def exports(rows,peers,origins,misses,alignment,payload):
    cfg=payload["config"]
    yield "students",students(rows,cfg)
    yield "timeline",timelines(rows,cfg)
    yield "means",split_rows(payload)
    yield "pairs",differences(rows,payload)
    yield "intervals",interval_rows(payload)
    yield "shares",exposures(payload)
    yield "peers",iter(peers)
    if misses:
        yield "errors",history(misses)
    yield "origins",per_origin(origins,cfg)
    yield "development",development(payload)
    yield "overlap",intermediate(rows)
    yield "decisions",reasons(rows)
    yield "partners",iter(alignment)
    yield "local",iter(payload["sensitivity"]["local"])
