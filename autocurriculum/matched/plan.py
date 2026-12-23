"""Register an independent clock-profile experiment without reading S outcomes."""
from pathlib import Path
from random import Random
from statistics import fmean

from ..codec import (ROOT, atomic, canonical, fingerprint, hash_bytes, hash_file,
                     read_json, source_id)
from ..pools import build, height_shift
from ..multi.design import batch_key, file_hash, jobs, load_run, sources
from ..multi.runner import load_batch

NUMBER = "042"

# Before 044, the runtime charged archived evidence to every subsequent
# experiment. The locked 042 manifest includes runtime.py in a combined hash.
# Read that exact completed archive with the new accounting rule, while
# verifying all scientific modules and all regenerated plans and assignments.
ARCHIVED_MANIFEST = "24c09faab8e45d16c91e682e57f7756e12a88b6987f36bb7a961f0d9e634152f"
ARCHIVED_SCORES = "c64064734f1cd490abd9b09c26f519c791c3c67243052c97df53d81cef366f96"
ARCHIVED_SCIENCE = "34e7a659e03a99cf43c5ea3936514eece83d359303a496fc83b58f265c80d160"


def archived_plan(folder, spec):
    path = folder / "manifest.json"
    if not path.is_file() or hash_file(path) != ARCHIVED_MANIFEST:
        return None
    if hash_file(folder / "scores.json") != ARCHIVED_SCORES or not (folder / "lock.json").is_file():
        raise ValueError("only complete archived 042 scores may use the compatibility reader")
    original = read_json(path)
    if source_id("audit", "batches", "metrics", "evaluation", "training") != ARCHIVED_SCIENCE:
        raise ValueError("042 scientific source differs from archived release")

    def comparable(obj):
        source = obj["source"]
        files = {k:v for k,v in source["files"].items() if k != "plan"}
        subset = {k:v for k,v in source.items() if k not in ("common", "files")}
        return {k:v for k,v in obj.items() if k not in ("source", "identity")}, subset, files

    if comparable(original) != comparable(spec):
        raise ValueError("042 assignments or scientific modules changed")
    return original


def fit(rows, steps, stride):
    """Average student frequencies, giving each student equal weight."""
    if not rows or not (steps >= stride > 0) or steps % stride:
        raise ValueError("invalid fit horizon")
    per_student = []
    for lessons in rows:
        counts = [[0]*5 for _ in range(steps//stride)]
        time = 0
        for b,_,commands,_ in lessons:
            if not (0 <= b < 5 and time < steps and commands):
                raise ValueError("invalid fit lesson")
            counts[time//stride][b] += 1
            time += len(commands)
        if time != steps or not all(sum(win) for win in counts):
            raise ValueError("incomplete fit schedule")
        per_student.append([[n/sum(win) for n in win] for win in counts])
    return [[fmean(bucket) for bucket in zip(*window,strict=True)]
            for window in zip(*per_student,strict=True)]


def history(plan, root, timer):
    """Only executed training actions and draw indices from D enter the fit."""
    folder,cfg,meta = load_run(plan["teacher_source"],root)
    teacher = plan["teacher_id"]
    recipe = read_json(root/"configs/design/031.json")["recipe"]
    if (teacher!="a031" or cfg["methods"][teacher]!=recipe or cfg["stage"]!="development" or
            sorted(cfg["splits"])!=["D01","D02","D03","D04"] or
            any(len(v)!=6 for v in cfg["splits"].values()) or
            (cfg["steps"],cfg["stride"])!=(plan["steps"],plan["stride"])):
        raise ValueError("historical training identity mismatch")
    counts = {}
    lessons = []
    for job in jobs(cfg):
        if job[2]!=teacher:
            continue
        timer.between()
        key = batch_key(*job)
        record,stamp = load_batch(folder,meta,key)
        if stamp["extra_steps"] or stamp["steps"]!=plan["steps"]:
            raise ValueError("unexpected historical budget")
        counts[key] = stamp["hash"]
        lessons.append(record["raw"]["records"])
    profile = fit(lessons,plan["steps"],plan["stride"])
    if len(counts)!=24 or min(map(min,profile))<recipe["mix"]/5:
        raise ValueError("historical profile fails the exposure floor")
    return recipe,profile,dict(source=meta["identity"],batches=counts,
                               historical_steps=len(counts)*plan["steps"])


def code_fingerprint(methods):
    here = Path(__file__).parent
    base = here.parent/"multi"
    return dict(teachers=sources(methods),
                common=source_id("audit","batches","runtime","metrics","evaluation","training"),
                files={n:file_hash(here/(n+".py")) for n in ("plan","workflow","analysis","restore")},
                multi={n:file_hash(base/(n+".py")) for n in
                       ("audit","design","runner","seal","storage","tables","inference","failure")})


def fixed_file(path, value, timer, *, create=False):
    """Permit recovery of a partial registration without changing an existing file."""
    payload = canonical(value)+b"\n"
    digest = hash_bytes(payload)
    if path.exists():
        if hash_file(path)!=digest:
            raise ValueError("registered input has changed: "+path.name)
    elif create:
        timer.reserve(len(payload))
        timer.check()
        atomic(path,payload)
    else:
        raise ValueError("missing registered input: "+path.name)
    return digest


def prepare(timer, *, root=ROOT, create=False):
    """Compute the configuration and exact assignments before any new student."""
    folder = root/"runs"/NUMBER
    plan = read_json(root/"configs/matched.json")
    reg = read_json(root/"configs/multisplit.json")
    timer.between()
    if plan["number"]!=NUMBER or plan["analysis"]["methods"]!=["adaptive","matched","uniform"]:
        raise ValueError("unexpected matched study")
    if create and any((folder/k).exists() for k in ("receipts","batches","checks","lock.json","sealed")):
        create = False
    recipe,profile,evidence = history(plan,root,timer)
    n,pairs = plan["partitions"],plan["paired_seeds"]
    pool = range(*plan["seed_pool"])
    if min(pool)<10000000 or n<2 or pairs<1:
        raise ValueError("new seed range and complete partitions required")
    numbers = Random(plan["seed_generator"]).sample(pool,n*(1+pairs))
    splits = {}
    assignments = {}
    for j in range(n):
        timer.between()
        name = f"M{j+1:02d}"
        splits[name] = numbers[n+j*pairs:n+(j+1)*pairs]
        groups = build(numbers[j])
        hashes = {key:fixed_file(folder/"inputs"/name/(key+".json"),data,timer,create=create)
                  for key,data in groups.items()}
        assignments[name] = dict(seed=numbers[j],files=hashes)
    shift = fixed_file(folder/"inputs/shift.json",height_shift(),timer,create=create)
    methods = dict(adaptive=recipe,matched=dict(family="profile",probabilities=profile,
                                                stride=plan["stride"]),uniform={})
    cfg = dict(number=NUMBER,stage="matched",methods=methods,order=plan["analysis"]["methods"],
               steps=plan["steps"],stride=plan["stride"],splits=splits,teacher=reg["teacher"],
               student=reg["student"],target=reg["target"],full=False,plan=plan)
    spec = dict(schema=1,inputs=assignments,shift=shift,fit=evidence,config=fingerprint(cfg),
                jobs=[batch_key(*job) for job in jobs(cfg)],source=code_fingerprint(methods),
                protocol=hash_file(root/"docs/matched-protocol.md"),
                snapshot_encoding="recorded-actions-q-digests-v1")
    meta = archived_plan(folder, spec) or dict(**spec,identity=fingerprint(spec))
    fixed_file(folder/"config.json",cfg,timer,create=create)
    fixed_file(folder/"manifest.json",meta,timer,create=create)
    return folder,cfg,meta


def inputs(folder,meta,split,role):
    if role=="shift":
        path,sha = folder/"inputs/shift.json",meta["shift"]
    else:
        path = folder/"inputs"/split/(role+".json")
        sha = meta["inputs"][split]["files"][role]
    if hash_file(path)!=sha:
        raise ValueError("assignment digest mismatch")
    return [[tuple(start) for start in bucket] for bucket in read_json(path)]
