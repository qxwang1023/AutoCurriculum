"""Read archived traces and outcomes. No model or greedy rollout is needed."""
from collections import Counter
from fractions import Fraction
from statistics import fmean

from ..codec import read_json
from ..evaluation import rates
from ..metrics import evaluate_curve, training_stats
from .design import batch_key, jobs, load_pool
from .runner import load_batch
from .seal import replay_ranks, saved


def verify_trace(state, commands, bit):
    """Independent contact and fuel arithmetic using only recorded commands."""
    h,v,f = state
    status = ""
    for t,char in enumerate(commands,1):
        if status or char not in "012":
            raise ValueError("illegal extra flight action")
        a = int(char)
        f -= a
        if f < 0:
            raise ValueError("overdrawn fuel")
        v += a - 1
        h += v
        if h <= 0:
            status = "soft" if v >= -1 else "crash"
        elif h > 40:
            status = "escape"
        elif t == 24:
            status = "timeout"
    if not status or bit != ("1" if status=="soft" else "0"):
        raise ValueError("trajectory disagrees with recorded outcome")
    return status


def check_bits(frame, group, tick):
    if (frame["step"] != tick or frame["label"] != "regular" or
        [len(bits) for bits in frame["bits"]] != list(map(len,group)) or
        set("".join(frame["bits"])) - set("01")):
        raise ValueError("invalid checkpoint or score vector")


def check_end(frame, group, losses=None):
    for b,(starts,seq,bits) in enumerate(zip(group,frame["traces"],frame["bits"],strict=True)):
        for state,text,bit in zip(starts,seq,bits,strict=True):
            verify_trace(state,text,bit)
            if bit=="0" and losses is not None:
                losses[b,state] += 1


def check_examples(out, held, shift, cfg, losses):
    curve = out["curve"]
    ranks = replay_ranks(list(map(len,held)))
    ticks = range(0,cfg["steps"]+1,cfg["stride"])
    for frame,samples,tick in zip(curve,out["examples"],ticks,strict=True):
        check_bits(frame,held,tick)
        for (b,i),seq in zip(ranks,samples,strict=True):
            verify_trace(held[b][i],seq,frame["bits"][b][i])
            if tick==cfg["steps"] and seq!=frame["traces"][b][i]:
                raise ValueError("inconsistent endpoint example")
    check_bits(out["shift"],shift,cfg["steps"])
    check_end(curve[-1],held,losses)
    check_end(out["shift"],shift)


def exact_scores(out):
    """Use integer counts to preserve exact ties through split aggregation."""
    rows = out["curve"]
    def rates_exact(frame):
        return [Fraction(bits.count("1"),len(bits)) for bits in frame["bits"]]
    buckets = [rates_exact(frame) for frame in rows]
    x = [r["step"] for r in rows]
    areas = [sum((b-a)*(u+v) for a,b,u,v in zip(x,x[1:],y,y[1:]))/(2*(x[-1]-x[0]))
             for y in zip(*buckets,strict=True)]
    end = buckets[-1]
    return dict(auc=sum(areas)/5,end=sum(end)/5,b5=end[-1],worst=min(end),
                shift=sum(rates_exact(out["shift"]))/5,bucket_auc=areas,bucket_end=end)


def student_record(split, seed, info, stamp, out, cfg):
    curve = evaluate_curve(out["curve"],cfg["target"])
    practice = training_stats(info["raw"],cfg)
    shifted = rates(out["shift"])
    row = dict(split=split,seed=seed,**curve,**practice,shift=fmean(shifted),shift_buckets=shifted,
               teacher_s=stamp["teacher_s"],training_s=stamp["training_s"],extra_steps=stamp["extra_steps"])
    row["exact"] = exact_scores(out)
    if any(abs(row[k]-float(row["exact"][k]))>1e-13 for k in ("auc","end","b5","worst","shift")):
        raise ValueError("score and rational count disagree")
    return row


def short_choices(raw,train):
    out = []
    for decision in raw["decisions"]:
        if decision is None:
            out.append(None)
            continue
        t,b,i,rule,p,evidence = decision
        out.append([t,b,i,train[b][i],rule,round(p,9),evidence])
    return out


def collect(root,folder,cfg,meta,assignment,digest,timer):
    index = read_json(folder/"scores.json")
    if index["lock"] != digest or set(index["files"]) != set(meta["jobs"]):
        raise ValueError("missing or changed sealed index")
    students = {m:[] for m in cfg["order"]}
    losses = {m:Counter() for m in cfg["order"]}
    attempts = Counter()
    replay = {}
    shift = load_pool(root,assignment,None,"shift")
    previous = None
    num_starts = 0
    num_shift = 0
    num_illustrations = 0
    n = len(meta["jobs"])
    for j,(split,seed,m) in enumerate(jobs(cfg),1):
        timer.between()
        if split!=previous:
            held = load_pool(root,assignment,split,"sealed")
            train = load_pool(root,assignment,split,"train")
            ranks = replay_ranks(list(map(len,held)))
            replay[split] = dict(starts=[[b,i,held[b][i]] for b,i in ranks],seeds={})
            for b,group in enumerate(held):
                for state in group:
                    attempts[b,state] += len(cfg["splits"][split])
            previous = split
        key = batch_key(split,seed,m)
        data = saved(folder,key,digest,index["files"][key])
        check_examples(data,held,shift,cfg,losses[m])
        num_starts += sum(map(len,held))
        num_shift += sum(map(len,shift))
        num_illustrations += len(data["examples"])*len(ranks)
        info,stamp = load_batch(folder,meta,key,restore=False)
        row = student_record(split,seed,info,stamp,data,cfg)
        students[m].append(row)
        group = replay[split]["seeds"].setdefault(str(seed),{})
        group[m] = dict(actions=data["examples"],lessons=short_choices(info["raw"],train),
                        auc=row["auc"],end=row["end"])
        if j%112==0:
            print(f"Checked saved outcomes {j}/{n}",flush=True)
    failures = {}
    for method,counter in losses.items():
        items = sorted(counter,key=lambda x:(-counter[x],x))
        failures[method] = dict(count=sum(counter.values()),states=len(counter),
            buckets=[sum(n for (b,_),n in counter.items() if b==col) for col in range(5)],
            cases=[dict(b=b,start=state,misses=counter[b,state],trials=attempts[b,state],
                        all_methods={m:c[b,state] for m,c in losses.items()}) for b,state in items[:15]])
    verified = dict(held_end=num_starts,shift_end=num_shift,replay_paths=num_illustrations,
                    distinct_held_starts=len(attempts))
    return students, failures, replay, verified
