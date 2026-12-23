"""Independent checks of displayed candidate costs, overlap and practice history."""
from bisect import bisect_right
from collections import Counter, defaultdict
from fractions import Fraction
import gzip
from math import isqrt, lcm
from statistics import mean

from autocurriculum.codec import fingerprint, hash_file, read_json
from feedback_exposure import close
from feedback_physics import all_starts, recoverable, require


def grouping(method,spec):
    if method in ("legacy","baseline"):
        cuts=[1,2,3,6,9] if method=="legacy" else [1,2,3,6]
        require(spec==dict(kind="bands",cuts=cuts),"frozen bands")
        return lambda h,v,f:bisect_right(cuts,f)
    require(spec==dict(kind="energy",height=4,speed=2,offset=2,bias=1,low=4,minimum=4),
            "different reserve threshold")
    # The required integer is the first whose offset square is strictly
    # greater than 4h + 2v². This uses the integer root, not the trainer.
    def key(h,v,f):
        if f<=3:
            return f
        return 5 if f>=isqrt(4*h+2*v*v)-1 else 4
    return key


def check_geometry(data,rows,export,timer):
    by_state={(r["height"],r["velocity"],r["fuel"]):r for r in rows}
    expected={tuple(state) for group in all_starts() for state in group}
    require(set(by_state)==expected and len(rows)==len(expected)==1782,"reserve grid")
    for row,csv_row in zip(rows,export,strict=True):
        require({key:str(value) for key,value in row.items()}==csv_row,"reserve export")
    for m in ("legacy","baseline","challenger"):
        group=grouping(m,data["config"]["arms"][m]["fuel"])
        cells=set()
        count=moves=0
        for j,((h,v,f),r) in enumerate(by_state.items()):
            if j%64==0:
                timer.between()
            def first(g):
                return {a for a in range(min(2,g)+1) if recoverable(h+v+a-1,v+a-1,g-a,23)}
            def mask(values):
                return "".join(str(int(a in values)) for a in range(3))
            row=group(h,v,f)
            cells.add((h,v,row))
            top=max(g for g in range(25) if group(h,v,g)==row)
            base=first(f)
            added=first(top)-base
            require(mask(base)==r["feasible"] and mask(added)==r[m+"_extra"]
                    and r[m+"_max"]==top and r[m+"_group"]==row,"fuel boundary")
            count+=bool(added)
            moves+=len(added)
        require(data["sharing"][m]==dict(rows=len(cells),starts=count,moves=moves),
                "reserve ambiguity counts")


def check_evidence(student,proof,csv_row):
    reasons=proof["reasons"]
    require(int(csv_row["draws"])==sum(reasons.values())==proof["counts"]["draws"],"reason totals")
    for field,n in csv_row.items():
        if field not in ("split","seed","draws"):
            require(int(n)==reasons.get(field,0),"cause CSV")
    for step,(decision,choices) in enumerate(zip(student["decisions"],student["options"],strict=True)):
        if not step:
            require(decision is choices is None,"untrained cue")
            continue
        tick,b,index,reason,p,detail=decision
        gate=detail[2]
        require(0<=b<5 and 0<p<=1 and detail[3]==.55 and tick<2000*step,"gate parameters")
        if gate>=.55:
            require(choices is None and index==detail[1] and reason=="fresh","gate")
            continue
        require(len(choices)==len(set(x[0] for x in choices))==8,"eight distinct IDs")
        for _,counts,cost,cue in choices:
            if cue=="unseen":
                require(counts==[] and cost==-1,"unopened ID")
            elif cue=="link":
                require(tick<8000 and counts and cost==-2,"early link")
            else:
                require(cue=="counts" and counts and cost==counts[0],"coast visits")
        best=min(choices,key=lambda row:row[2])
        require(best[0]==index and detail[4]==[8,best[2]] and
                reason==("bridge" if tick<8000 else "coast"),"recorded decision")
    return reasons


def check_teachers(a,b,expected):
    one,two=a["keys"],b["keys"]
    n=min(len(one),len(two))
    require(int(expected["common"])==n and
            int(expected["same_bucket"])==sum(x//512==y//512 for x,y in zip(one,two)) and
            int(expected["same_launch"])==sum(x==y for x,y in zip(one,two)),"partner alignment")


TRITS=[bytes((v//(3**i))%3 for i in (4,3,2,1,0)) for v in range(243)]


def check_history(blob,training,starts,held,grouping,result,incidents,job,overlap):
    """Decode action trits, counting actual visits separately for each exact fuel."""
    source=gzip.decompress(blob)
    n=len(training["keys"])
    tags=source[-8000-n:-8000]
    actions=b"".join(TRITS[i] for i in source[-8000:])
    require(len(tags)==n and len(actions)==40000,"packed length")
    seen=set()
    keys={(e["state"][0],e["state"][1]) for e in result["errors"]}
    traces=defaultdict(Counter)
    j=0
    for packed,tag in zip(training["keys"],tags,strict=True):
        b,index=divmod(packed,512)
        h,v,f=starts[b][index]
        landing=tag%5==1
        end=j+tag//5
        first=True
        while j<end:
            a=actions[j]
            if not first:
                seen.add((h,v,f))
            if (h,v) in keys:
                traces[h,v,grouping(h,v,f)][f,a,first,landing]+=1
            v=v-1+a
            h=h+v
            f-=a
            first=False
            j+=1
    require(j==40000,"partial training history")
    for e in result["errors"]:
        h,v,f=e["state"]
        entries=traces[h,v,grouping(h,v,f)]
        item=incidents[(*job,e["b"],e["i"])]
        info=item["support"]
        a=e["action"]
        opens=next((g for g in range(f+1,25) if grouping(h,v,g)==grouping(h,v,f)
                    and recoverable(h+v+a-1,v+a-1,g-a,24-e["first"])),None)
        high=Counter()
        if opens is not None:
            for (q,move,_,won),n in entries.items():
                if q>=opens and move==a:
                    high[won]+=n
        require(item["opens"]==opens and item["higher_tried"]==sum(high.values()) and
                item["higher_soft"]==high[True],"higher reserve attempts")
        require(info["visits"]==sum(entries.values()) and
                info["lower"]==sum(n for (q,_,_,_),n in entries.items() if q<f) and
                info["same"]==sum(n for (q,_,_,_),n in entries.items() if q==f) and
                info["initial"]==sum(n for (_,_,primary,_),n in entries.items() if primary),
                "counting a pooled action")
        for a in range(3):
            require(sum(n for (_,x,_,_),n in entries.items() if x==a)==info["actions"][a] and
                    sum(n for (_,x,_,win),n in entries.items() if x==a and win)==info["soft"][a],
                    "counting coast and burn outcomes")
    for i,(bucket,flags) in enumerate(zip(held,result["curve"][-1]["bits"],strict=True),1):
        row=overlap.pop((*job,str(i)))
        history=Counter((s in seen,char) for s,char in zip(bucket,flags,strict=True))
        for actual,label in ((True,"intermediate_seen"),(False,"never_seen")):
            missed="seen_misses" if actual else "unseen_misses"
            require(int(row[label])==history[actual,"1"]+history[actual,"0"] and
                    int(row[missed])==history[actual,"0"],"exact state overlap")


SIZES=(107,89,71,53,35)
BASE=lcm(*SIZES)
SCALES=[BASE//n for n in SIZES]


def measures(item):
    curve=item["series"]
    denom=5*BASE
    require(item["steps"]==40000 and len(curve)==len(item["q"])==21 and
            all(tuple(map(len,row))==SIZES for row in curve),"development step count")
    values=[sum(s.count("1")*k for s,k in zip(row,SCALES,strict=True)) for row in curve]
    auc=Fraction(2*sum(values)-values[0]-values[-1],40*denom)
    end=Fraction(values[-1],denom)
    strict=Fraction(sum(SCALES[e["b"]] for e in item["errors"] if e["kind"]=="strict"),denom)
    return auc,end,strict


def development_rows(root,number,panel,timer):
    folder=root/"runs"/number
    manifest=read_json(folder/"manifest.json")
    config=read_json(folder/"config.json")
    results=read_json(folder/"results.json")
    selected=[(key,group["seeds"]) for key,group in read_json(root/"runs/082/manifest.json")["splits"].items()
              if key.startswith(panel)]
    require(dict(selected)==config["splits"] and config["stage"]==panel,"different development splits")
    out={m:{} for m in config["order"]}
    digests={}
    for split,seeds in selected:
        for j in range(0,8,2):
            timer.between()
            a,b=seeds[j:j+2]
            key=f"{split}-{a}-{b}"
            file=folder/"batches"/(key+".json.gz")
            record=read_json(file)
            stamp=read_json(folder/"receipts"/(key+".json"))
            digests[key]=hash_file(file)
            obj=record["data"]
            require(digests[key]==stamp["hash"] and fingerprint(obj)==stamp["digest"] and
                    record["identity"]==stamp["identity"]==manifest["identity"] and
                    obj["split"]==split and obj["first"]==a and obj["second"]==b and
                    stamp["steps"]==80000*len(out) and stamp["extra_steps"]==0,"development batch")
            for arm in config["order"]:
                students=obj["items"][arm]
                for u,seed in enumerate((a,b)):
                    item=students[u]
                    require(item["seed"]==seed and item["method"]==arm,"student identity")
                    if arm.startswith("yoked"):
                        donor=obj["items"][config["arms"][arm]["donor"]][1-u]
                        require(item["donor_tape"]==donor["tape"] and
                                item["donor"]==donor["seed"],"transfer")
                    out[arm][split,seed]=(measures(item),item)
    require(set(digests)==set(manifest["jobs"]) and results["source"]==fingerprint(digests),
            "development roster")
    for arm,entries in out.items():
        for j,metric in enumerate(("auc","end","strict")):
            close(mean(values[0][j] for values in entries.values()),results["stats"][arm][metric],metric)
    return out


def bins_metric(rows):
    return mean((auc+2*end-strict)/4 for (auc,end,strict),item in rows.values())


def check_match(left,right,result):
    ok=True
    for name,tag in (("step","paid"),("draw","draws")):
        def shares(rows):
            values=[v[1][tag] for v in rows.values()]
            if tag=="paid":
                require(all(sum(x)==2000 for item in values for x in item),"paid steps")
            p=[[0.]*5 for _ in range(21)]
            for windows in values:
                require(len(windows)==20,"missing window")
                for w,x in enumerate([*windows,list(map(sum,zip(*windows))) ]):
                    for i,n in enumerate(x):
                        p[w][i]+=n/sum(x)/len(values)
            return p
        differences=[[abs(x-y) for x,y in zip(a,b)] for a,b in zip(shares(left),shares(right))]
        tv=mean(sum(s)/2 for s in differences[:20])
        gap=max(differences[20])
        close(tv,result[name][0],"development exposure TV")
        close(gap,result[name][1],"development gap")
        ok &= tv<=.03 and gap<=.015
    if "peer" in result:
        peers=[item["matching"] for _,item in right.values()]
        overlap=mean(p["overlap"] for p in peers)
        tv=mean(p["task_tv"] for p in peers)
        close(overlap,result["peer"]["overlap"],"development overlap")
        close(tv,result["peer"]["task_tv"],"development task TV")
        ok &= overlap>=.97 and tv<=.03
    require(ok==result["adequate"],"development pass")
    return ok


def review_metric(live,yoked,clock,entry):
    credits=[]
    passes=[]
    for label,other in (("yoked",yoked),("clock",clock)):
        require(live.keys()==other.keys(),"nonpaired teacher panels")
        passes.append(check_match(live,other,entry["checks"][label]))
        for i in (0,1):
            splits=Counter()
            for k,(scores,item) in live.items():
                splits[k[0]]+=(scores[i]-other[k][0][i])/8
            least=mean(sorted(splits.values())[:3])
            typical=mean(splits.values())
            close(typical,entry["effects"][len(credits)],"development effect")
            close(least,entry["lower_three"][len(credits)],"worst three partitions")
            credits.append((3*typical+least)/4)
    require(all(passes)==entry["adequate"],"development match")
    return (min(credits)+mean(credits))/2


def validate_development(root,data,timer):
    for stamp in ("094","120"):
        panel="W" if stamp=="094" else "Y"
        expected="089" if panel=="W" else "106"
        folder=root/"runs"/stamp
        decision=read_json(folder/"decision.json")
        result=read_json(folder/"results.json")
        choice=read_json(folder/"choice.json")
        require(choice["input"]==hash_file(folder/"decision.json") and
                choice["source"]==hash_file(folder/"results.json") and
                choice["ranking"]==result["ranking"],"panel freeze")
        visible=data["development"][panel]
        require(visible["stats"]==result["stats"] and visible["shortlist"]==choice["ranking"] and
                visible["trials"] and [x["rank"] for x in visible["trials"]]==decision["ranking"],
                "displayed selection")
        ids=[f"{n:03}" for n in (range(84,94) if panel=="W" else range(101,119))]
        require(sorted(decision["inputs"])==ids,"complete trial roster")
        if panel=="Y":
            reference=development_rows(root,"089","U",timer)["challenger"]
        for ranking in (decision["ranking"],choice["ranking"]):
            initial=ranking is decision["ranking"]
            if not initial:
                rows=development_rows(root,stamp,panel,timer)
            verified=[]
            for row in ranking:
                trial=row["id"]
                if initial:
                    require(hash_file(root/"runs"/trial/"results.json")==decision["inputs"][trial],
                            "changed U measurements")
                    group=development_rows(root,trial,"U",timer)
                    key="challenger" if panel=="W" else "live"
                    source=next(x for x in visible["trials"] if x["rank"]["id"]==trial)
                    require(source["design"]==read_json(root/"configs/practice"/(trial+".json")) and
                            source["metrics"]==read_json(root/"runs"/trial/"results.json")["stats"][key],
                            "candidate evidence")
                if panel=="W":
                    val=bins_metric(group["challenger"] if initial else rows["fuel"+trial])
                elif initial:
                    val=review_metric(group["live"],group["yoked"],reference,row)
                else:
                    val=review_metric(rows["live"+trial],rows["yoked"+trial],rows["clock"],row)
                require(val==Fraction(row["fraction"]),"exact development value")
                close(val,row["score"],"score")
                verified.append((not row["adequate"],-val,trial))
            require(verified==sorted(verified),"ranking order")
        require({x["id"] for x in choice["ranking"]}=={x["id"] for x in decision["ranking"][:3]}
                and choice["ranking"][0]["id"]==visible["leader"]==choice["winner"]["id"]==expected,
                "wrong selected candidate")
        if panel=="W":
            base=rows["baseline"]
            selected=rows["fuel089"]
            require(bins_metric(selected)>bins_metric(base) and
                    sum(selected[k][0][1]-base[k][0][1] for k in base)>=0 and
                    sum(selected[k][0][2]-base[k][0][2] for k in base)<0 and
                    choice["clock"]=="challenger","choice of fuel for the teacher")
        print("Independent U and",panel,"selection passed",expected,flush=True)


def check_local(practice,peers,rows):
    for item in rows:
        m=item["control"]
        index=int(item["split"][1:])-1
        interval=slice(8*index,8*(index+1))
        control=m if m=="yoked" else "challenger"
        passed=True
        for unit in ("draw","step"):
            def averaged(group):
                windows=practice.windows[group,unit][interval]
                totals=practice.full[group,unit][interval]
                require(len(windows)==len(totals)==8,"local group incomplete")
                return [[mean(seq) for seq in zip(*w)] for w in zip(*windows)]+[list(map(mean,zip(*totals)))]
            absolute=[[abs(a-b) for a,b in zip(u,v)] for u,v in zip(averaged("live"),averaged(control))]
            tv=mean(sum(x) for x in absolute[:20])/2
            gap=max(absolute[20])
            close(tv,item[unit+"_tv"],"local TV")
            close(gap,item[unit+"_gap"],"local largest gap")
            passed &= tv<=.03 and gap<=.015
        if m=="yoked":
            group=peers[interval]
            for field in ("overlap","task_tv"):
                close(mean(x[field] for x in group),item[field],field)
            passed &= item["overlap"]>=.97 and item["task_tv"]<=.03
        require(passed==item["matched"],"wrong local decision")
