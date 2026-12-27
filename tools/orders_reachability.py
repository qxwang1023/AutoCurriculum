"""Bottom-up verification of all legal continuations from the actual launches.

States retain exact fuel and remaining time. No policy, value or teacher enters
the physical enumeration. Read rendered examples only after this pass.
"""
import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction as Q
from hashlib import sha256
import os
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import hash_file, read_json
from autocurriculum.multi.failure import feasible_thrusts
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.inputs import registration
from autocurriculum.pools import minimum_fuel
from autocurriculum.runtime import exclusive, working_set_peak
from autocurriculum.world import legal, step
from tools.orders_reference import checked, ensure


def successors(state, remaining):
    """Direct integer transitions without relying on the project's environment."""
    h, v, f = state
    for a in range(3):
        if a > f:
            continue
        w = v-1+a
        y = h+w
        if y < 1:
            end = "soft" if w >= -1 else "crash"
            if end == "soft":
                ensure(y == 0 and w == -1 and h == 1, "integer landing invariant")
        elif y > 40:
            end = "escape"
        elif remaining <= 1:
            end = "timeout"
        else:
            end = ""
        yield a, (max(y,0), w, f-a), end


def launch_sets(clock, pilot):
    """Take the original SH and shifted slots with their multiplicities and both SC starts."""
    with clock.batch():
        plan = registration(ROOT)
        roster = checked(ROOT/"runs/1100/manifest.json", plan["enrollment"])["splits"]
    groups = defaultdict(Counter)
    for panel in ("SC","SH"):
        with clock.batch():
            label = plan["panels"][panel]
            splits = checked(ROOT/"runs"/label["run"]/"config.json", label["config"])["splits"]
            names = list(splits)[:1] if pilot else list(splits)
            for name in names:
                clock.check()
                data = roster[name]
                pools = checked(ROOT/"runs/1100"/name/"sealed.json.gz", data["archives"]["sealed"])
                ensure([len(x) for x in pools] == [107,89,71,53,35], "bucket widths")
                if panel == "SC":
                    for first in ([14,-4,8],[15,-4,8]):
                        ensure(first in pools[-1],"missing SC launch")
                        groups[panel][tuple(first)] += 1
                    continue
                for bucket in pools:
                    for h,v,f in bucket:
                        groups[panel][h,v,f] += 1
                        groups["lower"][h,v,max(0,f-1)] += 1
                        groups["higher"][h,v,min(24,f+1)] += 1
    return groups


def reachable(clock, initial):
    """A physical over-approximation of any action history on the included launches."""
    layers = {24:set(initial)}
    edges = Counter()
    for left in range(24,0,-1):
        with clock.batch():
            following = set()
            for i,state in enumerate(layers[left]):
                if i%512 == 0:
                    clock.check()
                ensure(-32 <= state[1] <= 31, "state outside policy key range")
                allowed = []
                for a, nxt, end in successors(state,left):
                    allowed.append(a)
                    reported = step(state,a,left)
                    expected = 1 if end == "soft" else -1 if end else 0
                    ensure(reported == (nxt,expected,end), "transition mismatch")
                    edges[end or "live"] += 1
                    if not end:
                        following.add(nxt)
                ensure(tuple(allowed) == legal(state[2]), "legal actions")
                for a in range(len(allowed),3):
                    try:
                        step(state,a,left)
                    except ValueError:
                        edges["unaffordable"] += 1
                    else:
                        raise ValueError("unaffordable thrust accepted")
            layers[left-1] = following
    ensure(not layers[0], "continued past horizon")
    return layers, edges


def branches(state, left, previous):
    """For each legal move compute success count and a bit for each remaining duration."""
    for action, child, end in successors(state,left):
        if end:
            n, durations = (1, 1) if end == "soft" else (0, 0)
        else:
            n, durations, _ = previous[child]
        yield action, n, durations<<1


def backward(clock, layers):
    solved = {0:{}}
    n = 0
    digest = sha256()
    for left in range(1,25):
        with clock.batch():
            result = {}
            for i,state in enumerate(sorted(layers[left])):
                if i%256 == 0:
                    clock.check()
                ways = durations = winning = 0
                h,v,f = state
                for a,count,times in branches(state,left,solved[left-1]):
                    ways += count
                    durations |= times
                    if count:
                        winning |= 1<<a
                possible = [a for a in range(3) if winning >> a & 1]
                ensure(possible == feasible_thrusts(state,left), "wrong viable set")
                ensure(0 <= ways <= 3**left and bool(ways) == bool(durations) == bool(winning),
                       "inconsistent path counts")
                need = minimum_fuel(h,v,left)
                ensure(bool(ways) == (f>=need), "reachability discrepancy")
                if ways:
                    earliest = (durations & -durations).bit_length()-1
                    latest = durations.bit_length()-1
                    # v_final = v_initial + total_thrust - duration = -1.
                    ensure(1<=earliest<=latest<=left and earliest-v-1==need and latest-v-1<=f,
                           "fuel or duration identity")
                if (h,v,f-1) in result:
                    lower, earlier, prior = result[h,v,f-1]
                    ensure(lower<=ways and not earlier & ~durations and not prior & ~winning,
                           "extra fuel removed a continuation")
                result[state] = ways,durations,winning
                n += 1
                digest.update(bytes((left,h,v+32,f,winning))+ways.to_bytes(5,"big")
                              +durations.to_bytes(4,"big"))
            solved[left]=result
    return solved,n,digest.hexdigest()


def describe(clock, groups, solved):
    with clock.batch():
        for h in (14,15):
            s = h,-4,8
            candidates = list(branches(s,24,solved[23]))
            print("SC",s,"landing sequences by first thrust",[n for a,n,t in candidates],
                  "landing durations",[j for j in range(25) if solved[24][s][1]>>j&1], flush=True)
            ensure(solved[24][s][2] == (2 if h == 14 else 1), "physical control")
        for panel, starts in groups.items():
            counts = Counter()
            for original, freq in starts.items():
                ways, times, mask = solved[24][original]
                counts["slots"] += freq
                counts["no_path"] += freq*(ways==0)
                counts["one_path"] += freq*(ways==1)
                counts["one_first"] += freq*(mask.bit_count()==1)
                counts["one_duration"] += freq*(times.bit_count()==1)
            print("positions", panel,len(starts),"distinct",dict(counts))
            if panel in ("SC","SH"):
                ensure(not counts["no_path"],"unreachable original launch")


def verify_events(clock, folder, solved):
    with clock.batch():
        file = folder/"orders_cases.csv"
        ensure(hash_file(file)==read_json(folder/"orders_index.json")["outputs"][file.name]["sha256"],
               "event file digest")
        group = defaultdict(Counter)
        combined = Counter()
    with file.open("r",encoding="utf-8",newline="") as stream:
        rows = csv.DictReader(stream)
        done = False
        while not done:
            with clock.batch():
                for i in range(1500):
                    if i%128 == 0:
                        clock.check()
                    row = next(rows,None)
                    if row is None:
                        done = True
                        break
                    state = tuple(int(row[k+"_before"]) for k in ("height","velocity","fuel"))
                    left,t = int(row["left"]),int(row["tick1"])
                    ensure(left+t==25,"tick position")
                    ways, _, viable = solved[left][state]
                    stats = Counter(departures=1)
                    stats["already_lost"] = int(not ways)
                    stats["one_path"] = int(ways==1)
                    stats["one_viable"] = int(viable.bit_count()==1)
                    eligible = list(map(int,row["eligible"].split()))
                    viable_choices = [a for a in eligible if viable>>a & 1]
                    stats["no_eligible_path"] = int(bool(ways) and not viable_choices)
                    stats["two_viable_choices"] = int(len(viable_choices) >= 2)
                    for column in ("original","changed","once"):
                        choice = int(row[("original" if column=="original" else "changed")+"_thrust"])
                        loss = int(row[column+"_lost1"] or 25)
                        ensure((loss==25) == (row[column]=="soft"), "missing loss tick")
                        ensure(choice in eligible and (loss<t) == (not ways)
                               and (loss>t) == bool(viable>>choice & 1),
                               "wrong first irreversible action")
                    if (row["original"]=="soft") != (row["changed"]=="soft"):
                        status = "gain" if row["changed"]=="soft" else "loss"
                        failed = "original" if status=="gain" else "changed"
                        timing = "immediate" if int(row[failed+"_lost1"])==t else "later"
                        stats[status+"_"+timing] += 1
                    combined.update(stats)
                    key = row["split"][:2],row["arm"],row["scope"],row["order"]
                    group[key].update(stats)
    with clock.batch():
        with (folder/"orders_mechanism.csv").open(encoding="utf-8") as src:
            for row in csv.DictReader(src):
                key = tuple(row[k] for k in ("panel","arm","scope","order"))
                stats = group.pop(key,Counter())
                for field,target in (("departures","depart"),("already_lost","already_lost"),
                                     ("loss_immediate","immediate_loss"),("loss_later","delayed_loss")):
                    ensure(stats[field]==int(row[target]), "event summary "+target)
                for label in ("gain","loss"):
                    ensure(stats[label+"_immediate"]+stats[label+"_later"]==int(row[label]),label)
                if key[2]=="both" and key[3] in ("102","201") and key[1] in ("live","peer","joint"):
                    print("physical attribution",key,dict(stats))
        ensure(not group,"incomplete mechanism matrix")
        print("event coverage",dict(combined))


def verify_contributions(clock, folder, solved):
    """Recover opening groups and masked-coordinate checks from exact per-launch pairs."""
    from tools.orders_tables import read_record, counts
    with clock.batch():
        evidence = read_json(folder/"orders.json")
        stats = evidence["openings"]
        ensure(stats["panel"] == "SH" and stats["post_hoc"], "wrong opening group")
        raw = {s:read_record("replay", s) for s in evidence["analysis"]["sh"]}
        previous = {}
        slots = Counter()
        distinct = defaultdict(set)
        locations = {}
        for split in raw:
            clock.check()
            pools = read_json(ROOT/"runs/1100"/split/"sealed.json.gz")
            previous[split] = {k:dict(v["misses"]) for k,v in raw[split].items()}
            locations[split] = []
            for bucket in pools:
                group = []
                for launch in bucket:
                    h,v,f = loc = tuple(launch)
                    label = ("h"+str(h) if loc in ((14,-4,8),(15,-4,8))
                             else "single" if solved[24][loc][2].bit_count()==1 else "several")
                    slots[label] += 1
                    distinct[label].add(loc)
                    group.append(label)
                locations[split].append(group)
        for k, obj in stats["groups"].items():
            ensure(len(distinct[k])==obj["unique"] and slots[k]==obj["slots"], "wrong group size")
    for family, series in stats["pairs"].items():
        a,b = family.split("-")
        for index,row in zip((0,11,12,13,14,15),series,strict=True):
            with clock.batch():
                parts = Counter()
                omit = []
                for partition, arms in previous.items():
                    clock.check()
                    x,y = arms[a],arms[b]
                    person_scores = Q(0)
                    cursor = 0
                    for bucket in locations[partition]:
                        retained = []
                        for label in bucket:
                            # Count success on the two sides for the same twenty individual students.
                            keys = range(cursor,355*20,355)
                            left = sum(not (x.get(k,0) >> index & 1) for k in keys)
                            right = sum(not (y.get(k,0) >> index & 1) for k in keys)
                            net = left-right
                            parts[label] += Q(net,5*len(bucket)*720)
                            if label not in ("h14","h15"):
                                retained.append(net)
                            cursor += 1
                        person_scores += Q(sum(retained),100*len(retained))
                    ensure(cursor==355,"incomplete bucket")
                    omit.append(person_scores)
                for k,n in row["components"].items():
                    ensure(Q(n,evidence["analysis"]["denominator"])==parts[k], "opening contribution")
                ensure(sum(omit)/36==Q(row["without_both"]) and counts(omit)==row["remaining_signs"],
                       "wrong joint omission diagnostic")
        print("SH launch groups and two-coordinate check",family,"verified",flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--minutes",type=float,default=12)
    p.add_argument("--pilot",action="store_true")
    p.add_argument("--events",action="store_true")
    p.add_argument("--preview",action="store_true")
    a = p.parse_args()
    if a.pilot and (a.events or a.preview):
        p.error("whole-catalogue checks require the complete launch domain")
    timer = ReplayBudget(a.minutes,start=START,allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        groups = launch_sets(timer,a.pilot)
        layers, edges = reachable(timer,set().union(*groups.values()))
        solved,n,proof = backward(timer,layers)
        print("pilot only" if a.pilot else "all launches",n,"state-time pairs",dict(edges),proof)
        if not a.pilot:
            describe(timer,groups,solved)
        if a.events or a.preview:
            folder=ROOT/(".work/round6/preview" if a.preview else "report")
            verify_events(timer,folder,solved)
            verify_contributions(timer,folder,solved)
        timer.check()
    print(timer.batches,"batches elapsed",round(monotonic()-START,3),
          "longest",round(timer.max_elapsed,3),"peak",working_set_peak())


if __name__=="__main__":
    main()
