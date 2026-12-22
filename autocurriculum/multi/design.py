"""Immutable plans, per-job identities and training-only input access."""
from pathlib import Path

from ..batches import code_id, run_path
from ..codec import ROOT, fingerprint, hash_file, read_json, write_json
from .engine import BASE, family_name

CONFIG = "configs/multisplit.json"
PROTOCOL = "docs/multisplit-protocol.md"
ASSIGNMENTS = "013"
BASELINES = ["original","uniform","fixed","rolling","progress"]


def file_hash(path):
    return fingerprint(path.read_text(encoding="utf-8"))


def sources(methods):
    folder = Path(__file__).parent
    files = {"engine","storage"}
    for name, spec in methods.items():
        if name not in BASE:
            files.add(family_name(spec))
    if files & {"policy_coverage","policy_review","policy_clock","policy_ema"}:
        files.add("policy_balance")
    return dict(baseline=code_id(), **{n:file_hash(folder/(n+".py")) for n in sorted(files)})


def study(root=ROOT):
    cfg = read_json(root/CONFIG)
    base = run_path(ASSIGNMENTS,root)
    data = read_json(base/"manifest.json")
    if (data["identity"] != fingerprint({k:v for k,v in data.items() if k!="identity"})
        or hash_file(base/"config.json")!=data["config"] or read_json(base/"config.json")!=cfg
        or data["protocol"]!=hash_file(root/PROTOCOL)):
        raise ValueError("registered partitions or protocol changed")
    return cfg,data


def load_pool(root, assignment, split, name):
    if name == "shift":
        path = run_path(ASSIGNMENTS,root)/"inputs/shift.json"
        expected = assignment["shift"]
    else:
        path = run_path(ASSIGNMENTS,root)/"inputs"/split/(name+".json")
        expected = assignment["splits"][split]["files"][name]
    if hash_file(path) != expected:
        raise ValueError(f"damaged input {split} {name}")
    return [[tuple(s) for s in row] for row in read_json(path)]


def split_seeds(registered, assignment, stage):
    if stage == "pilot":
        return {"D01":registered["pilot"]["seeds"]}
    prefix = next(g["prefix"] for g in registered["blocks"] if g["name"]==stage)
    return {name:entry["seeds"] for name,entry in assignment["splits"].items() if name.startswith(prefix)}


def batch_key(split, seed, method):
    return f"{split}-{seed}-{method}"


def jobs(cfg):
    for split,seeds in cfg["splits"].items():
        for seed in seeds:
            for method in cfg["order"]:
                yield split,seed,method


def plan(number, root=ROOT, *, decision=None):
    reg, assignment = study(root)
    methods = {m:{} for m in reg["baselines"]}
    link, trial = None, None
    if number == reg["pilot_run"]:
        stage = "pilot"
    elif number == reg["development_run"]:
        stage = "development"
    elif 16 <= int(number) < 16 + reg["candidates"]["limit"]:
        stage = "development"
        trial = read_json(root/"configs/design"/(number+".json"))
        if trial["id"] != number or not trial["hypothesis"] or not trial["change"] or not trial["parent"]:
            raise ValueError("incomplete design record")
        if not trial["recipe"]["feedback"] or trial["control"]["feedback"]:
            raise ValueError("expected a feedback recipe and its feedback-free control")
        if trial["control"] != {**trial["recipe"], "feedback":False}:
            raise ValueError("feedback-free control must preserve fixed settings")
        methods = {"a"+number:trial["recipe"]}
        if trial.get("run_control"):
            methods["c"+number] = trial["control"]
    elif number in (reg["selection_run"],reg["study_run"]):
        if decision is None:
            raise ValueError("prepare a committed selection or confirmation plan first")
        stage = "selection" if number==reg["selection_run"] else "confirmation"
        link = fingerprint(decision)
        if stage=="selection":
            methods = {"uniform":{}}
            for item in decision["shortlist"]:
                methods["a"+item["id"]] = item["recipe"]
                methods["c"+item["id"]] = item["control"]
        else:
            winner = decision["winner"]
            methods.update(adaptive=winner["recipe"], static=winner["control"])
            if list(methods)!=reg["confirmation"]["methods"]:
                raise ValueError("unregistered confirmation methods")
    else:
        raise ValueError("no registered multi-split plan for this ID")
    clock = reg["pilot"] if stage=="pilot" else reg
    return dict(number=number, stage=stage, steps=clock["steps"], stride=clock["stride"], target=reg["target"],
                student=reg["student"], teacher=reg["teacher"], methods=methods, order=list(methods),
                splits=split_seeds(reg,assignment,stage), assignment=assignment["identity"],
                full=stage in ("pilot","confirmation"), selection=link, trial=trial)


def manifest(cfg):
    body = dict(schema=1, config=fingerprint(cfg), source=sources(cfg["methods"]),
                jobs=[batch_key(*j) for j in jobs(cfg)], assignment=cfg["assignment"])
    return dict(**body,identity=fingerprint(body))


def load_run(number, root=ROOT, *, check_code=True):
    folder = run_path(number,root)
    cfg = read_json(folder/"config.json")
    meta = read_json(folder/"manifest.json")
    if (cfg.get("number") != number or meta["config"]!=fingerprint(cfg)
        or meta["identity"]!=fingerprint({k:v for k,v in meta.items() if k!="identity"})
        or meta["jobs"] != [batch_key(*j) for j in jobs(cfg)]
        or (check_code and meta["source"] != sources(cfg["methods"]))):
        raise ValueError("multi-split source, configuration or job order changed")
    return folder,cfg,meta


def prepare(number, root=ROOT, *, resume=True, decision=None):
    folder = run_path(number,root)
    if (folder/"manifest.json").exists():
        if not resume:
            raise ValueError("run already exists, use --resume")
        folder,cfg,meta = load_run(number,root)
        if number in ("040","041"):
            recorded = read_json(folder/"decision.json")
            if decision is not None and decision != recorded:
                raise ValueError("different model selection")
            decision = recorded
        if plan(number,root,decision=decision) != cfg:
            raise ValueError("input plan changed, preserve earlier runs")
        return folder,cfg,meta
    if any((folder/p).exists() for p in ("batches","receipts","lock.json","sealed")):
        raise ValueError("existing evidence lacks a manifest")
    cfg = plan(number,root,decision=decision)
    meta = manifest(cfg)
    if decision is not None:
        write_json(folder/"decision.json",decision,pretty=True)
    write_json(folder/"config.json",cfg,pretty=True)
    write_json(folder/"manifest.json",meta,pretty=True)
    return folder,cfg,meta
