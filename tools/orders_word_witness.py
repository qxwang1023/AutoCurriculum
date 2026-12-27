"""How far from the observed partition counts can the first adverse word occur?"""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from tools.orders_count_proof import DEN,RULES
from tools.orders_reference import ensure
from tools.orders_sign_tail import inputs
from autocurriculum.codec import canonical
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import exclusive,working_set_peak


def feasible(n,k,m):
    return 0<=k<n and 1<=m<=n and (n-k)*m>=n


def validate(scores):
    ensure(1<=len(scores)<=36 and all(type(x) is int for x in scores),"integer split scores")


def score(weights,values):
    return sum(w*v for w,v in zip(weights,values,strict=True))


def cheapest(scores,k,m):
    """A concrete minimum with k omissions and a maximum count m."""
    validate(scores)
    n = len(scores)
    ensure(feasible(n,k,m),"impossible repetition limit")
    keep = sorted(range(n),key=lambda j:(scores[j],j))[:n-k]
    weights = [0]*n
    left = k
    for j in keep:
        extra = min(left,m-1)
        weights[j] = 1+extra
        left -= extra
    ensure(sum(weights)==n and weights.count(0)==k and max(weights)<=m,"invalid witness")
    return tuple(weights)


def dynamic(scores,cap,guard):
    """Use original order, tracking used places and distinct indices, never sorting scores."""
    validate(scores)
    n = len(scores)
    ensure(1<=cap<=n,"multiplicity bound")
    costs = {(0,0):0}
    for j,x in enumerate(scores):
        guard()
        current = {}
        for (total,distinct),best in costs.items():
            lo = max(0,n-total-cap*(n-j-1))
            for t in range(lo,min(cap,n-total)+1):
                key = total+t,distinct+int(t>0)
                val = best+t*x
                if key not in current or val<current[key]:
                    current[key] = val
        costs = current
    ensure(all(t==n for t,_ in costs),"wrong word length")
    return {n-d:v for (_,d),v in costs.items()}


def literal(scores,guard):
    n = len(scores)
    ensure(n<=6,"too many ordered words")
    minima = {}
    for i,draw in enumerate(product(range(n),repeat=n)):
        if i%1024==0:
            guard()
        freq = Counter(draw)
        k = n-len(freq)
        s = sum(scores[x] for x in draw)
        for m in range(max(freq.values()),n+1):
            minima[k,m] = min(minima.get((k,m),s),s)
    return minima


def at_cap(scores,m,guard):
    n = len(scores)
    check = dynamic(scores,m,guard)
    solution = {}
    for k in range(n):
        if not feasible(n,k,m):
            ensure(k not in check,"unexpected dynamic state")
            continue
        weights = cheapest(scores,k,m)
        v = score(weights,scores)
        ensure(check[k]==v,"minimum and bounded recurrence differ")
        solution[k,m] = v
    return solution


def first(table,n,threshold):
    """Minimum substitutions at full cap. Then smallest cap and its closest witness."""
    pairs = [(m,k) for (k,m),v in table.items() if v<threshold]
    if not pairs:
        return None
    distance = min(k for m,k in pairs if m==n)
    m,k = min(pairs)
    return distance,m,k


def pilot(timer):
    for scores in ((0,)*4,(-5,0,2,-1,9,4),(0,1,1,1,0),(7,-3,2,1)):
        with timer.batch():
            tab = {key:v for m in range(1,len(scores)+1)
                   for key,v in at_cap(scores,m,timer.check).items()}
            ensure(tab==literal(scores,timer.check),"literal word equivalence")
            print("Fixture",scores,"caps and distances",len(tab))
    with timer.batch():
        synthetic = tuple((j%9)-2 for j in range(36))
        print("Full-length synthetic cap 36",len(at_cap(synthetic,36,timer.check)))


def show(label,j,k,m,weights,columns):
    totals = [score(weights,col) for col in columns]
    wins = [score(weights,[int(v>0) for v in col]) for col in columns]
    ensure(max(weights)<=m and weights.count(0)==k,"displayed witness")
    print(label,RULES[j],"k",k,"cap",m,"max",max(weights),"totals",totals,
          "pp",[f"{100*v/DEN:+.9f}" for v in totals],"wins",wins,
          "omit",[i+1 for i,w in enumerate(weights) if w==0],
          "repeat",[(i+1,w) for i,w in enumerate(weights) if w>1])
    return totals,wins


def solve(timer,columns,detail):
    cache = {}
    proof = sha256()
    events = {"negative":(0,False),"nonpositive":(1,False),"wins<27":(27,True)}
    vectors = [[tuple(int(x>0) for x in values) for values in columns],columns]
    for idx,tables in enumerate(vectors):
        for j,col in enumerate(tables):
            if col not in cache:
                solution = {}
                for cap in range(1,37):
                    with timer.batch():
                        solution.update(at_cap(col,cap,timer.check))
                cache[col] = solution
            with timer.batch():
                entries = sorted(cache[col].items())
                proof.update(canonical([idx,RULES[j],entries]))
                ensure(all(cache[col][0,m]==sum(col) for m in range(1,37)),"unmodified roster")
                print("Checked",RULES[j],"count" if idx==0 else "total",len(entries),"cells")
    for name,(test,use_count) in events.items():
        with timer.batch():
            subject = vectors[0 if use_count else 1]
            limits = [first(cache[col],36,test) for col in subject]
            ensure(all(limits),"no adverse composition for an order")
            print(name,"(fewest replacements, lowest possible cap, replacements at this cap)",limits)
            easiest,hardest = min(t[0] for t in limits),max(t[0] for t in limits)
            min_cap,max_cap = min(t[1] for t in limits),max(t[1] for t in limits)
            certificates = {"distance":False,"cap":False}
            for j,(k,m,h) in enumerate(limits):
                col = subject[j]
                ensure(cache[col][k-1,36]>=test>cache[col][k,36],"lower distance certificate")
                for a,b in ((k,36),(h,m)):
                    weights = cheapest(col,a,b)
                    vals = [score(weights,c) for c in subject]
                    ensure(vals[j]<test,"adverse witness")
                    covers_all = max(vals)<test
                    if covers_all and a==hardest:
                        certificates["distance"] = True
                    if covers_all and max(weights)==max_cap:
                        certificates["cap"] = True
                    if detail or a==easiest or b==min_cap or covers_all:
                        show(name,j,a,b,weights,columns)
            print(name,"any distance",easiest,"any cap",min_cap,"all require at least",hardest,
                  max_cap,"shared witness at each lower bound",certificates)
    print("Checked cost tables",len(cache),"hash",proof.hexdigest())


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--minutes",type=float,default=15)
    parser.add_argument("--pilot",action="store_true")
    parser.add_argument("--preview",action="store_true")
    parser.add_argument("--detail",action="store_true")
    args = parser.parse_args()
    timer = ReplayBudget(args.minutes,start=START,allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        if args.pilot:
            pilot(timer)
        else:
            columns,_ = inputs(timer,ROOT/(".work/round6/preview" if args.preview else "report"))
            solve(timer,columns,args.detail)
    print("elapsed",round(monotonic()-START,3),"longest",round(timer.max_elapsed,3),
          "peak",working_set_peak())


if __name__=="__main__":
    main()
