"""Independent, write-once Z assignments, no enrollment based on results."""
from random import Random

from ..codec import fingerprint, hash_file, read_json
from ..feedback.files import RAW_LIMIT, checked, store
from ..pools import build, height_shift
from ..runtime import checkpoint

DOC = "docs/precision-protocol.md"
PLAN = "configs/precision.json"
COUNTS = {"train":[322,267,214,161,108],"dev":[107,89,71,53,35],"sealed":[107,89,71,53,35]}


def inputs(root):
    spec=read_json(root/PLAN)
    prior=root/"runs/121"
    config=checked(prior/"config.json",spec["config_121"])
    for key in ("scores","lock"):
        if hash_file(prior/(key+".json"))!=spec[key+"_121"]:
            raise ValueError("prior study has changed")
    old=read_json(root/"configs/practice.json")
    if ((spec["registration"],spec["run"],spec["partitions"],spec["per_partition"])!=("122","123",36,32)
            or spec["methods"]!=["clock","live","yoked"] or spec["primary"]!=old["primary"][:4]
            or spec["match"]!=old["match"] or spec["groups"]!=[8,16,32]
            or spec["analysis"]!={**old["analysis"],"bootstrap_seed":2312123}
            or spec["raw_limit"]!=RAW_LIMIT or spec["budget"]!=config["steps"]
            or spec["stride"]!=config["stride"] or config["binding"]["clock"]!="challenger"
            or config["binding"]["fuel"]["id"]!="089" or config["binding"]["rule"]["id"]!="106"):
        raise ValueError("Z design drift")
    return spec,config


def roster(spec):
    n=spec["partitions"]
    k=spec["per_partition"]
    seq=Random(spec["generator"]).sample(range(*spec["range"]),n*(k+1))
    for i in range(n):
        yield f"Z{i+1:02d}",seq[i],seq[n+k*i:n+k*(i+1)]


def register(timer):
    root=timer.root
    spec,_=inputs(root)
    folder=root/"runs/122"
    create=not (folder/"manifest.json").is_file()
    if create and (root/"runs/123").exists():
        raise ValueError("cannot replace an assignment after enrollment")
    manifest=dict(config=store(folder/"config.json",spec,timer,create=create),
                  protocol=hash_file(root/DOC),counts=COUNTS,
                  shift=store(folder/"shift.json",height_shift(),timer,create=create),splits={})
    for label,seed,ids in roster(spec):
        timer.between()
        pools=build(seed)
        if ({k:list(map(len,v)) for k,v in pools.items()}!=COUNTS
                or len({tuple(t) for groups in pools.values() for row in groups for t in row})!=1782):
            raise ValueError("wrong stratification or overlap")
        files={k:store(folder/label/(k+".json"),groups,timer,create=create)
               for k,groups in pools.items()}
        manifest["splits"][label]=dict(seed=seed,seeds=ids,files=files)
        if create:
            checkpoint(root,"python run.py precision register","122",label,len(manifest["splits"]),36)
    manifests=[read_json(root/"runs"/num/"manifest.json") for num in ("044","082")]
    old_ids={v for obj in manifests for row in obj["splits"].values() for v in [row["seed"],*row["seeds"]]}
    previous={row["files"]["train"] for obj in manifests for row in obj["splits"].values()}
    current={r["files"]["train"] for r in manifest["splits"].values()}
    ids={v for _,s,group in roster(spec) for v in [s,*group]}
    if len(current)!=36 or current & previous or len(ids)!=1188 or old_ids & ids:
        raise ValueError("duplicate or reused assignments")
    manifest["identity"]=fingerprint(manifest)
    store(folder/"manifest.json",manifest,timer,create=create)
    print("Z assignments",manifest["identity"],"36 partitions, 1152 paired student seeds",flush=True)
    return manifest


def registered(root):
    spec,prior=inputs(root)
    folder=root/"runs/122"
    data=read_json(folder/"manifest.json")
    actual=[(k,v["seed"],v["seeds"]) for k,v in data["splits"].items()]
    if (data["identity"]!=fingerprint({k:v for k,v in data.items() if k!="identity"})
            or spec!=checked(folder/"config.json",data["config"]) or data["counts"]!=COUNTS
            or hash_file(root/DOC)!=data["protocol"] or actual!=list(roster(spec))):
        raise ValueError("invalid Z assignment")
    arms={m:prior["arms"]["challenger" if m=="clock" else m] for m in spec["methods"]}
    config=dict(prior,number="123",stage="Z",order=spec["methods"],assignment=data["identity"],
                arms=arms,splits={k:ids for k,seed,ids in actual})
    return spec,config,data


def pools(root,data,name,role):
    path=root/"runs/122"
    if role=="shift":
        return checked(path/"shift.json",data["shift"])
    if role not in ("train","sealed"):
        raise ValueError("Z has no development probes")
    rows=checked(path/name/(role+".json"),data["splits"][name]["files"][role])
    if list(map(len,rows))!=COUNTS[role]:
        raise ValueError("wrong assignment sizes")
    return rows
