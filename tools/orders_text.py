"""Check both README summaries, the six numeric rows and relative study links."""
from collections import Counter
import csv
from fractions import Fraction
from pathlib import Path
import re
import sys
from urllib.parse import urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from autocurriculum.codec import hash_file, read_json
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import exclusive


def verify(condition, field):
    if not condition:
        raise ValueError(field)


def links(path, text, reports):
    found = 0
    for target in re.findall(r'\]\(([^)\s]+)\)', text):
        url = urlsplit(target)
        if url.scheme or not url.path:
            continue
        src = (path.parent / url.path).resolve()
        verify(src.is_relative_to(ROOT), "external file in local link")
        if src.parent == ROOT/"report" and src.name.startswith("orders"):
            src = reports / src.name
        verify(src.is_file(), "link to missing product "+target)
        found += 1
    return found


def mechanisms(data, body):
    """Check the specific post hoc findings described in the guide against exact numerators."""
    analysis = data["analysis"]
    denom = analysis["denominator"]
    def mention(x, n=denom, places=5, signed=False):
        value = 100*float(Fraction(x)/n)
        digits = f"{value:+.{places}f}" if signed else f"{abs(value):.{places}f}"
        digits = digits.replace("-", "−")
        verify(digits in body, "diagnostic absent "+digits)
    for k, pos, precision in (("live-peer", 4, 6), ("joint-live", 2, 5)):
        rows = analysis["effects"][k]
        target = rows["both"]["rows"][pos]
        for mode in ("empty", "tie", "both"):
            diff = rows[mode]["rows"][pos]["delta"]-rows["both"]["d0"]
            mention(diff, places=precision)
        mention(target["interaction"], places=precision)
        for step in ("once", "later"):
            val = target["mechanism"][step]
            if val:
                mention(val, places=precision)
    peers = data["openings"]["pairs"]["live-peer"]
    for f in (min, max):
        mention(f(Fraction(x["without_both"]) for x in peers), 1, 6, True)
    maps = data["openings"]["pairs"]["joint-live"]
    for j in (0, 2):
        mention(maps[j]["components"]["h15"], signed=True)
    mention(maps[2]["without_both"], 1, 5, True)
    verify(peers[4]["remaining_signs"][0] == peers[5]["remaining_signs"][0] == 25,
           "SH omission sign counts")
    history = data["history"]
    verify(history["post_hoc"] and history["crossings"] == [6000], "early crossing")
    early = history["frames"][3]["rows"]
    for j, cols in ((0, ("delta",)), (2, ("once", "later")),
                    (5, ("delta", "empty", "tie", "interaction", "change", "once", "later"))):
        for metric in cols:
            mention(early[j][metric], history["denominator"])
    overlap = data["overlap"]["live-peer"]
    cats = ("positive", "with_wins", "tied", "with_losses", "negative", "mixed")
    verify([len(overlap["partitions"][c]) for c in cats] == [26, 2, 1, 3, 2, 2], "shared partitions")
    verify([overlap["students"][c] for c in cats] == [160, 107, 329, 92, 25, 7], "shared students")
    print("Mechanism claims, SH-only omission, winner intersections and early crossings agree")


def shared_claims(data, body, *, english):
    """Check synchronized claims using the displayed 36-component exact vectors."""
    sync = data["randomness"]["synchronized"]
    den = data["analysis"]["denominator"]
    verify(sync["post_hoc"] and (sync["panel"],sync["steps"],sync["ticks"])==("SH",40000,3),
           "shared draws outside scope")
    totals = {}
    count = 0
    for label,record in sync["comparisons"].items():
        rows = [record["columns"][k] for k in record["index"]]
        verify(len(rows)==216 and all(len(r)==36 for r in rows),"synchronized vector shape")
        sums = list(map(sum,rows))
        totals[label] = sums
        nums = [sum(x>0 for x in row) for row in rows]
        mean = Fraction(sum(sums),den*216)
        verify(mean==Fraction(data["uniform"]["SH"][label]["delta"]),"unexpected shared mean")
        if english or label=="live-peer":
            for v in (min(sums),max(sums)):
                token = f"{v*100/den:+.6f}".replace("-","−")
                verify(token in body,"synchronized range "+token)
            if english:
                for token in (f"{min(nums)}–{max(nums)}",f"{float(mean)*100:+.6f}"):
                    verify(token in body,"synchronized counts or mean "+token)
            for example in record["examples"]:
                count += 1
                for field in ("split","seed","mass"):
                    verify(str(example[field]) in body,"missing paired example "+field)
    start = 4*36
    verify(totals["live-peer"][start]==min(totals["live-peer"])
           and totals["joint-live"][start]==max(totals["joint-live"]),"201 followed by 012")
    verify(len(sync["third"])==2 and all(
        (x["split"],x["arm"],x["bucket"],x["index"],x["origin"])==("SH28","peer",4,3,[1,1,4])
        for x in sync["third"]),"third-choice positions")
    grid = sync["comparisons"]["live-peer"]
    unit = Fraction(den,36*20*5*53)
    extents = Counter()
    changed = Counter()
    for start in range(0,216,6):
        values = [grid["columns"][j] for j in grid["index"][start:start+6]]
        for split,sub in zip(sync["splits"],zip(*values,strict=True),strict=True):
            if len(set(sub))>1:
                changed[split] += 1
        sums = list(map(sum,values))
        width = (max(sums)-min(sums))/unit
        verify(width.denominator==1 and 0<=width<=2,"incompatible conditional difference")
        extents[int(width)] += 1
    verify(set(changed)=={"SH28"},"another split affected on step three")
    verify(dict(extents)=={0:24,2:12} and changed["SH28"]==12,"third choice counts")
    for row in sync["third"]:
        verify(str(row["seed"]) in body and "0.001048" in body,"third step example and span")
    print("Third priority effect, in B4 positions",sorted(extents.items()),"changed splits",dict(changed))
    verify(count==(4 if english else 2),"unexpected number of shared examples")
    print(count,"synchronized examples agree with the paired score grid")


def witness_claims(folder, guide, timer):
    """Keep the endpoint claims and illustrated arm transitions tied to exported data."""
    path = folder/"orders_cases.csv"
    index = read_json(folder/"orders_index.json")
    verify(hash_file(path) == index["outputs"][path.name]["sha256"], "changed events file")
    indexed = Counter()
    sh01 = Counter()
    total = Counter()
    example = None
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for i, row in enumerate(csv.DictReader(stream)):
            if i % 256 == 0:
                timer.check()
            new = int(row["changed"] == "soft")
            old = int(row["original"] == "soft")
            size = int(row["minimum_overrides_for_flip"] or 0)
            total[new-old, size] += 1
            if row["scope"] == "both" and row["split"].startswith("SH"):
                indexed[row["arm"], row["order"], size] += 1
                if row["split"]=="SH01" and row["order"]=="201" and row["arm"] in ("live","peer"):
                    sh01[row["arm"],row["bucket"]] += old-new
            if row["link"].startswith("orders.html#split=SH05&arm=live&seed=5331806928&") and (
                    row["bucket"],row["index0"],row["scope"],row["order"]) == ("4","2","both","102"):
                verify(example is None, "duplicated example")
                example = row
    verify(total == {(0,0):8057, (-1,1):14402, (-1,2):315}, "witness sizes and signs")
    verify(sh01==Counter({("live","4"):20,("peer","4"):20,("live","5"):9,("peer","5"):4}),
           "SH01 net changes by bucket")
    verify(example and example["link"] in guide and example["ticks_actions"] == "1=1 2=1" and
           example["once"] == example["original"] == "soft" and example["mask"] == "0",
           "two-action guide example")
    for a, expected in (("live", (13,372,31)), ("peer", (133,357,29))):
        observed = (indexed[a,"201",0], indexed[a,"201",1], indexed[a,"102",2])
        verify(expected == observed and indexed[a,"201",2] == 0, "primary prefix breakdown")
    print("Endpoint signs, shortest witness counts and SH05 example agree")


def focus_claims(folder, body, timer):
    """Recover the three post-selected B5 subtotals from integer failure masks."""
    from tools.orders_tables import read_record
    targets = ((15,-4,8),(16,-2,7),(14,-3,7))
    arms = ("live","peer","joint")
    expected = Counter()
    totals = Counter()
    splits = set()
    for j in range(1,37):
        timer.check()
        split = f"SH{j:02}"
        bucket = read_json(ROOT/"runs/1100"/split/"sealed.json.gz")[4]
        records = read_record("replay",split)
        for offset,xyz in enumerate(bucket):
            s = tuple(xyz)
            if s not in targets:
                continue
            splits.add(split)
            totals[s,"n"]+=20
            for arm in arms:
                failed = dict(records[arm]["misses"])
                for i in range(20):
                    bits = failed.get(355*i+320+offset,0)
                    if arm!="joint":
                        verify(bits in (0,65535),"changed 089 outcome at a selected start")
                    for bit in (0,12,13):
                        totals[s,arm,bit]+=int(not (bits>>bit&1))
    with (folder/"orders_cases.csv").open(encoding="utf-8-sig",newline="") as stream:
        n = 0
        for j,row in enumerate(csv.DictReader(stream)):
            if j%256==0:
                timer.check()
            s = tuple(int(row[k]) for k in ("h","v","fuel"))
            if s not in targets or row["arm"] not in arms or row["split"] not in splits:
                continue
            n += 1
            if row["scope"]!="both" or row["order"] not in ("102","120"):
                continue
            if (row["original"]=="soft")==(row["changed"]=="soft"):
                continue
            verify(row["arm"]=="joint" and row["original"]=="soft" and
                   row["tick1"]==row["changed_lost1"]==row["once_lost1"]=="1",
                   "selected first-step loss")
            expected[s,row["order"],row["kind"]]+=1
    verify(n==2654 and len(splits)==13,"coverage of post-selected launches")
    for o,bit in (("102",12),("120",13)):
        total = [0]*7
        for s in targets:
            row = [totals[s,"n"],*(totals[s,a,0] for a in arms),totals[s,"joint",bit],
                   expected[s,o,"empty"],expected[s,o,"tie"]]
            verify(row[3]-row[4]==row[5]+row[6],"loss count decomposition "+str(s))
            label = str(s).replace("-","−")
            verify("| "+label+" | "+" | ".join(map(str,row))+" |" in body,"missing launch totals")
            total = [x+y for x,y in zip(total,row,strict=True)]
        verify("| Total | "+" | ".join(map(str,total))+" |" in body,"inconsistent launch sum")
        verify(f"+{(total[1]-total[2])/1260:.6f} pp" in body,"incorrect constant teacher subtotal")
    print("Selected SH launch totals, 089 invariance and",n,"event locations checked")


def ties_on_top(folder, body, timer):
    """Audit the 201 win transitions using final failures and a second, exact weighting."""
    from tools.orders_tables import MAPPING,ORDERS,WIDTHS,read_record
    score = Counter()
    lost = Counter()
    inventory = Counter()
    for j in range(1,37):
        timer.check()
        s = f"SH{j:02}"
        replay = read_record("replay",s)
        for a,sign in (("live",1),("peer",-1)):
            for pos,mask in replay[a]["misses"]:
                b = MAPPING[pos%355]
                for rank,o in enumerate(ORDERS):
                    first = mask>>rank&1
                    joint = mask>>(10+rank if rank else 0)&1
                    verify(first<=joint,"unexpected recovery after adding ties")
                    score[s,o,"empty"]-=Fraction(first*sign,WIDTHS[b])
                    score[s,o,"both"]-=Fraction(joint*sign,WIDTHS[b])
                    lost[s,o,b]-=(joint-first)*sign
                    inventory[o,a]+=joint-first
    with (folder/"orders_splits.csv").open(encoding="utf-8-sig",newline="") as stream:
        seen = set()
        for i,r in enumerate(csv.DictReader(stream)):
            if i%128==0:
                timer.check()
            if (r["A"],r["B"])!=("live","peer") or r["scope"]=="tie":
                continue
            tag = r["split"],r["order"],r["scope"]
            verify(tag not in seen and score[tag]==Fraction(int(r["delta_units"])*100,
                   int(r["denominator"])),"different signed gap at "+str(tag))
            seen.add(tag)
    verify(len(seen)==432,"incomplete E-J comparison table")
    def fmt(x):
        return f"{float(x):+.6f}".replace("-","−") if x else "0"
    for o in ORDERS:
        gaps = [(score[f"SH{j:02}",o,"empty"],score[f"SH{j:02}",o,"both"]) for j in range(1,37)]
        first,last = zip(*gaps,strict=True)
        wins = [sum(x>0 for x in v) for v in (first,last)]
        target = next(l for l in body.splitlines() if l.startswith("| "+o+" | +"))
        fields = [v.strip() for v in target.strip("|").split("|")]
        verify(fields[1]==fmt(sum(first)/36) and fields[3]==fmt(sum(last)/36),"missing increment")
        verify(fields[4]==f"{wins[0]} / {wins[1]} / {wins[1]}","wrong split signs")
        for a,col in (("live",5),("peer",6)):
            verify(fields[col].startswith(str(inventory[o,a])+" ("),"number of lost launches")
        if o!="201":
            continue
        visits = 0
        by_bucket = Counter()
        for j,(e,f) in enumerate(gaps,1):
            s = f"SH{j:02}"
            row = [lost[s,o,b] for b in range(5)]
            by_bucket.update(dict(enumerate(row,1)))
            verify(sum(Fraction(x,n) for x,n in zip(row,WIDTHS,strict=True))==f-e,"bucket sum")
            if (e>0)-(e<0)==(f>0)-(f<0):
                continue
            visits+=1
            verify(not any(row[:3]),"contribution in another bucket")
            cells = [s,fmt(e),fmt(f),*(f"{x:+d}".replace("-","−") if x else "0" for x in row[3:])]
            verify("| "+" | ".join(cells)+" |" in body,"incorrect partition "+s)
        verify(visits==8,"unexpected number of sign transitions")
        verify(dict(by_bucket)=={1:0,2:0,3:0,4:4,5:-6} and "4/(36 × 53) − 6/(36 × 35)" in body,
               "additional tie effects by bucket")
        print("Adding ties at 201, net by bucket",sorted(by_bucket.items()))
    print(len(seen),"E and J split gaps, six pairs of counts and the eight 201 transitions agree")


def check_fresh(data, text):
    """A signed percentage in the time-course notes must match the exact fractions."""
    study = data["fresh_history"]
    verify(study["post_hoc"] and study["panel"] == "SH" and study["contrast"] == "live-peer",
           "unexpected time-series scope")
    table = {}
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        fields = [s.strip() for s in line.strip("|").split("|")]
        if fields[0].isdecimal() or fields[0] in ("fuel-1","fuel+1","area"):
            verify(fields[0] not in table, "duplicate checkpoint")
            table[fields[0]] = fields[1:]
    labels = [str(j*2000) for j in range(21)]+["fuel-1","fuel+1","area"]
    verify(list(table) == labels, "incomplete time-course notes")
    for key,entry in zip(labels,study["rows"]+[study["area"]],strict=True):
        verify(str(entry.get("label","area")) == key, "mislabeled row")
        expected = [f"{float(100*Fraction(entry[k])):+.6f}".replace("-","−")
                    for k in ("base","whole","fresh")]
        expected.append(" / ".join(map(str,entry["fresh_signs"])))
        expected.extend((" / ".join(str(entry[a][k]) for k in ("recoverable","vulnerable"))
                         if key!="area" else "—") for a in ("live","peer"))
        verify(table[key] == expected, "incorrect published values for "+key)
    print("All 23 fresh comparisons, support counts and normalized area agree")


def latest_examples(data, guide):
    """The two students have multiple starts. Check each actual address and probability."""
    records = data["fresh_history"]["rescues"]
    verify(len(records)==8 and len({r["seed"] for r in records})==2, "last recovery students")
    for item in records:
        split, arm, seed, b, j, frame = (item[k] for k in
                                          ("split","arm","seed","bucket","index","frame"))
        verify(item["origin"][:2] == [13,-4] and item["hits"] == ["102","120","201","210"],
               "recovery context")
        verify(int(item["units"])*3 == 2*6**24, "recovery probability")
        url = urlencode(dict(split=split,arm=arm,seed=seed,b=b,i=j,frame=frame,scope="both",order="102"))
        ref = f"[B{b} · {item['origin'][2]}](../report/orders.html#{url})"
        verify(guide.count(ref)==1, "missing launch link "+ref)
    print("Last two recoveries by student, eight distinct locations and 2/3 probabilities agree")


def mixture_proof(data, guide):
    """Check the hand certificate in the guide against all 36 signed rows."""
    base = data["analysis"]
    rows = base["effects"]["live-peer"]["both"]["rows"]
    splits = dict(zip(base["sh"],zip(*(r["split"] for r in rows), strict=True),strict=True))
    unit = Fraction(base["denominator"],36*20*5*35)
    verify(unit==35835049 and splits["SH29"]==tuple(x*unit for x in (1,1,1,0,0,0)) and
           splits["SH32"]==tuple(x*unit for x in (0,0,1,1,3,3)), "SH29 and SH32")
    verify(sum(min(v)>0 for v in splits.values())==26 and sum(max(v)>0 for v in splits.values())==30,
           "mixture bounds")
    verify(sum(7*v[0]+v[4]>0 for v in splits.values())==30 and
           (7*rows[0]["signs"][0]+rows[4]["signs"][0])/8==28.75 and "28.75" in guide,
           "weighted counts")
    print("Hand certificate, minimum of 27 and maximum of 30 expected split wins agree")


def main():
    timer = ReplayBudget(3,allow_acceptance=True)
    folder = ROOT/(".work/round6/preview" if "--preview" in sys.argv else "report")
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            data = read_json(folder/"orders.json")
            result = data["analysis"]
            n = result["denominator"]
            primary = result["effects"]["live-peer"]["both"]
            def pp(x, digits=4):
                return f"{x/n*100:.{digits}f}".replace("-", "−")
            values = ["1127 × 089", pp(primary["d0"]), pp(primary["minimum"]), pp(primary["lower"])]
            values.extend(f"{float(100*Fraction(data['uniform']['SH']['live-peer'][key])):+.6f}"
                          for key in ("delta","global_mean"))
            for pair in result["effects"].values():
                for field in ("minimum","maximum"):
                    values.append(pp(pair["both"][field]))
            for arm in ("SC-live","SC-joint"):
                stats = data["original"][arm]["stats"]
                values.extend(f"{stats[k]}/96" for k in ("h15","control","firm"))
            count = 0
            for name in ("README.md","README.zh-CN.md"):
                page = ROOT/name
                section = page.read_text(encoding="utf-8").split("## 031 ·",1)[1].split("## 030 ·",1)[0]
                for token in values:
                    verify(token in section, name+" missing "+token)
                count += links(page,section,folder)
            print("Both summaries agree on",len(set(values)),"numeric or named references")
        with timer.batch():
            guides = ["orders-guide.zh-CN","orders-validation","orders-protocol","orders-checks",
                      "orders-extensions","orders-followup","orders-randomness",
                      "orders-swaps","orders-spread","orders-coordinates","orders-pressure",
                      "orders-pairing","orders-prefixes","orders-coupling","orders-mixtures",
                      "orders-fresh-history","orders-fresh-results","orders-fresh-scopes","orders-rescues",
                      "orders-joint-sensitivity","orders-crossing","orders-shortcuts","orders-synchronized",
                      "orders-sign-tail","orders-separated","orders-margins"]
            for key in guides:
                path = ROOT/"docs"/(key+".md")
                body = path.read_text(encoding="utf-8")
                count += links(path,body,folder)
                if key=="orders-margins":
                    focus_claims(folder,body,timer)
                if key=="orders-separated":
                    ties_on_top(folder,body,timer)
                if key=="orders-fresh-results":
                    check_fresh(data,body)
                if key in ("orders-guide.zh-CN","orders-synchronized"):
                    shared_claims(data,body,english=key=="orders-synchronized")
                if key=="orders-guide.zh-CN":
                    mechanisms(data,body)
                    witness_claims(folder,body,timer)
                    latest_examples(data,body)
                    mixture_proof(data,body)
                    for row in primary["rows"]:
                        label = "|"+"→".join(row["order"])+"|"
                        line = next(x for x in body.splitlines() if x.startswith(label))
                        fields = (pp(row["delta"],6), *(pp(x,6) for x in row["interval"]),
                                  " / ".join(map(str,row["signs"])), " / ".join(map(str,row["students"])))
                        for expected in fields:
                            verify(expected in line,f"{label} missing {expected}")
                    for field in ("delta","global_mean"):
                        expected=f"{100*float(Fraction(data['uniform']['SH']['live-peer'][field])):.6f}"
                        verify(expected in body, "stochastic result "+expected)
                    for name in ("joint-live","live-clock"):
                        pair = result["effects"][name]["both"]
                        verify(pp(pair["minimum"],6) in body,"secondary minimum "+pp(pair["minimum"],6))
            print("Six primary rows, stochastic summaries and",count,"local documentation links agree")


if __name__=="__main__":
    main()
