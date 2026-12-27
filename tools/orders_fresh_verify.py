"""Independent forward checks on 23 fresh-choice SH conditions and exact split counts."""
import argparse
from base64 import b85decode
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256
from math import lcm
import os
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[var] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import canonical, hash_file, read_json
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import panels, ready, extension_series, uniform_series
from autocurriculum.orders.fresh import series_for
from autocurriculum.runtime import checkpoint, exclusive, working_set_peak
from tools.orders_reference import Archive, ensure

NAMES = [f"SH{i:02}" for i in range(1,37)]
WIDTHS = (107,89,71,53,35)
L = lcm(*WIDTHS)
MASS = 6**24
PRIMARY = ("live", "peer")
LABELS = [*(i*2000 for i in range(21)), "fuel-1", "fuel+1"]


def unpack_independent(value):
    raw = b85decode(value)
    ensure(len(raw) == 768 and len(value) == 960, "wrong serial length")
    expected = {}
    offset = 32
    for arm in PRIMARY:
        expected[arm] = []
        for _ in LABELS:
            x = int.from_bytes(raw[offset:offset+16], "big")
            score, left = divmod(x, 8192**2)
            gain, loss = divmod(left, 8192)
            ensure(0 <= score <= 100*L*MASS and gain+loss <= 7100, "counter bounds")
            expected[arm].append((score, gain, loss))
            offset += 16
    return raw[:32], expected


def propagate(start, rows, key, frame, guard):
    """Forward mass conservation. The 012 path carries a separate one-bit marker."""
    layer = {start: (MASS, 1)}
    soft = total = flagged = original = nodes = 0
    for t in range(1,25):
        future = {}
        for point, (qty, flag) in layer.items():
            nodes += 1
            if nodes % 1024 == 0:
                guard()
            h,v,f = point
            ix = key(h,v,f)
            mask = rows[ix][frame] if ix in rows else 0
            ensure(type(mask) is int and 0 <= mask < 2 << min(2,f), "invalid row")
            allowed = mask or (2 << min(2,f))-1
            share, extra = divmod(qty, allowed.bit_count())
            ensure(not extra and share > 0, "bad mass")
            while allowed:
                bit = allowed & -allowed
                allowed -= bit
                thrust = bit.bit_length()-1
                speed = v+thrust-1
                height = h+speed
                if height <= 0 or height > 40 or t == 24:
                    total += share
                    flagged += flag
                    if height <= 0 and speed >= -1:
                        original += flag
                        soft += share
                else:
                    q = (height,speed,f-thrust)
                    c,b = future.get(q,(0,0))
                    future[q] = (c+share,b+flag)
                # Only the lowest eligible action keeps the 012 tag.
                flag = 0
        layer = future
        if not layer:
            break
    ensure(total == MASS and flagged == 1 and original in (0,1) and not layer, "mass/012 coverage")
    return soft, original, nodes


def verify(timer, archive, name, stored, pilot, empty):
    begin = monotonic()
    with timer.batch():
        starts = [tuple(q) for q in archive.starts(name)]
        ensure(tuple(map(len,starts)) == WIDTHS, "launch roster")
        base = [(L//len(pool), tuple(s)) for pool in starts for s in pool]
        grids = [base]*21+[
            [(w,(h,v,max(0,min(24,f+offset)))) for w,(h,v,f) in base] for offset in (-1,1)]
        seeded = {k:[] for k in PRIMARY}
        aggregate = {k:[[0,0,0] for _ in LABELS] for k in PRIMARY}
        proof = sha256()
    count = Counter()
    for g in range(1 if pilot else 10):
        with timer.batch():
            for arm, seed, rows, obs in archive.pair(name,g):
                if arm not in PRIMARY:
                    continue
                timer.check()
                seeded[arm].append(seed)
                proof.update(canonical([name,arm,seed]))
                ensure(all(len(entry)==21 and entry[0]==0 for entry in rows.values()), "initial choices")
                key = archive.keys[arm]
                ensure(len(obs[0]) == 21*355, "missing archived rows")
                for i, grid in enumerate(grids):
                    timer.check()
                    for j,(weight,s) in enumerate(grid):
                        if not j%128:
                            timer.check()
                        if i or s not in empty:
                            p,ok,nodes = propagate(s,rows,key,min(i,20),timer.check)
                            count["nodes"] += nodes
                            if not i:
                                empty[s] = p,ok
                        else:
                            p,ok = empty[s]
                            count["initial_reuse"] += 1
                        count["positions"] += 1
                        if i<=20:
                            ensure(str(ok) == obs[0][355*i+j], "old flag mismatch")
                            count["flags"] += 1
                        aggregate[arm][i][0] += weight*p
                        aggregate[arm][i][1] += int(not ok and p>0)
                        aggregate[arm][i][2] += int(ok and p<MASS)
                        proof.update(p.to_bytes(8,"big")+bytes([ok]))
    with timer.batch():
        for arm in PRIMARY:
            ensure(seeded[arm] == archive.cfg["splits"][name][:(2 if pilot else 20)], "paired order")
        if not pilot:
            digest, targets = unpack_independent(stored)
            ensure(proof.digest() == digest, "individual probability or 012 receipt")
            for arm, values in targets.items():
                ensure(list(map(tuple, aggregate[arm])) == values, "score or support mismatch")
    print("timing only" if pilot else "verified",name,dict(count),"s",round(monotonic()-begin,3),flush=True)
    return count


def signs(v):
    return [sum(x > 0 for x in v), sum(x == 0 for x in v), sum(x < 0 for x in v)]


def joint(s, i):
    """Read five bucket counts in an independent, rational representation."""
    rows = (s["curves"] if i < 21 else s["shift"])
    gaps = []
    for j in range(6):
        value = Q()
        for a, mult in (("live",1),("peer",-1)):
            buckets = rows[a][i if i<21 else i-21]
            for hits, n in zip(buckets,WIDTHS,strict=True):
                value += Q(mult*hits[j], n*100)
        gaps.append(value)
    return gaps[0], sum(gaps)/6


def panel_table(timer, inputs, series, folder):
    """Independently derive all columns including proportions and trapezoidal weights."""
    with timer.batch():
        header = read_json(folder/"orders_index.json")
        source = folder/"orders.json"
        ensure(header["outputs"][source.name]["sha256"] == hash_file(source), "viewer evidence")
        body = read_json(source)
        ensure(header["seals"]["fresh"] == body["seals"]["fresh"] ==
               read_json(series.index)["science"], "fresh viewer binding")
        summary = body["fresh_history"]
        ensure(summary["panel"] == "SH" and summary["contrast"] == "live-peer" and
               summary["post_hoc"] and summary["positions"] == 255600, "supplementary scope")
        records = {k:unpack_independent(v)[1] for k,v in series.all()}
        extension = extension_series(timer,inputs)
        ready(extension)
        historical = dict(extension.all())
        uniform = uniform_series(timer,inputs)
        ready(uniform)
        for name, item in records.items():
            endpoint = uniform.read(name)["arms"]
            ensure(all(item[k][20][0] == endpoint[k]["scores"][0] for k in PRIMARY),
                   "primary stochastic parity")
        ensure(len(records) == 36, "incomplete fresh series")
    areas = {label:[Q()]*36 for label in ("base","whole","fresh")}
    for i, (x,row) in enumerate(zip(LABELS,summary["rows"],strict=True)):
        with timer.batch():
            ensure(row["label"] == x, "label")
            for arm in PRIMARY:
                totals = [sum(y) for y in zip(*(records[name][arm][i] for name in NAMES))]
                ensure(Q(row[arm]["fresh"]) == Q(totals[0],3600*L*MASS), "arm rate")
                ensure(totals[1:] == [row[arm]["recoverable"],row[arm]["vulnerable"]],
                       "probabilistic support")
            gaps = {"fresh":[Q(records[n]["live"][i][0]-records[n]["peer"][i][0],100*L*MASS)
                             for n in NAMES]}
            old = [joint(historical[n], i) for n in NAMES]
            gaps["base"],gaps["whole"] = zip(*old)
            for method,col in gaps.items():
                ensure(Q(row[method]) == sum(col)/36 and signs(col) == row[method+"_signs"],
                       "split-averaged difference")
                if i<21:
                    weight = Q(1,40) if i in (0,20) else Q(1,20)
                    areas[method] = [prev+weight*value for prev,value in zip(areas[method],col)]
            print(x,"pp 012, whole, fresh",*(f"{100*float(Q(row[m])):+.9f}" for m in areas),
                  "signs",row["fresh_signs"],"recoverable/vulnerable",
                  *([row[a]["recoverable"],row[a]["vulnerable"]] for a in PRIMARY))
    with timer.batch():
        for method, values in areas.items():
            ensure(Q(summary["area"][method]) == sum(values)/36 and
                   summary["area"][method+"_signs"] == signs(values), "integrated gap")
            print("area",method,"pp",f"{100*float(sum(values)/36):+.9f}",signs(values))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--minutes", type=float, default=120)
    p.add_argument("--first", choices=NAMES, default=NAMES[0])
    p.add_argument("--last", choices=NAMES, default=NAMES[-1])
    p.add_argument("--preview", action="store_true")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--pilot", action="store_true")
    group.add_argument("--table", action="store_true")
    args = p.parse_args()
    names = ["SH01"] if args.pilot else NAMES[NAMES.index(args.first):NAMES.index(args.last)+1]
    if not names or (args.table and names!=NAMES):
        p.error("inconsistent scope")
    timer = ReplayBudget(args.minutes,start=START,allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        inputs = panels(timer)
        with timer.batch():
            stage = series_for(timer,inputs["SH"])
            ready(stage)
            archive = Archive(ROOT,"SH")
        if args.table:
            panel_table(timer,inputs,stage,ROOT/(".work/round6/preview" if args.preview else "report"))
        else:
            counts, empty = Counter(), {}
            for name in names:
                with timer.batch():
                    value = stage.read(name) if not args.pilot else None
                counts.update(verify(timer,archive,name,value,args.pilot,empty))
                if not args.pilot:
                    pos = NAMES.index(name)+1
                    command = "python tools/orders_fresh_verify.py --minutes 120 --first "+NAMES[min(pos,35)]
                    with timer.batch():
                        checkpoint(ROOT,command,"1148","forward SH fresh history "+name,pos,len(NAMES))
            if names == NAMES:
                ensure(counts["positions"] == 11757600 and counts["flags"] == 10735200,
                       "incomplete secondary validation")
            print("Coverage",dict(counts))
    print("elapsed",round(monotonic()-START,3),"longest",round(timer.max_elapsed,3),
          "peak",working_set_peak())


if __name__ == "__main__":
    main()
