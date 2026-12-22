"""Independent retrospective checks on saved commands and Q rows.

The check uses a bounded search over remaining fuel, a different implementation
of the bin boundaries and direct counts of training ticks. It never selects
a new command for a student.
"""
from collections import Counter, defaultdict
from functools import lru_cache

PEER = dict(adaptive="uniform",uniform="adaptive",original="uniform",static="adaptive")


def check(ok,why):
    if not ok:
        raise ValueError("retrospective check failed: "+why)


def expense(raw):
    ids = b"".join(bytes([b])*len(text) for b,_,text,_ in raw["records"])
    check(len(ids)==40000,"missing steps")
    return [[0]*5]+[[ids.count(b,left,left+2000) for b in range(5)] for left in range(0,40000,2000)]


def encode(h,v,f,m):
    boundaries = (3,6,9,12,15,18) if m=="original" else (1,2,3,6,9)
    return h,v,sum(f>=x for x in boundaries)


@lru_cache(maxsize=65536)
def choices(h,v,f,n):
    """Enumerate affordable paths with a time and fuel limit."""
    viable = []
    if n>0:
        for a in range(min(3,f+1)):
            w = v-1+a
            x = h+w
            if (x<=0 and w>=-1) or (0<x<=40 and choices(x,w,f-a,n-1)):
                viable.append(a)
    return viable


def trace(start,commands):
    h,v,f = start
    lost = None
    path = []
    end = None
    for i,ch in enumerate(commands):
        check(not end,"late flight action")
        can = choices(h,v,f,24-i)
        a = int(ch)
        if a not in can and lost is None:
            lost = i+1
        before = [h,v,f]
        f -= a
        v += a-1
        h = max(0,h+v)
        path.append(dict(before=before,after=[h,v,f],thrust=a,feasible=can))
        if h==0:
            end = "soft" if v>=-1 else "crash"
        elif h>40:
            end = "escape"
        elif i==23:
            end = "timeout"
    check(end and ((end=="soft")== (lost is None)),"first loss")
    return dict(trace=path,outcome=end,actions=commands,first_irreversible=lost)


def coverage(state,m,q):
    h,v,f = state
    row = q.get(encode(h,v,f,m))
    if row is None:
        return "unvisited",list(range(min(f+1,3)))
    legal = row[:1+f]
    best = [i for i,w in enumerate(legal) if w==max(legal)]
    return ("strict" if len(best)==1 else "tie"),best


def seen(raw,train,m,targets,q):
    pairs = {(h,v) for h,v,f in targets}
    counts = defaultdict(Counter)
    for b,i,text,_ in raw["records"]:
        height,velocity,fuel = train[b][i]
        cumulative = 0
        for t,c in enumerate(text):
            speed = velocity+cumulative-t
            if (height,speed) in pairs:
                left = fuel-cumulative
                counts[encode(height,speed,left,m)][left] += 1
            cumulative += int(c)
            height += velocity+cumulative-(t+1)
    out = {}
    for state in targets:
        key = encode(*state,m)
        by_fuel = counts[key]
        check(bool(by_fuel)==(key in q),"training coverage")
        out[state] = dict(fuels={str(k):v for k,v in by_fuel.items()},visits=sum(by_fuel.values()),
                          exact=by_fuel[state[2]],q=q.get(key))
    return out


def spaced(values):
    return " ".join(map(str,values))


class Census:
    def __init__(self,data,tables,case):
        self.tables = tables
        self.records = {}
        self.peers = defaultdict(list)
        self.counts = {m:Counter() for m in PEER}
        self.initial = data["initial_q"]
        check(case==data["failure_case"],"standalone case")
        self.top = case
        self.case_records = {m:[] for m in ("adaptive","uniform")}
        leader = data["failures"]["adaptive"]["cases"][0]
        check(leader["start"]==case["start"] and leader["b"]==case["bucket"],"selection of failure")
        for r in data["misses"]:
            key = r["method"],r["split"],r["seed"],r["b"],r["index"]
            check(key not in self.records,"repeated miss")
            self.records[key] = r
            self.peers[r["split"],r["seed"],PEER[r["method"]]].append(r)

    def student(self,s,seed,m,raw,held,train,frame):
        q = {(h,v,f):[x,y,z] for h,v,f,x,y,z in raw["snapshots"][-1]["q"]}
        targets = set()
        failures = []
        focus = None
        for b,group in enumerate(held):
            for i,start in enumerate(group):
                cmd = frame["traces"][b][i]
                kind,maxima = coverage(start,m,q)
                check(int(cmd[0])==maxima[0],"initial action")
                self.counts[m][kind] += 1
                won = frame["bits"][b][i]=="1"
                if start==self.top["start"] and m in self.case_records:
                    focus = dict(split=s,seed=seed,actions=cmd,soft=won)
                    targets.add(tuple(start))
                if not won:
                    path = trace(start,cmd)
                    j = path["first_irreversible"]
                    event = path["trace"][j-1]
                    point = tuple(event["before"])
                    targets.add(point)
                    failures.append((b,i,start,path,event,point))
        lookup = seen(raw,train,m,targets,q) if targets else {}
        if focus:
            self.case_records[m].append(dict(**focus,**lookup[tuple(self.top["start"])]))
        for r in self.peers.pop((s,seed,m),[]):
            b,i = r["b"],r["index"]
            check(m==r["peer"] and r["peer_actions"]==frame["traces"][b][i] and
                  r["peer_soft"]==(frame["bits"][b][i]=="1"),"paired stored command")
        for b,i,start,path,event,point in failures:
            r = self.records.pop((m,s,seed,b,i))
            j = path["first_irreversible"]
            a = event["thrust"]
            kind,maxima = coverage(point,m,q)
            check(a==maxima[0] and event["feasible"],"greedy preference")
            tie = bool(set(maxima)&set(event["feasible"]))
            h,v,f = point
            counts = lookup[point]
            other = sorted(int(k) for k in counts["fuels"] if int(k)!=f and a in choices(h,v,int(k),25-j))
            expected = dict(method=m,split=s,seed=seed,b=b,index=i,start=start,actions=path["actions"],
                            outcome=path["outcome"],step=j,state=list(point),feasible=event["feasible"],
                            action=a,preference=kind,viable_tie=tie,other_fuel=other,**counts)
            check(all(r[k]==val for k,val in expected.items()),"decision detail")
            q0,q1,q2 = counts["q"] or [None]*3
            self.tables.check("misses",(m,s,seed,"B"+str(b+1),i),dict(
                height=start[0],speed=start[1],fuel=start[2],commands=spaced(path["actions"]),
                outcome=path["outcome"],first_loss=j,at_height=h,at_speed=v,at_fuel=f,thrust=a,
                feasible=spaced(event["feasible"]),preference=kind,viable_tie=int(tie),
                visits=counts["visits"],exact=counts["exact"],
                observed_fuels=spaced(sorted(map(int,counts["fuels"]))),other_fuel=spaced(other),
                q0=q0,q1=q1,q2=q2,peer=r["peer"],peer_commands=spaced(r["peer_actions"]),
                peer_success=int(r["peer_soft"])))

    def finish(self):
        check(not self.records and not self.peers,"unmatched case or peer")
        check(self.counts==self.initial,"coverage of all starting rows")
        case = self.top
        check(self.case_records==case["records"],"top launch histories")
        start = case["start"]
        check(choices(*start,24)==case["feasible"],"reachable thrusts")
        need = next(f for f in range(start[2]+1) if choices(start[0],start[1],f,24))
        check(need==case["needed"],"minimum fuel")
        paths = {r["actions"]:trace(start,r["actions"]) for rows in self.case_records.values() for r in rows}
        check(paths==case["paths"],"trajectory analysis")
        for m,group in self.case_records.items():
            lost = Counter(str(paths[r["actions"]]["first_irreversible"]) for r in group if not r["soft"])
            summary = dict(trials=len(group),successes=sum(r["soft"] for r in group),
                           no_row=sum(r["visits"]==0 for r in group),
                           missed_unallocated=sum(r["visits"]==0 and not r["soft"] for r in group),
                           unseen=sum(r["exact"]==0 for r in group),first_loss=dict(lost),
                           first_action={c:sum(r["actions"].startswith(c) for r in group) for c in "012"})
            check(summary==case["summaries"][m],"diagnostic counts")
        choices.cache_clear()
        print("Verified all four failure censuses, training visits, first irreversible commands and peer outcomes.",
              flush=True)
