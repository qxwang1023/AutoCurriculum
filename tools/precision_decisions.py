"""Recalculate Z exposure gates and votes from counts and integer landing totals."""
from bisect import bisect_left,bisect_right
from collections import Counter
from itertools import combinations
from math import comb
from random import Random
from statistics import mean,stdev

from feedback_exposure import close
from feedback_physics import require
from precision_checks import DEN, TESTS


def validate_training(r,cost,raw,partner,shared):
    steps=raw["paid"]
    draws=raw["draws"]
    require(len(draws)==len(steps)==20 and all(sum(w)==2000 for w in steps)
            and all(len(w)==5 and all(isinstance(x,int) and x>=0 for x in w) for w in steps+draws)
            and int(r["steps"])==40000 and int(r["extra_steps"])==0,"training matrix")
    total=sum(map(sum,draws))
    require(total==raw["episodes"]+int(raw["cut"]>0)==int(r["draw_count"])
            and 0<=raw["cut"]<24 and 0<raw["distinct"]<=min(total,1072)
            and int(r["partner_seed"])==partner and int(r["shared_teacher_seed"])==shared
            and int(r["distinct"])==raw["distinct"] and int(r["episodes"])==raw["episodes"]
            and int(r["censored"])==int(raw["cut"]>0) and 0<=cost[1]<=cost[0]<=cost[2],
            "budget, donor or time")
    if raw["method"]=="live":
        require(sum(raw["reasons"].values())==total,"live account")
    for k in ("learning","decisions","tape","q","audit"):
        require(len(bytes.fromhex(raw[k]))==32,"incomplete history digest")
    for b in range(5):
        require(int(r[f"steps_B{b+1}"])==sum(w[b] for w in steps)
                and int(r[f"draws_B{b+1}"])==sum(w[b] for w in draws)
                and int(r[f"wins_B{b+1}"])==raw["wins"][b],"training cost")
    detail=dict(draw_count=total,episodes=raw["episodes"],distinct=raw["distinct"],
                training_s=cost[0],teacher_s=cost[1],train_success=sum(raw["wins"])/raw["episodes"],
                length=(40000-raw["cut"])/raw["episodes"])
    for k,v in detail.items():
        close(v,r[k],k)
    return detail


def partner(donor,receiver,peer_csv):
    # The recorded independent training audit verifies every proposed ID.
    # Here we check the digest, overlap and necessary marginal consequences.
    info=receiver["peer"]
    x,y=[list(map(sum,zip(*item["draws"]))) for item in (donor,receiver)]
    n,m=sum(x),sum(y)
    require(info["source"]==donor["tape"] and info["donor"]==donor["seed"]
            and info["donor_draws"]==n and info["draws"]==m
            and info["unused"]==max(0,n-m) and info["padded"]==max(0,m-n)
            and sum(abs(a-b) for a,b in zip(x,y))==abs(m-n)
            and info["tail_steps"]+info["common_steps"]==40000,"paired sequence")
    if m==n:
        require(receiver["tape"]==donor["tape"],"equal length, different tape")
    require((m>n)==(info["tail_steps"]>0) and info["padded"]<=info["tail_steps"]<=info["padded"]*24,
            "recycled step lengths")
    close(min(m,n)/max(m,n),info["overlap"],"common prefix")
    distance=sum(abs(b/m-a/n) for a,b in zip(x,y))/2
    require(distance-1e-12<=info["task_tv"]<=1-info["overlap"]+1e-12,"impossible launch variation")
    for key,val in info.items():
        require(str(val)==peer_csv[key],"peer CSV")
    return info


def local(data,exposure,peers,splits,export):
    for expected in data["local"]:
        label=expected["split"]
        m=expected["control"]
        start=32*list(splits).index(label)
        at=slice(start,start+32)
        ok=True
        r=export.pop((label,m))
        for k,v in expected.items():
            require(("" if v is None else str(v))==r[k],"local exposure CSV")
        for unit in ("draw","step"):
            def values(arm):
                windows=exposure.windows[arm,unit][at]
                full=exposure.full[arm,unit][at]
                return [[mean(col) for col in zip(*bucket)] for bucket in zip(*windows)]+[list(map(mean,zip(*full)))]
            diffs=[[abs(x-y) for x,y in zip(a,b)] for a,b in zip(values("live"),values(m))]
            gap=max(diffs[-1])
            tv=mean(sum(w) for w in diffs[:-1])/2
            close(gap,expected[unit+"_gap"],"local gap")
            close(tv,expected[unit+"_tv"],"local total variation")
            ok &= tv<=.03 and gap<=.015
        if m=="yoked":
            for key in ("overlap","task_tv"):
                close(mean(p[key] for p in peers[at]),expected[key],"local peer")
            ok &= expected["task_tv"]<=.03 and expected["overlap"]>=.97
        for k in ("auc","end"):
            close(expected[k],data["effects"]["live-"+m][k]["splits"][label],"local contrast")
        require(ok==expected["matched"],"different local decision")
    require(not export,"unused local checks")


def nested(pairs,values,cohort,records,data,controls):
    for comparator in ("yoked","clock"):
        for split,ids in cohort.items():
            for seed in ids:
                r=pairs.pop((split,str(seed),comparator))
                a,b=values["live",split,seed],values[comparator,split,seed]
                for metric,scale in DEN.items():
                    if metric in r:
                        close((a[metric]-b[metric])/scale,r[metric],"student pair")
                for k in ("b5","worst","forget","restricted_steps","shift"):
                    close(controls["live",split,seed][k]-controls[comparator,split,seed][k],
                          r[k],"descriptive pair")
        for metric in ("auc","end"):
            key="live-"+comparator
            series=data["blocks"][key][metric]
            require([(x["size"],x["offset"]) for x in series]==
                    [(n,j) for n in (8,16,32) for j in range(0,32,n)],"block order")
            for section in series:
                size,k=section["size"],section["offset"]
                r=records.pop((key,metric,str(size),str(k+1)))
                require(int(r["last"])==k+size,"block end")
                counts=Counter()
                total=0
                for split,ids in cohort.items():
                    delta=sum(values["live",split,a][metric]-values[comparator,split,a][metric] for a in ids[k:k+size])
                    counts[(delta>0)-(delta<0)]+=1
                    total+=delta
                    close(delta/(DEN[metric]*size),section["splits"][split],"nested score")
                    close(section["splits"][split],r[split],"nested export")
                close(total/(36*DEN[metric]*size),section["mean"],"block mean")
                close(section["mean"],r["mean"],"block CSV mean")
                for name,sign in (("positive",1),("ties",0),("negative",-1)):
                    require(counts[sign]==section[name]==int(r["tied" if not sign else name]),"block vote")
    require(not pairs and not records,"unused comparisons")


def inference(data,values,cohort,checks,export,timer):
    rng=Random(2312123)
    indices=[rng.choices(range(36),k=36) for _ in range(32000)]
    votes={}
    for a,b,metric in TESTS:
        timer.between()
        key=a+"-"+b
        result=data["effects"][key][metric]
        row=export.pop((key,metric))
        require(result["primary"] and row["primary"]=="1","omitted primary test")
        paired=[]
        by_split=[]
        scale=DEN[metric]*32
        for s,ids in cohort.items():
            delta=[values[a,s,seed][metric]-values[b,s,seed][metric] for seed in ids]
            paired.extend(delta)
            by_split.append(sum(delta))
            close(sum(delta)/scale,result["splits"][s],"primary split")
            close(sum(delta)/scale,row[s],"exported primary split")
        boot=sorted(sum(by_split[i] for i in draw) for draw in indices)
        up=sum(x>0 for x in by_split)
        down=sum(x<0 for x in by_split)
        decision="gain" if up>=27 and boot[100]>0 else "loss" if down>=27 and boot[31900]<0 else "unresolved"
        expected=dict(mean=sum(by_split)/(36*scale),low=boot[800]/(36*scale),high=boot[31200]/(36*scale),
                      adjusted_low=boot[100]/(36*scale),adjusted_high=boot[31900]/(36*scale),
                      positive=up,negative=down,ties=36-up-down,sd=stdev(by_split)/scale,
                      pair_positive=sum(x>0 for x in paired),pair_negative=sum(x<0 for x in paired),
                      pair_ties=paired.count(0))
        for k,x in expected.items():
            close(x,result[k],metric+" "+k)
            close(x,row[k],"export "+k)
        for n,x in enumerate([max(by_split),min(by_split)]):
            close((sum(by_split)-x)/(35*scale),result["leave_out"][n],"influence")
        require(decision==row["verdict"]==result["verdict"],"primary decision")
        votes[key,metric]=decision
        print(key,metric,decision,up,36-up-down,down,"by whole partition")
    joint={}
    for arm in ("clock","yoked"):
        key="live-"+arm
        x,y=votes[key,"auc"],votes[key,"end"]
        joint[key]="unmatched" if not checks[arm] else x if x==y else "unresolved"
    x,y=joint.values()
    joint["feedback"]="unmatched" if not all(checks.values()) else x if x==y else "unresolved"
    require(not export and data["verdict"]==joint,"joint claims")
    print("Independent Z decisions passed",joint,flush=True)


def subset_signs(units,n):
    """Partition the 16 dyads in halves and count compatible sums via binary search."""
    width=len(units)//2
    yes=equal=0
    for left in range(max(0,n-width),min(width,n)+1):
        second=sorted(sum(v) for v in combinations(units[width:],n-left))
        for group in combinations(units[:width],left):
            cutoff=-sum(group)
            hi=bisect_right(second,cutoff)
            equal+=hi-bisect_left(second,cutoff)
            yes+=len(second)-hi
    return yes,equal


def verify_subsets(data,cohort,values,export,timer):
    for a,b,k in TESTS:
        label=a+"-"+b
        for width,r in zip((8,16,32),data["subsets"][label][k],strict=True):
            require(r["size"]==width,"wrong subset size")
            total=comb(16,width//2)
            nwin=ntie=0
            distribution=[1.]
            for s,seeds in cohort.items():
                timer.between()
                diff=[values[a,s,seed][k]-values[b,s,seed][k] for seed in seeds]
                units=[sum(diff[i:i+2]) for i in range(0,32,2)]
                win,tie=subset_signs(units,width//2)
                expected=dict(total=total,positive=win,ties=tie,negative=total-win-tie)
                row=export.pop((label,k,str(width),s))
                require(expected==r["partitions"][s] and all(int(row[f])==n for f,n in expected.items()),
                        "subset signs")
                nwin+=win
                ntie+=tie
                p=win/total
                distribution=[p*x+(1-p)*y for x,y in zip([0.]+distribution,distribution+[0.])]
            for x,y in zip(distribution,r["distribution"],strict=True):
                close(x,y,"conditional count")
            close(sum(distribution[27:]),r["at_least"],"vote only")
            close(nwin/total,r["positive"],"expected positives")
            close(ntie/total,r["ties"],"expected ties")
            close(36-(nwin+ntie)/total,r["negative"],"expected losses")
    require(not export,"unused subsets")
