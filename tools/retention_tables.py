"""Audit derived 032 tables directly against binary counts and a signed 031 report."""
import argparse
from collections import Counter
from itertools import combinations
from fractions import Fraction
import os
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import exclusive, working_set_peak
from tools.orders_reference import ensure
from tools.retention_endpoint import (ARMS, DEN, SC, SH, SIZE, WIDTHS, Ledger, cells, digest, document,
                                      signed, units, wdl)
from tools.retention_launches import ORDERS, decimal, rows, signs

FIELDS = ("live", "peer", "clock", "live_S", "peer_S", "clock_S",
          "live_peer", "live_peer_S", "live_clock", "live_clock_S")
SLOTS = 720*355
TICKS = list(range(0,40001,2000))


def equal(left,right,label):
    if left != right:
        raise ValueError(f"{label} differs: {str(left)[:250]} vs {str(right)[:250]}")


def read_table(folder,key,labels):
    out = {}
    for row in rows(folder,key):
        index = tuple(row[x] for x in labels)
        ensure(index not in out and None not in row and None not in row.values(), "duplicate or malformed "+key)
        out[index] = row
    return out


def panel(raw, bucket, t):
    """Work at the unweighted count scale until one column is complete."""
    if bucket >= 0:
        return [raw[t*50+bucket*10+k] for k in range(10)]
    return [units(raw[t*50+k:t*50+50:10]) for k in range(10)]


def curves(timer, folder, q, detail, blocks):
    with timer.batch():
        columns = read_table(folder,"curves",("scope","steps","metric","B"))
        splits = read_table(folder,"splits",("split","steps"))
        ensure(len(columns) == 6*22*4 and len(splits) == 36*21, "curve coverage")
        ensure(q["split_fields"] == list(FIELDS), "binary field order")
    for b in range(-1,5):
        with timer.batch():
            level = "SH" if b<0 else "B"+str(b+1)
            block = q if b<0 else detail["bucket_series"][b]
            n = DEN if b<0 else WIDTHS[b]*720
            vectors = []
            for j,name in enumerate(SH):
                timer.check()
                series = [panel(blocks[name],b,t) for t in range(21)]
                if b<0:
                    equal(q["splits"][name],series,"per-split series")
                    for t, point in enumerate(series):
                        r = splits[name,str(TICKS[t])]
                        equal([int(r[k]) for k in FIELDS],point,"split vector")
                        equal(int(r["denominator"]),SIZE,"split normalization")
                        ensure(point[0]-point[1]==int(r["J_delta"]) and
                               point[3]-point[4]==int(r["S_delta"]), "split difference")
                        decimal(r["J_delta_pp"],Fraction(point[0]-point[1],SIZE))
                        if t==20:
                            omit = detail["empirical"]["leave_one_split"][j]
                            for field in ("wins","ties","losses"):
                                equal(int(r["omit_"+field]),omit["signs"][("wins","ties","losses").index(field)],
                                      "omitted sign")
                            equal([int(r["omit_delta"]),int(r["omit_denominator"])],
                                  [omit["units"],omit["denominator"]],"omitted mean")
                # Sum trapezoid numerators by adjacent pairs, not by multiplying endpoints.
                area = [sum(x+y for x,y in zip(v,v[1:])) for v in zip(*series,strict=True)]
                vectors.append(series+[area])
            for t in range(22):
                json_point = block["areas"] if t==21 else block["curves"][t]
                denominator = n*(40 if t==21 else 1)
                points = [group[t] for group in vectors]
                for a,c,k,metric,comparison in ((0,1,6,"J","peer"),(3,4,7,"S","peer"),
                                                 (0,2,8,"J","clock"),(3,5,9,"S","clock")):
                    field = ("clock_" if comparison=="clock" else "")+metric
                    pairs = [v[a]-v[c] for v in points]
                    u,v,both = (sum(item[idx] for item in points) for idx in (a,c,k))
                    expected = dict(a=u,b=v,both=both,a_only=u-both,b_only=v-both,
                                    neither=denominator-u-v+both,delta=u-v,denominator=denominator,
                                    split=pairs,signs=wdl(pairs))
                    equal(json_point[field],expected,"curve joint distribution")
                    key = (level,"" if t==21 else str(TICKS[t]),metric+("_area" if t==21 else ""),comparison)
                    row = columns[key]
                    ensure(row["A"]=="live" and row["B"]==comparison,"comparator")
                    for label, value in expected.items():
                        if isinstance(value,int):
                            equal(int(row[label]),value,"curve table "+label)
                    decimal(row["delta_pp"],Fraction(u-v,denominator))
                    equal(signs(row),wdl(pairs),"curve signs")
                    primary = b<0 and field=="J" and t==20
                    coverage = b<0 and field=="S" and t==21
                    equal(row["inference"],"primary" if primary else "exploratory","primary scope")
                    if primary or coverage:
                        equal([int(row[x]) for x in ("interval_low","interval_high")],
                              q["bootstrap"]["endpoint" if primary else "area_S"],"interval")
                    else:
                        ensure(not row["interval_low"] and not row["interval_high"],"unregistered interval")
    print("528 curve and 756 split rows, original bucket totals, normalized areas and signs OK",flush=True)


def margins(timer, folder, q, old):
    with timer.batch():
        values = read_table(folder,"margins",("steps","order"))
        ensure(len(values)==126,"missing margin")
        base = old["secondary"]["curves"]
        terminal = old["analysis"]["effects"]["live-peer"]["both"]["rows"]
        for t,step in enumerate(TICKS):
            triple = [[base[a][i][t] for i in range(6)] for a in ARMS]
            minima = list(map(min,triple))
            joint = q["curves"][t]["J"]
            diff = [a-b for a,b in zip(*triple[:2],strict=True)]
            for i,order in enumerate(ORDERS):
                row=values[str(step),order]
                expect = [v[i] for v in triple]
                equal([int(row[k]) for k in ARMS],expect,"031 rates")
                equal([int(row["min_"+k]) for k in ARMS],minima,"031 arm minimum")
                equal([int(row[k]) for k in ("gap","denominator","difference_of_minima","minimum_difference")],
                      [diff[i],DEN,minima[0]-minima[1],min(diff)],"order comparison")
                equal([int(row[k]) for k in ("J_live","J_peer","J_delta","extra_live","extra_peer")],
                      [joint["a"],joint["b"],joint["delta"],expect[0]-joint["a"],expect[1]-joint["b"]],
                      "intersection and extras")
                ensure(min(int(row["extra_live"]),int(row["extra_peer"]))>=0,"arm upper bound")
                decimal(row["gap_pp"],Fraction(diff[i],DEN))
                if t==20:
                    equal([int(row[x]) for x in ("simultaneous_low_031","simultaneous_high_031")],
                          terminal[i]["interval"],"original simultaneous interval")
                    equal(signs(row),terminal[i]["signs"],"original signs")
        print("All 126 order columns and six simultaneous intervals match 031",flush=True)


def brute(patterns):
    patterns = [{o for j,o in enumerate(ORDERS) if mask & (1<<j)} for mask in patterns if mask!=63]
    for k in range(1,7):
        valid = [choice for choice in combinations(ORDERS,k)
                 if not any(set(choice)<=pattern for pattern in patterns)]
        if valid:
            return sorted(sum(1<<ORDERS.index(order) for order in sets) for sets in valid)
    raise ValueError("all six must work")


def subsets(timer, folder, q, d):
    with timer.batch():
        data = read_table(folder,"subsets",("arm","scope","metric","steps"))
        details = d["subsets"]
        ensure(len(data)==len(details["rows"])==302, "order set coverage")
        mapping = {}
        for info in details["rows"]:
            timer.check()
            arm,scope,metric,t = info["arm"],info["scope"],info["metric"],info["steps"]
            row = data[arm,scope,metric,str(t)]
            mapping[arm,scope,metric,t] = info
            n,den = (SLOTS,DEN) if arm in ARMS else (96,96)
            hist = {word:(slots,mass) for word,slots,mass in info["hist"]}
            equal(sum(v[0] for v in hist.values()),n,"set inventory")
            equal(sum(v[1] for v in hist.values()),den,"set weights")
            joint = hist.get(63,(0,0))
            equal(tuple(info["joint"]),joint,"six successes")
            equal([int(row[x]) for x in ("slots","denominator","joint_n","joint_units")],
                  [n,den,*joint],"set table")
            extras=[]
            for i,order in enumerate(ORDERS):
                hits=[sum(m[j] for k,m in hist.items() if k>>i&1)-joint[j] for j in (0,1)]
                equal([int(row["extra_"+order+post]) for post in ("_n","_units")],hits,"single-order extras")
                extras.append(hits)
            equal(extras,info["extra"],"extra counts")
            minimal=brute(hist)
            equal(info["smallest"],minimal,"minimal subset")
            equal(int(row["size"]),minimal[0].bit_count(),"shortcut width")
            printed=sorted(sum(1<<ORDERS.index(v) for v in item.split())
                           for item in row["smallest_order_sets"].split(" | "))
            equal(printed,minimal,"printed subsets")
            ensure(bool(extras[-1][0])==bool(row["first_210_exception"]),"exception existence")
            if scope=="both":
                if arm in ARMS:
                    r=q["curves"][t//2000][("clock_" if arm=="clock" else "")+metric]
                    expected=r["a" if arm=="live" else "b"]
                else:
                    expected=q["sc"]["curves"][t//2000][arm+("_S" if metric=="S" else "")]
                equal(joint[1],expected,"set consistency")
        for entry in details["common"]:
            tag = entry["panel"]
            selected = tag.removesuffix("_end")
            ticks = [40000] if tag.endswith("_end") else TICKS
            if selected.startswith("SH_pair_"):
                ticks = [int(selected.rsplit("_",1)[-1])]
                selected = "SH_pair"
            arms = {"SH_all":ARMS,"SH_pair":ARMS[:2],"SC_all":("live_14","live_15","joint_14","joint_15")}.get(
                selected,(selected,))
            cols = [mapping[a,entry["scope"],entry["metric"],t] for a in arms for t in ticks]
            pats = {p for z in cols for p,n,m in z["hist"] if 0<p<63}
            equal(entry["partial"],sorted(pats),"observed partial patterns")
            equal(entry["smallest"],brute(pats),"panel shortcut")
            equal(entry["extra_210"],sum(r["extra"][5][0] for r in cols),"210 exceptions")
        print("302 observed pattern tables and common subsets verified by enumeration",flush=True)


def times(timer,folder,q,d,raw):
    with timer.batch():
        event = read_table(folder,"events",("arm","event"))
        history = read_table(folder,"attainment",("arm","event","steps"))
        pairs = read_table(folder,"onsets",("event","live_steps","peer_steps"))
        ensure(len(event)==24 and len(history)==330,"missing event rows")
        for a,arm in enumerate(ARMS):
            for j,k in enumerate(("ever","lost","recovered","lost_again")):
                totals = [sum(raw[name][1050+20*a+4*b+j] for name in SH) for b in range(5)]
                equal(totals,q["events"][arm][k]["by_bucket"],"event by bucket")
            for key,result in q["events"][arm].items():
                row = event[arm,key]
                buckets = [int(row["B"+str(j)]) for j in range(1,6)]
                equal(buckets,result["by_bucket"],"events table")
                equal([int(row[k]) for k in ("slots","units","denominator")],
                      [sum(buckets),units(buckets),DEN],"event totals")
            for name, hist in d["attainment"][arm].items():
                equal([sum(x) for x in zip(*hist,strict=True)],[SLOTS,DEN],"event coverage")
                for t,line in enumerate(hist):
                    r=history[arm,name,str(TICKS[t]) if t<21 else ""]
                    equal([int(r[k]) for k in ("slots","units","denominator","no_event")],
                          [*line,DEN,int(t==21)],"time table")
            hist=d["attainment"][arm]
            for t in range(21):
                e=sum(i[1] for i in hist["first"][:t+1])
                s=sum(i[1] for i in hist["durable"][:t+1])
                j=q["curves"][t]["clock_J" if a==2 else "J"]["a" if a==0 else "b"]
                equal([DEN-e,e-j,j-s,s],d["timing"]["arms"][arm][t],"loss partition")
        ensure(len(pairs)==len(d["paired_onset"]),"missing onsets")
        by_arm=Counter()
        for kind,i,j,count,mass in d["paired_onset"]:
            key=(kind,str(TICKS[i]) if i<21 else "",str(TICKS[j]) if j<21 else "")
            equal([int(pairs[key][f]) for f in ("slots","units","denominator")],[count,mass,DEN],"onsets")
            for arm,t in zip(ARMS[:2],(i,j),strict=True):
                by_arm[arm,kind,t,0]+=count
                by_arm[arm,kind,t,1]+=mass
        for a in ARMS[:2]:
            for kind in ("first","durable"):
                for t,obs in enumerate(d["attainment"][a][kind]):
                    equal([by_arm[a,kind,t,i] for i in (0,1)],obs,"joint times")
        for name,vals in d["timing"]["contrasts"].items():
            for t,amounts in enumerate(vals["curves"]):
                left,right=(d["timing"]["arms"][a][t] for a in ("live",name))
                equal([right[k]-left[k] for k in range(3)],amounts[:3],"signed terms")
                equal(sum(amounts[:3]),amounts[3],"coverage parts")
            for label,span in (("early",slice(None,4)),("late",slice(3,None)),("full",slice(None))):
                total=[2*sum(c)-c[0]-c[-1] for c in zip(*vals["curves"][span],strict=True)]
                equal(total,vals[label],"normalized area")
        transition=list(rows(folder,"transitions"))
        equal([list(map(int,r.values())) for r in transition],
              [[*line,DEN] for line in d["early_followup"]],"early followup")
        print("All attainment, pair, event, transition and loss partitions passed",flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--preview",action="store_true")
    p.add_argument("--minutes",type=float,default=15)
    args=p.parse_args()
    folder=ROOT/(".work/round7/preview" if args.preview else "report")
    timer=ReplayBudget(args.minutes,start=START,allow_acceptance=True)
    with exclusive():
        timer.begin()
        with timer.batch():
            ledger=Ledger(ROOT)
            doc=document(folder/"retention.json")
            for key in ("summary","diagnostics"):
                equal(digest(doc[key]),doc["digests"][key],"digest "+key)
            q,d=doc["summary"],doc["diagnostics"]
            equal(q["evidence"],ledger.index,"evidence inventory")
            old=ROOT/"report/orders.json"
            signed(old,ledger.old["outputs"]["report/orders.json"])
            original=document(old)
            blocks={name:cells(ledger.block(name)[1]) for name in SH}
            pressure=[ledger.block(name)[1] for name in SC]
            sc=list(rows(folder,"sc"))
            ensure(len(sc)==21,"SC length")
            for t,r in enumerate(sc):
                hits=[sum(data[12*t+k] for data in pressure) for k in range(12)]
                equal(list(map(int,r.values())),[TICKS[t],*hits,96],"SC fields")
                equal([q["sc"]["curves"][t][k] for k in list(r)[1:-1]],hits,"SC matrix")
        curves(timer,folder,q,d,blocks)
        margins(timer,folder,q,original)
        times(timer,folder,q,d,blocks)
        subsets(timer,folder,q,d)
    print("Derived tables passed", "elapsed",round(monotonic()-START,3),
          "longest",round(timer.max_elapsed,3),"peak",working_set_peak())


if __name__=="__main__":
    main()
