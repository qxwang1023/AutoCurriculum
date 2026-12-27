"""Post hoc checks of simultaneous resampling, changed orders and split counts."""
import argparse
from array import array
from collections import Counter
import csv
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from random import Random
from struct import Struct
import sys
from time import monotonic

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import fingerprint, read_json
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import exclusive, working_set_peak
from tools.orders_mixtures import load, NAMES, ORDERS
from tools.orders_reference import ensure
from tools.orders_win_counts import allocations, recurrence, size

FAMILIES = ("live-peer", "joint-live")
REPEATS = 64000
SEED = 2612271148
QUANTILES = (266, 63733)
THRESHOLD = 27
WIDTH = 36
RAW = Struct(">6q")


def inputs(timer, folder):
    contrasts = load(timer, folder)
    with timer.batch():
        report = read_json(folder/"orders.json")
        base = report["analysis"]
        ensure(report["digest"] == fingerprint(base), "changed analysis")
        spec = base["bootstrap"]
        ensure(spec["seed"] == SEED and spec["draws"] == REPEATS and spec["size"] == WIDTH and
               tuple(spec["simultaneous"]) == QUANTILES and spec["positive_splits"] == THRESHOLD,
               "unregistered draws or gate")
        index = {}
        with (folder/"orders_splits.csv").open(encoding="utf-8-sig", newline="") as stream:
            for i,item in enumerate(csv.DictReader(stream)):
                if i%256 == 0:
                    timer.check()
                label = item["A"]+"-"+item["B"]
                if item["panel"] != "SH" or label not in FAMILIES:
                    continue
                k = label,item["split"],item["scope"],item["order"]
                value = int(item["delta_units"])
                ensure(k not in index and value==int(item["A_units"])-int(item["B_units"])
                       and WIDTH*int(item["denominator"])==base["denominator"], "scope integrity")
                index[k] = value
        ensure(len(index)==len(FAMILIES)*WIDTH*3*6, "scope coverage")
        data = {}
        for name in FAMILIES:
            full, both = contrasts[name]
            ensure(len(both["worst"])==1, "include all minimizing orders")
            at = ORDERS.index(both["worst"][0])
            rows = []
            for partition, vector in zip(NAMES,full,strict=True):
                choices = [index[name,partition,s,ORDERS[at]] for s in ("empty","tie","both")]
                ensure(vector[at]==choices[2] and
                       all(index[name,partition,s,"012"]==vector[0] for s in ("empty","tie","both")),
                       "baseline mismatch")
                rows.append(parts(vector[0],*choices))
            totals = list(map(sum,zip(*rows,strict=True)))
            ensure(totals[2] == both["rows"][at]["interaction"] and
                   sum(totals) == both["minimum"]-both["d0"], "change integrity")
            data[name] = full, both, rows, at
        return data, spec["index_sha256"], base["denominator"]


def parts(baseline, empty, tie, both):
    return empty-baseline, tie-baseline, both-empty-tie+baseline


def sign(x):
    return "+" if x>0 else "-" if x<0 else "0"


def signed(values):
    return "".join(map(sign,values))


def minimum_set(values):
    low = min(values)
    return tuple(j for j, x in enumerate(values) if x==low)


def leaders(changes):
    """List every driver with the largest magnitude, including zero ties."""
    maximum = max(map(abs,changes))
    total = sign(sum(changes))
    return tuple((label, sign(x), total) for label,x in zip(("E","T","I"),changes,strict=True)
                 if abs(x)==maximum)


def masks(full):
    return [tuple(int(x>0) for x in row) for row in full]


def counts(draws):
    by_order = tuple(map(sum, zip(*draws,strict=True)))
    return min(by_order), sum(all(row) for row in draws)


def empirical(generator, amount, check):
    signature = sha256()
    rows = []
    for j in range(amount):
        if j%256==0:
            check()
        row = bytes(int(generator.random()*WIDTH) for _ in range(WIDTH))
        rows.append(row)
        signature.update(row)
    return rows, signature.hexdigest()


def resample(data, samples, guard):
    full,both,components,at = data
    columns = tuple(zip(*full,strict=True))
    terms = tuple(zip(*components,strict=True))
    positives = masks(full)
    arms = [array("q") for _ in ORDERS]
    shifts = [array("q") for _ in ORDERS]
    identities = sha256()
    drivers,who,shapes,scores = (Counter() for _ in range(4))
    for i,draw in enumerate(samples):
        if i%256==0:
            guard()
        values = tuple(sum(map(col.__getitem__,draw)) for col in columns)
        identities.update(RAW.pack(*values))
        first = values[0]
        for j,x in enumerate(values):
            arms[j].append(x)
            shifts[j].append(x-first)
        who[minimum_set(values)] += 1
        shapes[signed(values)] += 1
        changes = tuple(sum(map(col.__getitem__,draw)) for col in terms)
        ensure(sum(changes)==values[at]-first, "nonadditive change")
        drivers[leaders(changes)] += 1
        scores[counts([positives[idx] for idx in draw])] += 1
    ensure(len(samples)==REPEATS and identities.hexdigest()==both["joint"], "joint digest")
    for j,c in enumerate(arms):
        values = sorted(c)
        ensure(both["rows"][j]["interval"]==[values[k] for k in QUANTILES], "registered interval")
    ensure(all(sum(freq.values())==REPEATS for freq in (drivers,who,shapes,scores)), "missing rows")
    return shifts,who,shapes,drivers,scores


def summarize(name, result, den):
    shifts,who,shapes,drivers,scores = result
    for order,delta in zip(ORDERS,shifts,strict=True):
        arr = sorted(delta)
        totals = Counter(map(sign,arr))
        print(name,order,"movement quantiles pp",*[f"{100*arr[k]/den:+.9f}" for k in QUANTILES],
              "+0-",*[totals[s] for s in "+0-"])
    for positions,freq in sorted(who.items()):
        print(name,"minimizers",",".join(ORDERS[j] for j in positions),freq)
    print(name,"all six strictly positive",shapes["++++++"],"negative minimum",
          sum(v for k,v in shapes.items() if "-" in k),"zero minimum",
          sum(v for k,v in shapes.items() if "-" not in k and "0" in k))
    for pattern,n in sorted(shapes.items()):
        print(name,"signs",pattern,n)
    for key,freq in sorted(drivers.items()):
        print(name,"largest components",",".join("".join(v) for v in key),freq)
    print(name,"driver agreement including ties",
          sum(n for key,n in drivers.items() if any(a==b and a!="0" for _,a,b in key)))
    return scores


def histogram(prefix, pairs, detail=False):
    total = sum(pairs.values())
    least,excess = Counter(),Counter()
    for (k,c),mass in pairs.items():
        least[k] += mass
        excess[k-c] += mass
    def emit(topic,value):
        print(prefix,topic,value,"/",total,"rate",f"{float(Fraction(value,total)):.12f}")
    emit("min at least 27",sum(v for k,v in least.items() if k>=THRESHOLD))
    emit("common at least 27",sum(v for (_,c),v in pairs.items() if c>=THRESHOLD))
    emit("min exactly 27",least[THRESHOLD])
    emit("min equals common",excess[0])
    print(prefix,"min count mean",float(Fraction(sum(k*v for k,v in least.items()),total)))
    if detail:
        for k,v in sorted(least.items()):
            emit("min "+str(k),v)
        for k,v in sorted(excess.items()):
            emit("min minus common "+str(k),v)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--preview",action="store_true")
    p.add_argument("--minutes",type=float,default=15)
    p.add_argument("--detail",action="store_true")
    opt = p.add_mutually_exclusive_group()
    opt.add_argument("--pilot",action="store_true")
    opt.add_argument("--size",action="store_true")
    args = p.parse_args()
    timer = ReplayBudget(args.minutes,start=START,allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        if args.pilot:
            # Synthetic two-dimensional and sparse four-mask cases, before any enrollment scan.
            rows = [(1,)*6]*6+[(0,)*6]*2+[(1,0,1,0,1,0),(0,1,0,1,0,1),
                                           (1,1,1,0,0,0),(0,0,1,1,1,0)]
        else:
            all_data, signature, den = inputs(timer, ROOT/(".work/round6/preview" if args.preview else "report"))
            rows = masks(all_data[FAMILIES[0]][0])
        with timer.batch():
            bounds = size(rows)
            print("Synthetic" if args.pilot else "Actual",bounds,flush=True)
            ensure(bounds["allocations"]<=1_000_000 and bounds["max_layer"]<=12000,
                   "split conditional counting into smaller batches")
        if not args.size:
            with timer.batch():
                answer = allocations(rows,timer.check)
            with timer.batch():
                check = recurrence(rows,timer.check)
                ensure(answer==check, "exact laws disagree")
                print("Both counts agree",len(answer[0]),"joint values",flush=True)
            if not args.pilot:
                with timer.batch():
                    draws, actual = empirical(Random(SEED),REPEATS,timer.check)
                    ensure(signature==actual, "wrong bootstrap rows")
                empirical_counts = {}
                for name in FAMILIES:
                    with timer.batch():
                        result = resample(all_data[name],draws,timer.check)
                        empirical_counts[name] = summarize(name,result,den)
                with timer.batch():
                    observed = empirical_counts[FAMILIES[0]]
                    ensure(observed.keys() <= answer[0].keys(), "draw outside exact distribution")
                    print("Joint row and draw identities agree",actual)
                    histogram("MC",observed,args.detail)
                    histogram("Exact",answer[0],args.detail)
    print("elapsed",round(monotonic()-START,3),"longest",round(timer.max_elapsed,3),
          "peak",working_set_peak())


if __name__=="__main__":
    main()
