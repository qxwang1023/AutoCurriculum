"""Count strictly positive expected SH splits for mixtures of one shared order."""
import argparse
from collections import Counter
import csv
from fractions import Fraction as Q
from itertools import combinations
from math import comb, gcd
from pathlib import Path
from time import monotonic
import sys

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import fingerprint, hash_file, read_json
from autocurriculum.orders.analysis import MODULES
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.evidence import Series
from autocurriculum.runtime import exclusive, working_set_peak
from tools.orders_reference import ensure
from tools.orders_spread import SH, L

ORDERS = ("012","021","102","120","201","210")
NAMES = tuple(f"SH{i:02}" for i in range(1,37))
GUARD = lambda: None


def load(timer, folder):
    """Read contiguous split rows tied to the original analysis, checking both arms."""
    with timer.batch():
        ref = Series(timer,"analyze",MODULES,["SH-SC"])
        ensure(ref.closed, "analysis incomplete")
        seal = ref.read("SH-SC")["digest"]
        header = read_json(folder/"orders_index.json")
        for f in ("orders.json","orders_splits.csv"):
            ensure(hash_file(folder/f) == header["outputs"][f]["sha256"], "report identity")
        report = read_json(folder/"orders.json")
        data = report["analysis"]
        ensure(seal == header["results"] == fingerprint(data) == report["digest"], "analysis receipt")
        ensure(tuple(data["sh"]) == NAMES and data["denominator"] == 3600*L, "SH roster")
        cells = {}
        with (folder/"orders_splits.csv").open(encoding="utf-8-sig",newline="") as f:
            for pos,item in enumerate(csv.DictReader(f)):
                if not pos % 256:
                    timer.check()
                if item["panel"] != "SH" or item["scope"] != "both":
                    continue
                k = item["A"]+"-"+item["B"], item["split"], item["order"]
                a,b,n,d = (int(item[t]) for t in ("A_units","B_units","denominator","delta_units"))
                ensure(k not in cells and k[0] in SH and k[1] in NAMES and k[2] in ORDERS and
                       item["metric"] == "landing" and n == 100*L and min(a,b) >= 0 and
                       max(a,b) <= n and a-b == d, "paired inputs")
                cells[k] = (a,b,d)
        ensure(len(cells) == 4*36*6, "missing SH contrasts")
        inputs = {}
        for label in SH:
            effect = data["effects"][label]["both"]
            matrix = tuple(tuple(cells[label,name,o][2] for o in ORDERS) for name in NAMES)
            for j,(o,entry) in enumerate(zip(ORDERS,effect["rows"],strict=True)):
                by_arm = tuple(sum(cells[label,n,o][k] for n in NAMES) for k in range(3))
                col = [x[j] for x in matrix]
                ensure(entry["order"] == o and entry["split"] == col and entry["signs"] == signs(col)
                       and by_arm == (entry["a"],entry["b"],entry["delta"]), "frozen order totals")
            inputs[label] = (matrix,effect)
        return inputs


def signs(values):
    return [sum(x>0 for x in values),sum(x==0 for x in values),sum(x<0 for x in values)]


def dot(row, weights):
    return sum(x*y for x,y in zip(row,weights,strict=True))


def primitive(vector):
    g = gcd(*vector)
    return tuple(x//g for x in vector) if g else tuple(vector)


def null_ray(equations, size):
    """Integer elimination. Return an interior ray only for a one-dimensional null space."""
    ensure(len(equations) == size-1 and all(len(v) == size for v in equations), "not square on simplex")
    rows = list(equations)
    for j in range(size-1):
        pivot = next((i for i in range(j,size-1) if rows[i][j]),None)
        # For a positive null ray no deleted column can be essential to row rank.
        if pivot is None:
            return None
        rows[j],rows[pivot] = rows[pivot],rows[j]
        row = rows[j]
        for i,other in enumerate(rows):
            if i != j and other[j]:
                rows[i] = primitive(tuple(row[j]*x-other[j]*y for x,y in zip(other,row)))
    scale = 1
    coeffs = []
    for j,row in enumerate(rows):
        if row[j]*row[-1] >= 0:
            return None
        n,d = -row[-1],row[j]
        if d < 0:
            n,d = -n,-d
        scale = scale*d//gcd(scale,d)
        coeffs.append((n,d))
    answer = primitive(tuple([n*(scale//d) for n,d in coeffs]+[scale]))
    ensure(all(not dot(eq,answer) for eq in equations), "ray residual")
    return answer


def lift(w, support, n):
    out = [0]*n
    for i,value in zip(support,w,strict=True):
        out[i] = value
    return tuple(out)


def make_interior(rows, w):
    """Preserve every strict win while making every order possible."""
    if min(w)>0:
        return w
    factor = 1
    for row in rows:
        value = dot(row,w)
        if value > 0:
            factor = max(factor,1+(-sum(row))//value)
    out = primitive(tuple(factor*x+1 for x in w))
    ensure(all(dot(r,w)<=0 or dot(r,out)>0 for r in rows), "lost strict witness")
    return out


def families(rows):
    n = len(rows[0])
    ensure(1<=n<=6 and all(len(r)==n for r in rows), "order count")
    mixed = tuple(i for i,r in enumerate(rows) if min(r)<0<max(r))
    for s in range(1,n+1):
        for support in combinations(range(n),s):
            local = [tuple(row[j] for j in support) for row in rows]
            crosses = tuple(i for i,r in enumerate(local) if min(r)<0<max(r))
            # For the maximum only mixed rows need to win. Every other possible
            # strict winner is simultaneously obtained by a small interior move.
            usable = tuple(i for i in mixed if max(local[i])>0)
            yield support,local,crosses,usable


def estimate(rows):
    low = high = 0
    for support,_,crosses,usable in families(rows):
        low += comb(len(crosses),len(support)-1)
        high += comb(len(usable),len(support))
    return low,high


def extrema(rows,guard=GUARD):
    """Minimize by zero intersections and maximize by active common margins."""
    n = len(rows[0])
    worst = best = None
    counts = Counter()

    def visit(vec):
        nonlocal worst,best
        ensure(min(vec)>=0 and max(vec)>0, "invalid deployment probabilities")
        val = sum(dot(r,vec)>0 for r in rows)
        if worst is None or val < worst[0]:
            worst = val,vec
        if best is None or val > best[0]:
            best = val,vec

    visit((1,)*n)
    for support,local,crosses,usable in families(rows):
        guard()
        s = len(support)
        for kind,opts,take in (("min",crosses,s-1),("max",usable,s)):
            for ix in combinations(opts,take):
                counts[kind] += 1
                if counts[kind] % 256 == 0:
                    guard()
                if kind == "min":
                    eq = [local[i] for i in ix]
                else:
                    top = local[ix[0]]
                    eq = [tuple(u-v for u,v in zip(local[i],top)) for i in ix[1:]]
                candidate = null_ray(eq,s)
                if candidate is None:
                    continue
                if kind == "max" and dot(local[ix[0]],candidate) <= 0:
                    continue
                counts[kind+"_valid"] += 1
                full = lift(candidate,support,n)
                visit(full)
                if kind == "max":
                    visit(make_interior(rows,full))
    ensure(estimate(rows) == (counts["min"],counts["max"]), "intersection count")
    return worst,best,counts


def path(rows, j):
    """All probability breakpoints, open-interval witnesses, and persistent ties."""
    segments = [(row[0],row[j]) for row in rows]
    total = tuple(map(sum,zip(*segments)))
    locations = {Q(0),Q(1)}
    changes = {}
    constant = []
    for i,(a,b) in enumerate(segments+[total]):
        if a == b:
            if not a:
                constant.append(i)
            continue
        root = Q(a,a-b)
        if 0<=root<=1:
            locations.add(root)
            changes.setdefault(root,[]).append(i)
    knots = sorted(locations)
    witnesses = sorted([*knots,*((x+y)/2 for x,y in zip(knots,knots[1:]))])
    history = []
    for p in witnesses:
        x,y = p.denominator-p.numerator,p.numerator
        values = [x*a+y*b for a,b in segments]
        total_units = sum(values)
        ensure(total_units == x*total[0]+y*total[1], "aggregate interpolation")
        roots = [i for i,g in enumerate(values+[total_units]) if not g]
        ensure(sorted(constant+changes.get(p,[])) == roots, "missed root")
        history.append((p,signs(values),Q(total_units,p.denominator),
                        tuple(changes.get(p,[])),p in locations))
    return history,constant


def browser_ledger(inputs):
    """Ordered exact button states. The browser recomputes these independently."""
    rows = []
    for family in SH:
        for j,order in enumerate(ORDERS[1:],1):
            trace,_ = path(inputs[family][0],j)
            for p,counts,_,change,is_cut in trace:
                if is_cut and change:
                    rows.append([family,order,p.numerator,p.denominator,counts,list(change)])
    return rows


def probability(v):
    return " ".join(str(Q(x,sum(v))) for x in v)


def inspect(label,rows,effect,detail):
    outcome = []
    for j,o in enumerate(ORDERS[1:],1):
        events,flat = path(rows,j)
        zero = [p for p,_,total,_,_ in events if not total]
        if o in effect["worst"] and effect["d0"]>0:
            expected = effect["epsilon"]
            ensure(zero == ([] if expected is None else [Q(*expected)]), "registered threshold")
        wins = [r[1][0] for r in events]
        print(label,o,"endpoint counts",events[0][1],events[-1][1],"range",min(wins),max(wins),
              "mean zero",[str(x) for x in zero],"flat ties",len(flat))
        if detail:
            print("constant",*[(*NAMES,"mean")[i] for i in flat])
            for p,wl,total,which,root in events:
                print("  cut" if root else "  inside",str(p),wl,f"{float(total/(36*L)):+.9f}",
                      *[(*NAMES,"mean")[i] for i in which])
        outcome.extend(wins)
    return min(outcome),max(outcome)


def check(timer,label,rows,effect,args):
    with timer.batch():
        estimate_low,estimate_high = estimate(rows)
        shape = Counter("wins" if min(r)>0 else "never" if max(r)<=0 else
                        "sometimes" if min(r)==0 else "mixed" for r in rows)
        print(label,"rows",dict(shape),"intersections",estimate_low,estimate_high,flush=True)
        if args.size:
            return
        subset = inspect(label,rows,effect,args.detail)
        ensure(estimate_low+estimate_high < 500000, "split exact search into smaller batches")
    with timer.batch():
        worst,best,stats = extrema(rows,timer.check)
        ensure(worst[0]<=subset[0]<=subset[1]<=best[0], "missed two-order witness")
        print(label,"extremes",worst[0],best[0],"tested",dict(stats))
        for title,(count,v) in (("min",worst),("max",best)):
            values = [dot(r,v) for r in rows]
            mean = Q(sum(values),sum(v)*36*L)
            lower = Q(dot([x["interval"][0] for x in effect["rows"]],v),sum(v)*36*L)
            ensure(count==signs(values)[0] and mean>=Q(effect["minimum"],36*L)
                   and lower>=Q(effect["lower"],36*L), "aggregates")
            print(label,title,probability(v),"signs",signs(values),
                  "mean and box lower pp",f"{float(mean):+.9f}",f"{float(lower):+.9f}",flush=True)
    if args.certify:
        from tools.orders_mixture_proofs import certify
        for mode,pair in (("min",worst),("max",best)):
            with timer.batch():
                proof = certify(rows,mode,*pair,guard=timer.check)
                print(label,"confirmed",mode,proof,flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--preview",action="store_true")
    p.add_argument("--detail",action="store_true")
    p.add_argument("--certify",action="store_true")
    p.add_argument("--minutes",type=float,default=15)
    special = p.add_mutually_exclusive_group()
    special.add_argument("--size",action="store_true")
    special.add_argument("--pilot",action="store_true")
    args = p.parse_args()
    timer = ReplayBudget(args.minutes,start=START,allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        if args.pilot:
            with timer.batch():
                from tools.orders_mixture_proofs import certify
                rows = tuple(tuple(((i+1)*(2*j+1))%11-5 for j in range(6)) for i in range(8))
                low,high,stats = extrema(rows,timer.check)
                print("Timing synthetic mix",dict(stats))
                for mode,pair in (("min",low),("max",high)):
                    print(mode,certify(rows,mode,*pair,guard=timer.check))
        else:
            inputs = load(timer,ROOT/(".work/round6/preview" if args.preview else "report"))
            for label,(rows,effect) in inputs.items():
                check(timer,label,rows,effect,args)
            if not args.size:
                with timer.batch():
                    cuts = browser_ledger(inputs)
                    print("Exact cuts",len(cuts),"sha256",fingerprint(cuts))
    print("elapsed",round(monotonic()-START,3),"longest",round(timer.max_elapsed,3),
          "peak",working_set_peak())


if __name__ == "__main__":
    main()
