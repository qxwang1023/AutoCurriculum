"""Resumable training, pre-score audit and one-time evaluation for study 042."""
from datetime import datetime
import gzip

from ..codec import ROOT, atomic, canonical, fingerprint, hash_bytes, hash_file, read_json
from ..runtime import Budget, checkpoint, exclusive
from ..multi.audit import inspect, proof_file, proof_signature
from ..multi.design import batch_key, jobs
from ..multi.runner import execute, load_batch, receipt
from ..multi.seal import once, result_file, saved, verify_proofs
from .plan import NUMBER, fixed_file, inputs, prepare
from .restore import restore


def locked(folder):
    return any((folder/n).exists() for n in ("lock.json","scores.json","sealed"))


def note(root,phase,key,count,total):
    more = " --resume" if phase=="train" else ""
    checkpoint(root,f"python run.py matched {phase} --minutes 20"+more,NUMBER,
               f"{phase} {key}",count,total)


def train(root,folder,cfg,meta,timer,resume,limit,hook):
    if not resume and any((folder/t).exists() for t in ("batches","receipts")):
        raise ValueError("training has started, use --resume")
    total = len(meta["jobs"])
    done = new = 0
    previous = None
    for job in jobs(cfg):
        timer.between()
        key = batch_key(*job)
        if receipt(folder,meta,key):
            done += 1
            continue
        if locked(folder) or (folder/"audit.json").exists():
            raise ValueError("missing training receipt after audit or lock")
        if limit is not None and new>=limit:
            break
        if previous!=job[0]:
            previous = job[0]
            train_pool = inputs(folder,meta,previous,"train")
            dev_pool = inputs(folder,meta,previous,"dev")
        stamp = execute(folder,cfg,meta,job,train_pool,dev_pool,timer,hook)
        done += 1
        new += 1
        note(root,"train",key,done,total)
        if new==1 or done%15==0 or done==total:
            print(f"[042 {done}/{total}] {key}, {stamp['seconds']:.2f} s, "
                  f"{stamp['bytes']/1024:.1f} KiB, peak {(stamp['peak_bytes'] or 0)/1048576:.1f} MiB",flush=True)
    print(f"Training {done}/{total}, {new} new, {done-new} reused",flush=True)
    return done


def audit(root,folder,cfg,meta,timer,limit):
    index = folder/"audit.json"
    if index.is_file():
        verify_proofs(folder,cfg,meta,timer)
        print("Complete training audit verified")
        return read_json(index)
    if locked(folder):
        raise ValueError("missing audit after lock")
    total = len(meta["jobs"])
    checks = {}
    new = steps = lessons = frames = 0
    prev = None
    for i,job in enumerate(jobs(cfg),1):
        timer.between()
        key = batch_key(*job)
        stamp = receipt(folder,meta,key)
        if not stamp or stamp["steps"]!=cfg["steps"] or stamp["extra_steps"]:
            raise ValueError("missing or unequal student "+key)
        evidence = proof_signature(folder,meta,key,stamp)
        file = proof_file(folder,key)
        if file.is_file():
            record = read_json(file)
            if record["input"]!=evidence or record["digest"]!=fingerprint(record["proof"]):
                raise ValueError("invalid proof "+key)
        else:
            if limit is not None and new>=limit:
                return None
            if prev!=job[0]:
                prev = job[0]
                pool = inputs(folder,meta,prev,"train")
                counts = list(map(len,inputs(folder,meta,prev,"dev")))
            info,_ = load_batch(folder,meta,key)
            for row in info["dev"]:
                if [len(bits) for bits in row["bits"]]!=counts or set("".join(row["bits"]))-set("01"):
                    raise ValueError("invalid dev record "+key)
            result = inspect(info,cfg,job,pool,timer.check)
            restore(info,stamp,cfg,pool,timer.check)
            record = dict(input=evidence,proof=result,digest=fingerprint(result))
            fixed_file(file,record,timer,create=True)
            new += 1
            note(root,"audit",key,i,total)
        checks[key] = hash_file(file)
        steps += record["proof"]["steps"]
        lessons += record["proof"]["lessons"]
        frames += record["proof"]["frames"]
        if i%30==0 or i==total:
            print(f"Audited {i}/{total} students and verified decoded snapshots.",flush=True)
    if steps!=cfg["steps"]*total or frames!=(1+cfg["steps"]//cfg["stride"])*total:
        raise ValueError("incomplete audit")
    result = dict(identity=meta["identity"],files=checks,total_steps=steps,
                  lessons=lessons,frames=frames,extra_steps=0)
    timer.between()
    fixed_file(index,result,timer,create=True)
    return result


def lock(folder,cfg,meta,timer,*,create=False):
    path = folder/"lock.json"
    if not create and not path.is_file():
        raise ValueError("locked training is required")
    if not (folder/"audit.json").is_file():
        raise ValueError("complete the audit before locking")
    verify_proofs(folder,cfg,meta,timer)
    data = dict(identity=meta["identity"],hashes={key:hash_file(folder/(key+".json"))
                                                 for key in ("audit","config","manifest")})
    if not path.is_file():
        if locked(folder):
            raise ValueError("score material exists without its lock")
        stamp = dict(input=data,digest=fingerprint(data),time=datetime.now().astimezone().isoformat(timespec="seconds"))
        timer.between()
        fixed_file(path,stamp,timer,create=True)
    item = read_json(path)
    if (item["input"]!=data or item["digest"]!=fingerprint(data)
            or datetime.fromisoformat(item["time"]).utcoffset() is None):
        raise ValueError("incorrect matched-study lock")
    return hash_file(path)


def score(root,folder,cfg,meta,timer,limit):
    digest = lock(folder,cfg,meta,timer)
    index = folder/"scores.json"
    complete = read_json(index) if index.is_file() else None
    if complete is not None and (complete["lock"]!=digest or set(complete["files"])!=set(meta["jobs"])):
        raise ValueError("incomplete or stale score index")
    files = {}
    total = len(meta["jobs"])
    new = 0
    previous = shift = None
    for i,job in enumerate(jobs(cfg),1):
        timer.between()
        key = batch_key(*job)
        path = result_file(folder,key)
        if path.exists() or complete is not None:
            saved(folder,key,digest,complete["files"][key] if complete is not None else None)
        else:
            if limit is not None and new>=limit:
                print(f"Score interruption after {i-1} complete jobs.",flush=True)
                return None
            if shift is None:
                shift = inputs(folder,meta,None,"shift")
            if previous!=job[0]:
                previous = job[0]
                training = inputs(folder,meta,previous,"train")
                held = inputs(folder,meta,previous,"sealed")
            info,stamp = load_batch(folder,meta,key)
            snapshots = restore(info,stamp,cfg,training,timer.check)
            data = once(snapshots,held,shift,timer.check)
            result = dict(key=key,lock=digest,data=data,digest=fingerprint(data))
            blob = gzip.compress(canonical(result)+b"\n",compresslevel=5,mtime=0)
            timer.reserve(len(blob))
            timer.check()
            atomic(path,blob)
            if hash_bytes(blob)!=hash_file(path):
                raise ValueError("score persistence failed")
            note(root,"score",key,i,total)
            new += 1
        files[key] = hash_file(path)
        if i%30==0 or i==total:
            print(f"Scored {i}/{total}, {new} new, {i-new} reused",flush=True)
    result = dict(lock=digest,files=files)
    timer.between()
    fixed_file(index,result,timer,create=complete is None)
    return result


def run(phase,minutes=20,*,root=ROOT,start=None,resume=False,limit=None,hook=None):
    if limit is not None and (type(limit) is not int or limit<0):
        raise ValueError("batch limit must be a nonnegative integer")
    timer = Budget(minutes,root,start=start,allow_acceptance=phase=="report")
    timer.between()
    with exclusive(root):
        folder,cfg,meta = prepare(timer,root=root,create=phase=="register")
        if phase=="register":
            print(NUMBER,meta["identity"],len(meta["jobs"]),"jobs",meta["fit"]["historical_steps"],"historical steps")
            return meta
        if phase=="train":
            return train(root,folder,cfg,meta,timer,resume,limit,hook)
        if phase=="audit":
            return audit(root,folder,cfg,meta,timer,limit)
        if phase=="lock":
            sha = lock(folder,cfg,meta,timer,create=True)
            print("Locked matched study",sha)
            return sha
        if phase=="score":
            return score(root,folder,cfg,meta,timer,limit)
        if phase=="report":
            from .report import build
            return build(root,folder,cfg,meta,lock(folder,cfg,meta,timer),timer)
        raise ValueError("unknown matched study phase")
