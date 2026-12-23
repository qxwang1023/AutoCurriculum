"""Independent counters for 081. Read the binary lesson keys and duration bytes."""
from collections import Counter
import gzip
from itertools import accumulate
import json
from math import isclose
from statistics import mean
from struct import unpack_from

from feedback_physics import require


def close(a,b,label):
    require(isclose(float(a),float(b),rel_tol=1e-12,abs_tol=1e-13),
            f"{label} mismatch: {a!r} and {b!r}")


def read_training(blob,sizes):
    data = gzip.decompress(blob)
    require(data[:4]==b"ACR2","invalid training format")
    base = 8+int.from_bytes(data[4:8],"little")
    meta = json.loads(data[8:base])
    n = meta["count"]
    require(meta["dev"] is None and not meta["full"] and len(data)==base+3*n+8000,
            "unexpected payload on a sealed training run")
    keys = unpack_from("<"+str(n)+"H",data,base)
    tags = data[base+2*n:base+3*n]
    durations = [v//5 for v in tags]
    require(sum(durations)==40000 and min(durations)>0 and max(durations)<=24,
            "total paid steps")
    ticks = list(accumulate(durations,initial=0))
    draws = [[0]*5 for _ in range(20)]
    steps = [[0]*5 for _ in range(20)]
    wins = [0]*5
    for i,key in enumerate(keys):
        b,k = divmod(key,512)
        if b>=5 or k>=sizes[b]:
            raise ValueError("out-of-range training index")
        pos,end = ticks[i],ticks[i+1]
        window = pos//2000
        draws[window][b] += 1
        over = max(0,end-2000*(window+1))
        steps[window][b] += end-pos-over
        if over:
            steps[window+1][b] += over
        if tags[i]%5==1:
            wins[b]+=1
        if tags[i]%5==0 and i!=n-1:
            raise ValueError("early censored flight")
    require(all(sum(w)==2000 for w in steps),"window budget")
    return dict(keys=keys,ticks=ticks,draw=draws,step=steps,wins=wins,
                censored=int(tags[-1]%5==0),raw=meta["raw"],signatures=meta["q_hashes"])


def check_pair(donor,recipient,expected):
    a,b = donor["keys"],recipient["keys"]
    n,m = len(a),len(b)
    actual = (a+a[-256:]*(max(0,m-n)//256+1))[:m]
    require(actual==b,"wrong donor sequence")
    u,v = Counter(a),Counter(b)
    common = recipient["ticks"][min(n,m)]
    # TV is one minus the overlapping mass.
    tv = 1-sum(min(u[i]*m,v[i]*n) for i in u)/(m*n)
    result = dict(donor_draws=n,draws=m,common_steps=common,tail_steps=40000-common,
                  padded=max(0,m-n),unused=max(0,n-m),overlap=min(n,m)/max(n,m),task_tv=tv)
    for k,value in result.items():
        close(value,expected[k],k)
    return result


def proportions(values):
    total = sum(values)
    return [x/total for x in values]


class Practice:
    def __init__(self, names):
        self.windows = {(m,key):[] for m in names for key in ("step","draw")}
        self.full = {k:[] for k in self.windows}

    def add(self,m,t):
        for label in ("step","draw"):
            self.windows[m,label].append([proportions(w) for w in t[label]])
            self.full[m,label].append(proportions(list(map(sum,zip(*t[label])))))

    def check(self, payload, peers, *, clock="clock", recipients=192):
        windows,totals = {},{}
        for (m,label),values in self.windows.items():
            series = [[mean(x) for x in zip(*window)] for window in zip(*values)]
            shares = list(map(mean,zip(*self.full[m,label])))
            table = payload["table"][m]
            for a,b in zip(series+[shares],table[label+"_windows"]+[table[label+"_share"]],strict=True):
                for x,y in zip(a,b,strict=True):
                    close(x,y,"mean share")
            windows[m,label],totals[m,label] = series,shares
        adequate = {}
        for m in ("yoked","clock"):
            match = payload["match"][m]
            actual = clock if m=="clock" else m
            passed = True
            for unit in ("step","draw"):
                values = []
                for x,y in zip(windows["live",unit],windows[actual,unit]):
                    values.append(sum(max(0,a-b) for a,b in zip(x,y)))
                gaps = [a-b for a,b in zip(totals["live",unit],totals[actual,unit])]
                peak = max(map(abs,gaps))
                for k,items in [("windows",values),("gaps",gaps)]:
                    for x,y in zip(items,match[unit][k],strict=True):
                        close(x,y,k)
                close(mean(values),match[unit]["mean_tv"],"TV")
                close(peak,match[unit]["max_gap"],"full gap")
                passed &= mean(values)<=.03 and peak<=.015
            if m=="yoked":
                link = match["peer"]
                for k in ("overlap","task_tv"):
                    close(mean(p[k] for p in peers),link[k],k)
                for k in ("padded","unused"):
                    require(link[k]==sum(p[k] for p in peers) and
                            link[k+"_runs"]==sum(bool(p[k]) for p in peers),"tail totals")
                require(len(peers)==recipients,"partial peer roster")
                passed &= link["overlap"]>=.97 and link["task_tv"]<=.03
            require(passed==match["adequate"],"exposure gate")
            adequate[m] = passed
        return adequate
