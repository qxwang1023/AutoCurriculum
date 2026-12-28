"""Independently check the two mechanism frames, student and coordinate influence, and sparse panels."""
import argparse
from collections import Counter, defaultdict
import csv
from decimal import Decimal
from fractions import Fraction
from functools import lru_cache
import os
from pathlib import Path
from random import Random
import sys
from time import monotonic
from urllib.parse import parse_qs, urlsplit

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import exclusive, working_set_peak
from tools.orders_reference import Archive, actions, ensure, play
from tools.retention_endpoint import ARMS, DEN, SH, SIZE, WIDTHS, Ledger, document, sparse_031, wdl

ORDERS = ("012", "021", "102", "120", "201", "210")
LANES = [actions("both","012")]+[actions(scope,o) for scope in ("empty","tie","both") for o in ORDERS[1:]]
MASKS = (1, 63, 1985, 63489)
INDIVIDUAL = SIZE//20
WEIGHTS = [INDIVIDUAL//(5*n) for n in WIDTHS]


def rows(folder, table):
    with (folder / ("retention_"+table+".csv")).open(encoding="utf8", newline="") as stream:
        yield from csv.DictReader(stream)


def signs(row):
    return [int(row[k]) for k in ("wins","ties","losses")]


def decimal(text, ratio):
    ensure(abs(Fraction(Decimal(text))-100*ratio) <= Fraction(1,2*10**12), "rounded pp")


def outcomes(miss):
    return tuple(int(not (miss & mask)) for mask in MASKS)


def early_flights(timer, archive, name, starts):
    """Requery every early position, ignoring any prefix or outcome caches."""
    seeds = archive.cfg["splits"][name]
    keys = {arm: lru_cache(maxsize=32768)(archive.keys[arm]) for arm in ARMS[:2]}
    failures = [[], []]
    for j in range(10):
        with timer.batch():
            found = set()
            for arm, seed, policy, record in archive.pair(name,j):
                if arm not in keys:
                    continue
                a = ARMS.index(arm)
                ensure((a,seed) not in found and seed == seeds[len(failures[a])//355],
                       "early member order")
                found.add((a,seed))
                for pos, state in enumerate(starts):
                    if not pos % 64:
                        timer.check()
                    bits = 0
                    for lane, order in enumerate(LANES):
                        path = play(state,policy,keys[arm],3,order)
                        bits |= int(path[3] != "soft") << lane
                    ensure(int(record[0][3*355+pos]) == 1-(bits & 1), "early landing")
                    failures[a].append(bits)
            ensure(len(found)==4, "missing early dyad")
    return failures


def verify_link(value, sign, name, seed, launches, left, right):
    parsed = urlsplit(value)
    ensure(parsed.path == "retention.html", "incorrect viewer")
    address = {k:v[0] for k,v in parse_qs(parsed.fragment,strict_parsing=True).items()}
    key = int(address["b"])-1, int(address["i"])
    pos = launches.index(key)
    ensure(address["split"] == name and int(address["seed"]) == seed and address["frame"] == "20"
           and address["scope"] == "both" and address["vs"] == "peer", "changed student link")
    losing = right if sign > 0 else left
    winner = left if sign > 0 else right
    ensure(address["arm"] == ("peer" if sign > 0 else "live") and winner[pos] & MASKS[-1] == 0,
           "wrong direction")
    lane = (0,11,12,13,14,15)[ORDERS.index(address["order"])]
    ensure(losing[pos] & (1 << lane), "case link omits the failed order")
    # Independently order the candidates by the registered tie breakers.
    eligible = [i for i,v in enumerate(losing) if v & MASKS[-1] and not (winner[i] & MASKS[-1])]
    best = min(eligible, key=lambda i: (losing[i]&1, losing[i]&MASKS[-1]==MASKS[-1], i))
    ensure(pos == best, "incorrect example ranking")


def verify_person(row, name, seed, who, buckets, vector, weights):
    arms = [v[who*355:(who+1)*355] for v in vector]
    masks = (0,11,12,13,14,15)
    left, right, _ = arms
    passes = [[not v & MASKS[-1] for v in losses] for losses in arms]
    totals = [sum(w for w,hit in zip(weights,hits,strict=True) if hit) for hits in passes]
    ensure(row["split"] == name and int(row["seed"]) == seed and int(row["slots"]) == 355
           and [int(row[a]) for a in ARMS] == totals and int(row["denominator"]) == INDIVIDUAL
           and int(row["delta"]) == totals[0]-totals[1], "individual rates")
    decimal(row["delta_pp"],Fraction(totals[0]-totals[1],INDIVIDUAL))
    for j, flag in enumerate(masks):
        difference = sum(w*(((p>>flag)&1)-((a>>flag)&1)) for w,a,p in zip(weights,left,right,strict=True))
        ensure(difference == int(row["delta_"+ORDERS[j]]), "individual marginal contrast")
    net = [x-y for x,y in zip(*passes[:2],strict=True)]
    for tag, direction in (("live_only",1),("peer_only",-1)):
        count = net.count(direction)
        ensure(int(row[tag+"_n"]) == count and bool(row[tag]) == bool(count), "student discordance")
        if count:
            verify_link(row[tag],direction,name,seed,buckets,left,right)
    return net


def permutation(rng, width):
    """Full permutations via uniform selection and swap, independently of random.sample."""
    remaining = list(range(width))
    while remaining:
        k = rng.randrange(len(remaining))
        yield remaining[k]
        remaining[k] = remaining[-1]
        remaining.pop()


def thin(timer, folder, matrix, reported):
    draws = list(rows(folder,"sparse"))
    ensure(len(draws) == 768, "sparse inventory")
    rng = Random(2612281150)
    hist = {1:[],5:[],15:[]}
    wins = {1:[],5:[],15:[]}
    for j in range(256):
        with timer.batch():
            result = {1:[],5:[],15:[]}
            for block in matrix:
                totals = [0]*15
                for b, bucket in enumerate(block):
                    for k,pos in enumerate(permutation(rng,WIDTHS[b])):
                        if k<15:
                            totals[k]+=bucket[pos]
                for n in result:
                    result[n].append(sum(totals[:n]))
            for i,(n,values) in enumerate(result.items()):
                row = draws[j*3+i]
                ensure([int(row[k]) for k in ("draw0","width","delta","denominator")]
                       == [j,n,sum(values),3600*n] and signs(row)==wdl(values), "unpaired subsampling")
                decimal(row["gap_pp"], Fraction(sum(values),3600*n))
                hist[n].append(sum(values))
                wins[n].append(wdl(values)[0])
    for row,width in zip(reported, hist, strict=True):
        ensure(row == dict(width=width,draws=256,denominator=3600*width,low=min(hist[width]),
                           high=max(hist[width]),signs=wdl(hist[width]),
                           min_wins=min(wins[width]),max_wins=max(wins[width])), "sparse summary")
    print("256 nested shared samples at each of three widths passed", flush=True)


def omit(timer, folder, states, net, frames, d):
    """Recount without each coordinate. The caller owns the short batch."""
    coordinates = defaultdict(list)
    for j, group in enumerate(states):
        for b, bucket in enumerate(group):
            for i, point in enumerate(bucket):
                coordinates[tuple(point)].append((j,b,i))
    ensure(len(coordinates) == d["omit"]["count"], "physical coordinate count")
    seen = set()
    base = {}
    for t in frames:
        timer.check()
        base[t] = [sum(Fraction(sum(bucket),100*len(bucket)) for bucket in group)
                   for group in net[t]]
    values = {t:{} for t in frames}
    for index,entry in enumerate(rows(folder,"omissions")):
        key = tuple(int(entry[k]) for k in ("height","velocity","fuel"))
        t = int(entry["steps"])
        ensure(key in coordinates and t in (6000,40000) and (key,t) not in seen,"omission key")
        seen.add((key,t))
        if t not in frames:
            continue
        if index % 128 == 0:
            timer.check()
        places = coordinates[key]
        after = base[t][:]
        removed = 0
        for j,b,i in places:
            group = net[t][j][:]
            group[b] = [value for k,value in enumerate(group[b]) if k!=i]
            removed+=net[t][j][b][i]
            after[j] = sum(Fraction(sum(bucket),100*len(bucket)) for bucket in group)
        changed = [name for name,x,y in zip(SH,base[t],after,strict=True) if wdl([x])!=wdl([y])]
        delta = sum(after)/len(after)
        ensure(len(places)==int(entry["copies"]) and len(places)*20==int(entry["slots"])
               and sorted({b+1 for _,b,_ in places}) == list(map(int,entry["buckets"].split()))
               and removed==int(entry["removed_net_slots"]) and signs(entry)==wdl(after)
               and delta==Fraction(int(entry["remaining_delta"]),int(entry["denominator"]))
               and changed==entry["changed_splits"].split(), "coordinate removal")
        decimal(entry["gap_pp"],delta)
        values[t][key]=(delta,wdl(after))
    ensure(len(seen)==2*len(coordinates),"incomplete coordinate table")
    for t, key in ((6000,"early"),(40000,"final")):
        if t not in frames:
            continue
        rank = d["omit"][key]
        gaps=[v[0] for v in values[t].values()]
        wins=[v[1][0] for v in values[t].values()]
        ensure(min(gaps)==Fraction(*rank["low"][key]["gap"]) and max(gaps)==Fraction(*rank["high"][key]["gap"])
               and (min(wins),max(wins),wdl(gaps))==(rank["min_wins"],rank["max_wins"],rank["gap_signs"]),
               "omission envelope")
        focus = d["omit"]["focus"]
        ensure(values[t][(15,1,6)]==(Fraction(*focus[key]["gap"]),focus[key]["signs"]), "focus coordinate")
    print(len(coordinates), "coordinates reweighted independently",frames,flush=True)


def verify(timer, folder, early):
    frames = (6000,40000) if early else (40000,)
    with timer.batch():
        source = Archive(ROOT,"SH")
        ledger = Ledger(ROOT)
        report = document(folder/"retention.json")
        detail = report["diagnostics"]
        ensure(report["summary"]["evidence"] == ledger.index, "mixed reports")
        people = list(rows(folder,"students"))
        ensure(len(people)==720,"student inventory")
        launch = [(b,i) for b,width in enumerate(WIDTHS) for i in range(width)]
        weight = [WEIGHTS[b] for b,_ in launch]
        matrices = {t:[] for t in frames}
        counts,mass,history,weighted = Counter(),Counter(),Counter(),Counter()
        starts = []
    for j,name in enumerate(SH):
        with timer.batch():
            positions=source.starts(name)
            starts.append(positions)
            before = [positions[b][i] for b,i in launch]
            raw={40000:sparse_031(ledger.original(name),ARMS,7100)}
        if early:
            raw[6000]=early_flights(timer,source,name,before)
        with timer.batch():
            for t in frames:
                matrices[t].append([[0]*n for n in WIDTHS])
            for who,seed in enumerate(source.cfg["splits"][name]):
                timer.check()
                net=verify_person(people[j*20+who],name,seed,who,launch,raw[40000],weight)
                for pos,(b,i) in enumerate(launch):
                    slot=who*355+pos
                    curve=[]
                    for t in frames:
                        a,p=[outcomes(arm[slot]) for arm in raw[t][:2]]
                        profile=(t,*a,*p)
                        counts[profile]+=1
                        mass[profile]+=weight[pos]
                        matrices[t][-1][b][i]+=a[-1]-p[-1]
                        curve.extend((a[-1],p[-1]))
                        if t==40000:
                            ensure(net[pos]==a[-1]-p[-1],"per-student balance")
                    history[tuple(curve)]+=1
                    weighted[tuple(curve)]+=weight[pos]
            if (j+1)%6==0:
                print("Launches through",name,"verified",frames,flush=True)
    with timer.batch():
        valid = {}
        for r in rows(folder,"mechanisms"):
            key = tuple(int(r[k]) for k in list(r)[:9])
            if key[0] in frames:
                ensure(key not in valid and int(r["denominator"])==DEN,"mechanism index")
                valid[key]=(int(r["slots"]),int(r["units"]))
        ensure(valid=={k:(v,mass[k]) for k,v in counts.items()},"012, empty, tie, joint profiles")
        if early:
            transition = {tuple(map(int,line[:4])):(line[4],line[5]) for line in detail["early_followup"]}
            ensure(transition=={k:(v,weighted[k]) for k,v in history.items()},"early and final followup")
    with timer.batch():
        omit(timer,folder,starts,matrices,frames,detail)
    thin(timer,folder,matrices[40000],detail["sparse"])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=35)
    parser.add_argument("--preview",action="store_true")
    parser.add_argument("--early",action="store_true",help="also replay every 6,000-step order")
    args=parser.parse_args()
    timer=ReplayBudget(args.minutes,start=START,allow_acceptance=True)
    with exclusive():
        timer.begin()
        folder=ROOT/(".work/round7/preview" if args.preview else "report")
        verify(timer,folder,args.early)
    print("All selected launch checks passed", "seconds",round(monotonic()-START,3),
          "max batch",round(timer.max_elapsed,3),"peak",working_set_peak())


if __name__=="__main__":
    main()
