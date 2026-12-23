"""Derive one immutable roster from the follow-up registration and its phase."""
from pathlib import Path

from ..batches import run_path
from ..codec import fingerprint, hash_file, read_json
from ..feedback.files import store
from ..feedback.plan import sources, subjects
from ..multi.design import batch_key
from .registration import registered


def trial(root, number):
    item=read_json(root/"configs/practice"/(number+".json"))
    if item["id"]!=number or not all(item[k] for k in ("hypothesis","change","parent")):
        raise ValueError("trial requires a prior hypothesis and parent")
    return item


def choice(root,stage):
    folder=root/"runs"/stage
    record=read_json(folder/"choice.json")
    if (record["input"]!=hash_file(folder/"decision.json") or
            record["source"]!=hash_file(folder/"results.json") or
            record["winner"]["id"]!=record["ranking"][0]["id"] or
            record["winner"]!=trial(root,record["winner"]["id"])):
        raise ValueError("selection record changed")
    return record


def settings(root,n,registration):
    plan,prior,data=registration
    runs=plan["runs"]
    arms={}
    def add(m,mode,fuel,**kw):
        if m in arms:
            raise ValueError("duplicate arm")
        arms[m]=dict(mode=mode,fuel=fuel,**kw)
    def pair(rule,fuel,tag=""):
        if not 0<rule["probability"]<=1-plan["minimum_fresh"]:
            raise ValueError("not enough fresh practice")
        rule=dict(rule)
        if rule["kind"]!="support":
            rule["fuel"]=fuel
        add("live"+tag,"live",fuel,rule=rule)
        add("yoked"+tag,"yoked",fuel,donor="live"+tag)
    baseline=prior["arms"]["clock"]["fuel"]
    legacy=prior["arms"]["legacy"]["fuel"]
    panel="U"
    binding={}
    if n==runs["base"]:
        add("legacy","clock",legacy)
        add("baseline","clock",baseline)
        pair(prior["arms"]["live"]["rule"],baseline)
    elif int(runs["fuel_first"])<=int(n)<int(runs["fuel_first"])+runs["fuel_limit"]:
        binding=trial(root,n)
        if binding["fuel"] in (legacy,baseline):
            raise ValueError("a new fuel design is required")
        add("challenger","clock",binding["fuel"])
    elif int(runs["teacher_first"])<=int(n)<int(runs["teacher_first"])+runs["teacher_limit"]:
        selected=choice(root,runs["fuel_select"])
        fuel=selected["winner"]["fuel"] if selected["clock"]=="challenger" else baseline
        binding=dict(trial=trial(root,n),choice=fingerprint(selected))
        pair(binding["trial"]["rule"],fuel)
    elif n in (runs["fuel_select"],runs["teacher_select"],runs["confirm"]):
        binding=read_json(root/"runs"/n/"decision.json")
        if binding["assignment"]!=data["identity"]:
            raise ValueError("selection uses wrong assignment")
        if n==runs["fuel_select"]:
            panel="W"
            add("baseline","clock",baseline)
            for x in binding["shortlist"]:
                add("fuel"+x["id"],"clock",x["fuel"])
        else:
            selected=choice(root,runs["fuel_select"])
            if binding["fuel_choice"]!=fingerprint(selected):
                raise ValueError("unbound fuel panel")
            candidate=selected["winner"]["fuel"]
            fuel=candidate if selected["clock"]=="challenger" else baseline
            if n==runs["teacher_select"]:
                panel="Y"
                add("clock","clock",fuel)
                for x in binding["shortlist"]:
                    pair(x["rule"],fuel,x["id"])
            else:
                panel="R"
                live=choice(root,runs["teacher_select"])
                if binding["teacher_choice"]!=fingerprint(live) or binding["clock"]!=selected["clock"]:
                    raise ValueError("unbound teacher panel")
                add("legacy","clock",legacy)
                add("baseline","clock",baseline)
                add("challenger","clock",candidate)
                pair(live["winner"]["rule"],fuel)
                if list(arms)!=plan["arms"]:
                    raise ValueError("unexpected confirmation arms")
    else:
        raise ValueError("unregistered follow-up run")
    splits={s:r["seeds"] for s,r in data["splits"].items() if s.startswith(panel)}
    inherited={k:prior[k] for k in ("student","target","steps","stride","profile","reference","baselines")}
    return dict(number=n,stage=panel,assignment=data["identity"],splits=splits,arms=arms,
                order=list(arms),binding=binding,random_floor=plan["minimum_fresh"],**inherited)


def batches(cfg):
    for name,seeds in cfg["splits"].items():
        for j in range(0,len(seeds),2):
            yield name,seeds[j],seeds[j+1]


def roster_keys(cfg):
    if cfg["stage"]=="R":
        return [batch_key(*job[:3]) for job in subjects(cfg)]
    return [batch_key(*g) for g in batches(cfg)]


def manifest(number,timer,*,create=False):
    folder=run_path(number,timer.root)
    reg=registered(timer.root)
    plan,_,data=reg
    cfg=settings(timer.root,number,reg)
    create=create and not (folder/"manifest.json").is_file()
    if create:
        if any((folder/p).exists() for p in ("batches","receipts","checks","results.json","audit.json","lock.json")):
            raise ValueError("lost original manifest")
        for gate in ("094","120","121"):
            if number<gate and (folder.parent/gate/"decision.json").is_file():
                raise ValueError("development stage has closed")
    folder_sha=store(folder/"config.json",cfg,timer,create=create)
    jobs=roster_keys(cfg)
    if len(jobs)!=len(set(jobs)):
        raise ValueError("duplicate job")
    names=sources(cfg["arms"])
    base=Path(__file__).resolve().parents[1]
    extra=["practice/registration","practice/plan","feedback/metrics","feedback/files","feedback/plan",
           "multi/design","multi/failure","metrics"]
    if cfg["stage"]!="R":
        extra+=["practice/compact"]
    for k in extra:
        names[k]=hash_file(base/(k+".py"))
    record=dict(config=folder_sha,source=names,jobs=jobs,
                inputs={s:data["splits"][s]["files"] for s in cfg["splits"]},
                encoding="student-log-1" if cfg["stage"]=="R" else "paired-probes-1")
    record["identity"]=fingerprint(record)
    store(folder/"manifest.json",record,timer,create=create)
    return folder,cfg,record,data
