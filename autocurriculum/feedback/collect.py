"""Read archived scores. No environment, policy, or training step is executed."""
from base64 import b64encode
from collections import Counter
from itertools import chain
import zlib

from ..codec import canonical, fingerprint, hash_file, read_json
from ..multi.design import batch_key
from ..multi.runner import load_batch
from .assign import pool, registered
from .files import checked
from .inference import analyze
from .metrics import peer_match, student
from .plan import study, subjects
from .runner import donor_key, validate_stamp
from .seal import NUMBER, lock, proof_path, saved


def packed(obj):
    return b64encode(zlib.compress(canonical(obj), 6)).decode("ascii")


def flatten(groups):
    return [[b,*s] for b,states in enumerate(groups) for s in states]


def join_paths(outcome, sizes):
    """Keep launches in bucket order within every saved time point."""
    frames = []
    for row in outcome["curve"]:
        if (list(map(len,row["paths"])) != sizes or list(map(len,row["bits"])) != sizes
                or set("".join(row["bits"]))-{"0","1"}):
            raise ValueError("invalid score dimensions")
        frames.append(".".join(chain.from_iterable(row["paths"])))
    return frames


def support(origins, method, outcome, starts):
    """Count each distinct initial condition separately for sensitivity checks."""
    curve = outcome["curve"]
    # Trapezoids have weights 1,2,...,2,1. Keep integer sums until aggregation.
    for b,group in enumerate(starts):
        series = [row["bits"][b] for row in curve]
        for state, bits in zip(group,zip(*series,strict=True),strict=True):
            stats = origins.setdefault((b,*state),{}).setdefault(method,[0,0,0])
            stats[0] += 1
            stats[1] += 2*bits.count("1")-int(bits[0])-int(bits[-1])
            stats[2] += int(bits[-1])


def scenario_examples(series, data, cfg, keep):
    """Illustrations chosen after scoring, never part of selection or inference."""
    for j,methods in enumerate(data["students"]):
        entries = {m: r["paths"][-1].split(".") for m,r in methods.items()}
        counts = methods["live"]["options"][-1]
        for key,left,right,desired in (
                ("gain","live","yoked","10"), ("miss","live","yoked","01"),
                ("fuel","clock","legacy","10"), ("loss","clock","legacy","01"),
                ("clock","live","clock","10"), ("sample","live","yoked","11")):
            a,z = methods[left],methods[right]
            for i,(x,y) in enumerate(zip(a["end"],z["end"], strict=True)):
                if x+y != desired:
                    continue
                b,h,v,f = data["starts"][i]
                text = entries[left][i]
                other = entries[right][i]
                prefix = next((k for k,(aa,bb) in enumerate(zip(text,other)) if aa!=bb),len(text))
                score = (int(bool(counts)), int(b==4), int(5<=len(text)<=9 and len(other)>=4),
                         int(len(set(text))==3), int(prefix>0), -abs(len(text)-7), h)
                if key not in keep or score > keep[key][0]:
                    keep[key] = (score,dict(split=series,slot=j,task=i,left=left,right=right,
                                            cp=cfg["steps"]//cfg["stride"]))


def study_rows(folder,cfg,meta,data,seal,timer):
    index = read_json(folder/"scores.json")
    audit = read_json(folder/"audit.json")
    if index["lock"] != seal or set(index["files"]) != set(meta["jobs"]):
        raise ValueError("a complete locked score index is required")
    rows = {m:[] for m in cfg["order"]}
    misses, peers, origins, examples, streams, donors = [], [], {}, {}, {}, {}
    prev = scene = None
    cycles = Counter()
    live_usage = Counter()
    n_landings = 0

    def finalize():
        timer.between()
        scenario_examples(prev,scene,cfg,examples)
        streams[prev] = packed(scene)

    for pos,job in enumerate(subjects(cfg),1):
        timer.between()
        split,seed,m,shared,partner = job
        key = batch_key(split,seed,m)
        if split != prev:
            if scene is not None:
                finalize()
            prev = split
            starts = pool(timer.root,data,split,"sealed")
            sizes = list(map(len,starts))
            scene = dict(starts=flatten(starts), train=pool(timer.root,data,split,"train"),
                         students=[{} for s in cfg["splits"][split]])
        info,stamp = load_batch(folder,meta,key)
        raw = info["raw"]
        proof = checked(proof_path(folder,key),audit["files"][key])["proof"]
        if (info["dev"] is not None or proof["q"] != fingerprint(info["q_hashes"]) or
                proof["counts"]["draws"] != len(raw["records"])):
            raise ValueError("invalid proof binding")
        donor = donor_key(cfg,job)
        tape = None
        if m == "live":
            donors[key] = [r[:2] for r in raw["records"]]
            live_usage.update(proof["counts"])
        elif m == "yoked":
            tape = donors.pop(donor)
            sequence = [r[:2] for r in raw["records"]]
            matching = peer_match(tape,sequence)
            before = sum(len(r[2]) for r in raw["records"][:len(tape)])
            peers.append(dict(split=split,seed=seed,donor=partner,
                              common_steps=before,tail_steps=cfg["steps"]-before,**matching))
        validate_stamp(meta,key,stamp,cfg,donor,fingerprint(tape) if tape else None)
        outcome = saved(folder,key,seal,expected=index["files"][key])
        n_landings += sum(sizes)*len(outcome["curve"])
        report = student(cfg,job,info,stamp,outcome)
        rows[m].append(report)
        support(origins,m,outcome,starts)
        final = outcome["curve"][-1]
        j = cfg["splits"][split].index(seed)
        paths = join_paths(outcome,sizes)
        scene["students"][j][m] = dict(paths=paths, end="".join(final["bits"]),
                                       decisions=raw["decisions"], options=proof["evidence"])
        for error in outcome["errors"]:
            b,i = error["b"],error["i"]
            start = starts[b][i]
            if final["bits"][b][i] != "0":
                raise ValueError("flagged a successful flight")
            misses.append(dict(split=split,slot=j,seed=seed,method=m,task=sum(sizes[:b])+i,
                               start=start,path=final["paths"][b][i],**error))
        cycles[m] += stamp["draws"]
        if pos % 224 == 0:
            print("Read",pos,"archived students",flush=True)
    finalize()
    if donors or any(len(row)!=len(cfg["splits"])*len(next(iter(cfg["splits"].values()))) for row in rows.values()):
        raise ValueError("incomplete retention or peer assignments")
    evidence = dict(steps=audit["steps"],frames=audit["frames"],draws=audit["draws"],
                    extra=audit["extra_steps"],landings=n_landings,usage=dict(live_usage),
                    examples={key:x for key,(_,x) in examples.items()},lessons=dict(cycles))
    return rows,peers,origins,misses,streams,evidence


def development(root,timer):
    fuel = read_json(root/"runs/060/decision.json")
    choice = read_json(root/"runs/080/decision.json")
    trials = []
    for t in choice["ranking"]:
        timer.between()
        n = t["id"]
        spec = read_json(root/"configs/feedback"/(n+".json"))
        report = read_json(root/"runs"/n/"development.json")
        arm = report["table"]["live"]
        metrics = report["stats"]["live"]
        if (metrics["effects"] != t["effects"] or t["score"] != metrics["score"] or
                metrics["clock"] != t["clock"] or metrics["yoked"] != t["yoked"]):
            raise ValueError("development summary not bound to ranking")
        trials.append(dict(id=n,parent=spec["parent"],rule=spec["rule"],score=t["score"],
                           adequate=t["adequate"],auc=arm["auc"]["mean"],end=arm["end"]["mean"],
                           effects=t["effects"]))
    return dict(E=trials,F=read_json(root/"runs/060/choice.json"),
                G=read_json(root/"runs/080/choice.json"),fuel=fuel["ranking"])


def collect(timer):
    root = timer.root
    plan, _, _ = registered(root)
    folder,cfg,meta,data = study(NUMBER,timer)
    frozen = lock(folder,cfg,meta,timer)
    rows,peers,origins,misses,streams,records = study_rows(folder,cfg,meta,data,frozen,timer)
    timer.between()
    results = analyze(rows,cfg,plan,peers,timer.between)
    hashes = dict(lock=frozen,assignment=data["identity"],study=meta["identity"],
                  protocol=data["protocol"],scores=hash_file(folder/"scores.json"),
                  preflight=hash_file(folder/"preflight.json"))
    payload = dict(config=cfg,plan=plan,counts=data["counts"],hashes=hashes,records=records,
                   development=development(root,timer),**results)
    return payload,rows,peers,origins,misses,streams
