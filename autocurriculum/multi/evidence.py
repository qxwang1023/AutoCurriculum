"""Keep all competitors and controls visible. Never consult S during design."""
from statistics import fmean

from ..codec import ROOT
from ..metrics import auc, column_means
from .design import load_run
from .development import merit, pair, read_development, summary


def details(rows):
    t = summary(rows)
    t["bucket_area"] = [auc(rows[0]["steps"],values) for values in zip(*t["buckets"],strict=True)]
    t["window_share"] = [column_means([[x/sum(v) for x in v] for v in group])
                         for group in zip(*(r["starts"] for r in rows),strict=True)]
    t["phase_share"] = []
    for i in range(0,len(t["window_share"]),4):
        count = [sum(col) for col in zip(*(v for row in rows for v in row["starts"][i:i+4]),strict=True)]
        t["phase_share"].append([c/sum(count) for c in count])
    t["by_split"] = {name:{stat:fmean(r[stat] for r in rows if r["split"]==name)
                             for stat in ("auc","end","b5","forget")}
                     for name in sorted({r["split"] for r in rows})}
    return t


def design_rows(reg, root=ROOT, guard=lambda:None):
    base = reg["development_run"]
    weight = reg["candidates"]["balance_weight"]
    reference = read_development(base,root)["rows"]
    allrows = dict(reference)
    baseline = {name:details(group) for name,group in reference.items()}
    designs = []
    for path in sorted((root/"configs/design").glob("???.json")):
        guard()
        number = path.stem
        folder,cfg,_ = load_run(number,root)
        trial = cfg["trial"]
        rows = read_development(number,root)["rows"]
        active = rows["a"+number]
        control = rows.get("c"+number)
        relative = pair(active,reference["uniform"])
        parent = trial["parent"]
        key = "a"+parent if parent.isdecimal() and parent != base else "uniform"
        changes = pair(active,allrows[key])
        entry = dict(id=number,trial=trial,active=details(active),control=None,
                     delta=relative,against_parent=changes,score=merit(relative,weight))
        if control is not None:
            entry.update(control=details(control),against_control=pair(active,control))
        allrows.update(rows)
        designs.append(entry)
    return dict(baseline=baseline,designs=designs)


def validation_rows(reg, root=ROOT):
    number = reg["selection_run"]
    data = read_development(number,root)
    return {m:details(group) for m,group in data["rows"].items()}
