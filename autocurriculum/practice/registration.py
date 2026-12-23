"""The U, W, Y and R assignments and their immutable definitions."""
from random import Random

from ..codec import fingerprint, hash_file, read_json
from ..feedback.files import RAW_LIMIT, checked, store
from ..pools import build, height_shift
from ..runtime import checkpoint

PROTOCOL = "docs/practice-protocol.md"


def setup(root):
    plan = read_json(root/"configs/practice.json")
    prior = checked(root/"runs/081/config.json",plan["config_081"])
    checked(root/"runs/081/lock.json",plan["source"])
    if ((plan["budget"],plan["stride"],plan["raw_limit"])!=(prior["steps"],prior["stride"],RAW_LIMIT)
            or plan["registration"]!="082" or plan["range"][0]<1000000000
            or plan["match"]!=read_json(root/"configs/feedback.json")["match"]):
        raise ValueError("budget, reference or eligibility drift")
    return plan,prior


def roster(plan):
    panels=plan["panels"]
    n=sum(b for _,b,k in panels)
    total=n+sum(b*k for _,b,k in panels)
    values=Random(plan["generator"]).sample(range(*plan["range"]),total)
    seeds,students=iter(values[:n]),iter(values[n:])
    for prefix,count,pairs in panels:
        if pairs%2 or count<3:
            raise ValueError("unpaired design")
        for i in range(1,count+1):
            yield f"{prefix}{i:02d}",next(seeds),[next(students) for _ in range(pairs)]


def register(timer):
    root=timer.root
    plan,_=setup(root)
    folder=root/"runs/082"
    create=not (folder/"manifest.json").exists()
    if create and (root/"runs/083").exists():
        raise ValueError("cannot replace missing registration")
    config=store(folder/"config.json",plan,timer,create=create)
    shift=store(folder/"shift.json",height_shift(),timer,create=create)
    items={}
    groups=list(roster(plan))
    for name,seed,students in groups:
        timer.between()
        groups_by_role=build(seed)
        counts={role:list(map(len,rows)) for role,rows in groups_by_role.items()}
        if (counts["train"]!=[322,267,214,161,108] or
                counts["sealed"]!=counts["dev"] or counts["dev"]!=[107,89,71,53,35] or
                len({s for a in groups_by_role.values() for b in a for s in b})!=1782):
            raise ValueError("invalid task pool")
        files={r:store(folder/name/(r+".json"),rows,timer,create=create)
               for r,rows in groups_by_role.items()}
        items[name]=dict(seed=seed,seeds=students,files=files)
        if create:
            checkpoint(root,"python run.py practice register","082",name,len(items),len(groups))
    if len(items)!=56 or len({r["files"]["train"] for r in items.values()})!=56:
        raise ValueError("duplicate split")
    index=dict(config=config,protocol=hash_file(root/PROTOCOL),shift=shift,splits=items,counts=counts)
    index["identity"]=fingerprint(index)
    store(folder/"manifest.json",index,timer,create=create)
    print(len(items),"partitions,",sum(len(v["seeds"]) for v in items.values()),"student seeds",
          index["identity"],flush=True)
    return index


def registered(root):
    plan,prior=setup(root)
    folder=root/"runs/082"
    idx=read_json(folder/"manifest.json")
    if (checked(folder/"config.json",idx["config"])!=plan or idx["protocol"]!=hash_file(root/PROTOCOL)
            or idx["identity"]!=fingerprint({k:v for k,v in idx.items() if k!="identity"})
            or list(roster(plan))!=[(s,idx["splits"][s]["seed"],idx["splits"][s]["seeds"])
                                    for s,_,_ in roster(plan)] or len(idx["splits"])!=56):
        raise ValueError("changed registration")
    return plan,prior,idx


def load_pool(root,index,name,role):
    folder=root/"runs/082"
    if role=="shift":
        rows=checked(folder/"shift.json",index["shift"])
    else:
        rows=checked(folder/name/(role+".json"),index["splits"][name]["files"][role])
    return [[tuple(s) for s in group] for group in rows]
