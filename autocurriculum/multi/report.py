"""Reconstruct the cross-partition evidence from committed training and score files."""
from pathlib import Path
from tempfile import TemporaryDirectory

from ..codec import ROOT, atomic, canonical, hash_bytes, hash_file, read_json
from ..runtime import Budget, exclusive, working_set_peak
from .design import study
from .diagnostics import supplementary
from .evidence import design_rows, validation_rows
from .exports import tables, csv_bytes
from .failure import diagnose
from .inference import analyze
from .origins import summarize as origin_summary
from .seal import checked_lock
from .tables import collect
from .view import page


def reconstruct(number,root,timer):
    folder,cfg,meta,assignment,digest = checked_lock(number,root,timer)
    reg,_ = study(root)
    rows,failures,replay,checked = collect(root,folder,cfg,meta,assignment,digest,timer)
    results = analyze(rows,cfg,reg["confirmation"],timer.between)
    sensitivity = supplementary(root,folder,cfg,assignment,digest,rows,results,timer)
    sensitivity["origins"] = origin_summary(root,folder,cfg,assignment,digest,results,timer,replay=replay)
    retrospective = diagnose(root,folder,cfg,meta,assignment,digest,failures,timer,rows)
    design = design_rows(reg,root,timer.between)
    validation = validation_rows(reg,root)
    choice = read_json(folder/"decision.json")
    selection = read_json(root/"runs"/reg["selection_run"]/"decision.json")
    hashes = dict(lock=digest,scores=hash_file(folder/"scores.json"),
                  identity=meta["identity"],assignment=meta["assignment"],protocol=assignment["protocol"])
    payload = dict(config=cfg,analysis=reg["confirmation"],counts=assignment["counts"],
                   hashes=hashes,checked=checked,failures=failures,**retrospective,**results,**sensitivity,
                   development=design,validation=validation,choice=choice,selection=selection)
    return payload,rows,replay


def build(number,minutes=20,*,root=ROOT,start=None):
    timer = Budget(minutes,root,start=start,allow_acceptance=True)
    timer.between()
    with exclusive(root):
        payload,rows,replay = reconstruct(number,root,timer)
        dest = root/"report"
        dest.mkdir(exist_ok=True)
        with TemporaryDirectory(prefix=".build-",suffix=".tmp",dir=dest) as tmp:
            stage = Path(tmp)
            names = []
            checksums = {}
            def write(name,body):
                timer.between()
                atomic(stage/name,body)
                checksums[name] = hash_bytes(body)
                names.append(name)
            for name,records in tables(rows,payload["config"],payload,payload["development"],
                                       payload["validation"]).items():
                write(name+".csv",csv_bytes(records))
            payload["exports"] = checksums.copy()
            if payload["failure_case"]:
                write("split_failure.json",canonical(payload["failure_case"])+b"\n")
            write("multisplit.json",canonical(payload)+b"\n")
            # Numeric fuel keys become strings in JSON. Render from the staged
            # file so a rebuild from the published evidence has the same bytes.
            published = read_json(stage/"multisplit.json")
            write("multisplit.html",page(ROOT,published,replay,stage,study=root))
            timer.between()
            for name in names:
                if hash_file(stage/name)!=checksums[name]:
                    raise ValueError("staged file differs from its source")
            timer.between()
            for name in names:
                (stage/name).replace(dest/name)
        for name,metrics in payload["comparisons"].items():
            for metric,result in metrics.items():
                if result["primary"]:
                    print(name,metric,f"{result['mean']:+.6f} [{result['adjusted_low']:+.6f}, "
                          f"{result['adjusted_high']:+.6f}]",result["positive"],"positive",result["verdict"])
        print(len(names),"reports built from saved outcomes. Peak MiB",round((working_set_peak() or 0)/2**20,1))
        return payload
