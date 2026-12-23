"""Z exists in four immutable stages. Only a committed, complete lock enables scoring."""
from datetime import datetime
import gzip
from pathlib import Path
import sys
from time import perf_counter

from ..codec import canonical, fingerprint, hash_bytes, hash_file, read_json
from ..feedback.files import store
from ..feedback.plan import sources
from ..runtime import checkpoint, working_set_peak
from .batch import check_rows, dyad
from .policies import evaluate
from .registration import registered, pools


def groups(cfg):
    for name,students in cfg["splits"].items():
        for i in range(0,len(students),2):
            yield (name,students[i],students[i+1])


def label(group):
    return "-".join(map(str,group))


def source_files(cfg):
    source=sources(cfg["arms"])
    path=Path(__file__).resolve().parents[1]
    files=["runtime","metrics","practice/independent","practice/decode","feedback/metrics",
           "feedback/restore","feedback/inference","feedback/witness","feedback/files","feedback/plan"]
    files.extend("precision/"+s for s in ("batch","run","policies","statistics","registration"))
    for k in files:
        source[k]=hash_file(path/(k+".py"))
    return source


def prepare(timer,create=False):
    timer.between()
    root=timer.root
    plan,cfg,data=registered(root)
    folder=root/"runs/123"
    fresh=create and not (folder/"manifest.json").exists()
    if fresh and any((folder/n).exists() for n in ("batches","receipts","lock.json","sealed","scores.json")):
        raise ValueError("cannot rebind an existing trial")
    meta=dict(assignment=hash_file(root/"runs/122/manifest.json"),source=source_files(cfg),
              config=store(folder/"config.json",cfg,timer,create=fresh),jobs=list(map(label,groups(cfg))))
    if len(set(meta["jobs"]))!=576:
        raise ValueError("incomplete registration")
    meta["identity"]=fingerprint(meta)
    store(folder/"manifest.json",meta,timer,create=fresh)
    if create:
        print("Frozen Z roster",meta["identity"],len(meta["jobs"]),"dyads")
    return folder,cfg,data,meta,plan


def paths(folder,k):
    return folder/"batches"/(k+".json.gz"),folder/"receipts"/(k+".json")


def load(folder,cfg,meta,group):
    k=label(group)
    if k not in meta["jobs"]:
        raise ValueError("unknown batch")
    raw,marker=paths(folder,k)
    receipt=read_json(marker)
    if (receipt["key"]!=k or receipt["identity"]!=meta["identity"]
            or receipt["steps"]!=240000 or receipt["extra_steps"]!=0
            or receipt["hash"]!=hash_file(raw) or receipt["bytes"]!=raw.stat().st_size
            or len(receipt["costs"])!=6 or any(not 0<=b<=a<=c for a,b,c in receipt["costs"])):
        raise ValueError("invalid dyad receipt "+k)
    item=read_json(raw)
    if (item["identity"]!=meta["identity"] or item["key"]!=k
            or fingerprint(item["students"])!=receipt["digest"]):
        raise ValueError("inconsistent Z dyad "+k)
    check_rows(cfg,group,item["students"])
    return item["students"],receipt


def persist(folder,meta,k,rows,costs,start,timer,hook):
    body=dict(key=k,identity=meta["identity"],students=rows)
    blob=gzip.compress(canonical(body),compresslevel=7,mtime=0)
    raw,marker=paths(folder,k)
    store(raw,blob,timer)
    if hook:
        hook(k)
    if canonical(read_json(raw))!=canonical(body):
        raise ValueError("damaged Z write")
    stamp=dict(identity=meta["identity"],key=k,hash=hash_bytes(blob),digest=fingerprint(rows),
               bytes=len(blob),steps=240000,extra_steps=0,costs=costs,
               seconds=perf_counter()-start,peak_bytes=working_set_peak(),python=sys.version.split()[0],
               finished=datetime.now().astimezone().isoformat(timespec="seconds"))
    store(marker,stamp,timer)
    return stamp


def save_progress(timer,phase,k,n,new,detail):
    op="train --resume" if phase=="train" else "score"
    cmd="python run.py precision "+op+" --minutes 25"
    checkpoint(timer.root,cmd,"123",phase+" "+k,n,576)
    if new==1 or n%12==0:
        print(f"Z {phase} {n}/576, {new} new. {detail}",flush=True)


def train(timer,*,resume=False,limit=None,replay=None,hook=None):
    folder,cfg,data,meta,_=prepare(timer)
    if replay and replay not in meta["jobs"]:
        raise ValueError("replay requires an enrolled dyad")
    if not replay and not resume and (folder/"receipts").exists():
        raise ValueError("repeat training with --resume")
    locked=any((folder/n).exists() for n in ("lock.json","sealed","scores.json"))
    previous=None
    new=done=0
    for group in groups(cfg):
        k=label(group)
        if replay and k!=replay:
            continue
        timer.between()
        raw,marker=paths(folder,k)
        if marker.is_file() and not replay:
            load(folder,cfg,meta,group)
            done+=1
            continue
        if not replay and locked:
            raise ValueError("missing frozen record "+k)
        if limit is not None and new>=limit:
            break
        if group[0]!=previous:
            previous=group[0]
            tasks=pools(timer.root,data,previous,"train")
        start=perf_counter()
        if replay:
            original,stamp=load(folder,cfg,meta,group)
        rows,costs=dyad(cfg,group,tasks,timer.check)
        check_rows(cfg,group,rows)
        if replay:
            if canonical(rows)!=canonical(original):
                raise ValueError("Z replay differs "+k)
            print("Reproduced 6 students and all audited histories",k,stamp["digest"],flush=True)
            return True
        stamp=persist(folder,meta,k,rows,costs,start,timer,hook)
        done+=1
        new+=1
        detail=f"{stamp['bytes']} bytes, {stamp['seconds']:.2f}s. Raw total {timer.used_bytes}"
        save_progress(timer,"train",k,done,new,detail)
    print("Z training",done,"complete",new,"new",done-new,"reused",flush=True)
    return done


def lock(timer,create=False):
    folder,cfg,data,meta,plan=prepare(timer)
    marker=folder/"lock.json"
    fresh=create and not marker.is_file()
    if fresh and ((folder/"sealed").exists() or (folder/"scores.json").exists()):
        raise ValueError("a missing score lock cannot be replaced")
    inventory={}
    count=0
    for group in groups(cfg):
        timer.between()
        k=label(group)
        rows,_=load(folder,cfg,meta,group)
        inventory[k]=hash_file(paths(folder,k)[1])
        count+=sum(sum(map(sum,row["draws"])) for row in rows)
    if (set(inventory)!=set(meta["jobs"]) or
            {p.stem for p in (folder/"receipts").glob("*.json")}!=set(inventory)):
        raise ValueError("unexpected or missing Z receipts")
    proof=dict(manifest=hash_file(folder/"manifest.json"),files=inventory,draws=count,
               steps=240000*len(inventory),extra_steps=0,students=6*len(inventory),frames=126*len(inventory))
    proof["digest"]=fingerprint(proof)
    digest=store(marker,proof,timer,create=fresh)
    if create:
        print("Z locked",digest,"steps",proof["steps"],"draws",count,"frames",proof["frames"])
    return folder,cfg,data,meta,plan,proof,digest


def score_file(folder,k):
    return folder/"sealed"/(k+".json.gz")


def read_scores(path,digest,k,expected=None):
    if expected is not None and hash_file(path)!=expected:
        raise ValueError("different sealed score "+k)
    item=read_json(path)
    if (item["key"]!=k or item["lock"]!=digest or len(item["results"])!=6
            or item["digest"]!=fingerprint(item["results"])):
        raise ValueError("invalid Z score "+k)
    return item["results"]


def score(timer,limit=None):
    folder,cfg,data,meta,plan,proof,digest=lock(timer)
    index=folder/"scores.json"
    done=read_json(index) if index.is_file() else None
    if done is not None and (done["lock"]!=digest or set(done["files"])!=set(meta["jobs"])):
        raise ValueError("inconsistent saved Z scores")
    previous=None
    files={}
    extra=0
    for group in groups(cfg):
        timer.between()
        k=label(group)
        path=score_file(folder,k)
        if path.is_file():
            read_scores(path,digest,k,done["files"][k] if done is not None else None)
            files[k]=hash_file(path)
            continue
        if done is not None:
            raise ValueError("missing sealed score "+k)
        if limit is not None and extra>=limit:
            break
        if group[0]!=previous:
            previous=group[0]
            held=pools(timer.root,data,previous,"sealed")
            shift=pools(timer.root,data,None,"shift")
        if proof["files"][k]!=hash_file(paths(folder,k)[1]):
            raise ValueError("receipt changed after lock")
        students,_=load(folder,cfg,meta,group)
        results=[]
        for row in students:
            method=row["method"]
            result=evaluate(row,held,shift,cfg["arms"][method]["fuel"],timer.check)
            results.append(dict(seed=row["seed"],method=method,**result))
        item=dict(key=k,lock=digest,results=results,digest=fingerprint(results))
        blob=gzip.compress(canonical(item),compresslevel=7,mtime=0)
        files[k]=store(path,blob,timer)
        read_scores(path,digest,k,files[k])
        extra+=1
        save_progress(timer,"score",k,len(files),extra,f"{len(blob)} bytes")
    if set(files)==set(meta["jobs"]):
        timer.between()
        sha=store(index,dict(lock=digest,files=files),timer,create=done is None)
        print("Z scores",sha,6*len(files),"students",flush=True)
    else:
        print("Z partial score",len(files),"of 576 dyads")
    return len(files)
