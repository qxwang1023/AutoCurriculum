"""Use the original 030 scorer directly and audit the most influential map launches."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
import csv
from fractions import Fraction as Q
from hashlib import sha256
from itertools import permutations
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from autocurriculum.adapt.decoding import row_function
from autocurriculum.codec import canonical, hash_file, read_json
from autocurriculum.evaluation import landing, score
from autocurriculum.multi.failure import diagnose_path
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.precision.policies import Frozen, unpack
from autocurriculum.runtime import exclusive, working_set_peak
from autocurriculum.support.codec import separate
from autocurriculum.support.evaluate import annotate, classify

MANIFEST = "6cff75f7c6a7ef3c808803048a0a46f4f3cbe5a09e4c116ac1bf59a1a42d19e1"
ORDERS = tuple("".join(x) for x in permutations("012"))
CASES = (("both","012"),)+tuple((k,o) for k in ("empty","tie","both") for o in ORDERS[1:])
WIDTHS = (107,89,71,53,35)
PRESSURE = ((14,-4,8),(15,-4,8))
SENSITIVE = ((15,-4,8),(16,-2,7),(14,-3,7))
FULL_SH = ("live","peer","joint")
EXAMINE = ("live","joint")
METRICS = ("h14","h15","both","firm")


def insist(ok,what):
    if not ok:
        raise ValueError("030 scorer: "+what)


def binary(mask,cap):
    insist(type(mask) is int and type(cap) is int and 0<=cap<=2 and
           0<=mask<1<<(cap+1),"invalid action set")
    return tuple((mask>>i)&1 for i in range(3)) if mask else tuple(int(i<=cap) for i in range(3))


class Preference:
    """The 030 scorer needs a greedy method. Route by eligibility and a rank weight."""
    def __init__(self,model,scope,order):
        insist(scope in ("both","empty","tie") and order in ORDERS,"priority")
        self.model = model
        self.apply = scope
        self.value = tuple(3-order.index(str(a)) for a in range(3))

    def greedy(self,state):
        h,v,f = state
        m = self.model.mask(state)
        if m in (1,2,4):
            insist(type(m) is int and m<1<<(1+min(f,2)),"unaffordable single choice")
            return m.bit_length()-1
        if m==0:
            key = (h,v,self.model.key(h,v,f))
            insist(key not in self.model.frame,"stored zero")
        flags = binary(m,min(f,2))
        if self.apply==("empty" if m else "tie"):
            return self.model.greedy(state)
        return max(range(3),key=lambda a:flags[a]*self.value[a])


class Original:
    def __init__(self):
        source = ROOT/"versions/030/manifest.json"
        insist(hash_file(source)==MANIFEST,"bad 030 binding")
        self.signature = read_json(source)
        self.origins = self.read("runs/1100/manifest.json")["splits"]
        self.config = {key:self.read(f"runs/{n}/config.json") for key,n in (("SH",1142),("SC",1143))}
        for key,cfg in self.config.items():
            size = 36 if key=="SH" else 16
            insist(cfg["steps"]==40000 and cfg["panel"]==key and
                   set(cfg["splits"])=={f"{key}{j+1:02d}" for j in range(size)},"wrong roster")

    def read(self,path):
        item = ROOT/path
        insist(hash_file(item)==self.signature["records"][path],path)
        return read_json(item)

    def sources(self,guard):
        seen = set()
        for name,module in list(sys.modules.items()):
            if name!="autocurriculum" and not name.startswith("autocurriculum."):
                continue
            if name=="autocurriculum.orders" or name.startswith("autocurriculum.orders."):
                continue
            path = Path(module.__file__).resolve()
            key = path.relative_to(ROOT).as_posix()
            guard()
            insist(key in self.signature["sources"] and
                   self.signature["sources"][key]==hash_file(path),"changed original code "+key)
            seen.add(key)
        insist({"autocurriculum/"+s+".py" for s in (
            "world","evaluation","support/codec","support/evaluate","precision/policies",
            "adapt/decoding","multi/failure")}<=seen,"missing 030 implementation")
        return seen

    def starts(self,name):
        cfg = self.config[name[:2]]
        seeds = cfg["splits"][name]
        insist(seeds==self.origins[name]["seeds"] and len(seeds)==(6 if name[:2]=="SC" else 20),
               "enrollment")
        path = f"runs/1100/{name}/sealed.json.gz"
        insist(self.signature["records"][path]==self.origins[name]["archives"]["sealed"],
               "roster and 030 digest differ")
        pools = self.read(path)
        insist(tuple(map(len,pools))==WIDTHS,"test roster")
        return seeds,[list(map(tuple,group)) for group in pools]

    def dyad(self,name,seeds):
        ident = "-".join([name,*map(str,seeds)])
        cfg = self.config[name[:2]]
        folder = "runs/1143" if name[:2]=="SC" else "runs/1142"
        raw = self.read(f"{folder}/batches/{ident}.json.gz")
        stored = self.read(f"{folder}/sealed/{ident}.json.gz")
        insist(raw["key"]==stored["key"]==ident,"dyad label")
        entries = [(arm,seed) for arm in cfg["order"] for seed in seeds]
        items = separate(raw["stream"],len(entries))
        for (arm,seed),policy,earlier in zip(entries,items,stored["results"],strict=True):
            if arm not in (EXAMINE if name[:2]=="SC" else FULL_SH):
                continue
            key = row_function(cfg["arms"][arm]["fuel"])
            frames = unpack(policy)
            insist(len(frames)==21 and not frames[0],"frame sequence")
            yield arm,seed,Frozen(key,frames[-1]),earlier


def diagnostic(policy,origin,change=None):
    """Make all decisions first, then recover reachability with the 030 path reader."""
    tape = []
    def next_action(state):
        if change and len(tape)+1==change[0]:
            return change[1]
        return policy.greedy(state)
    end = landing(next_action,origin,tape)
    text = "".join(tape)
    info = diagnose_path(origin,text)
    insist(end==info["outcome"],"different terminal labels")
    return text,end,info["first_irreversible"],info["trace"]


def local(model):
    """The only forced thrust is the first missing choice on SC height 15."""
    origin = PRESSURE[1]
    if model.mask(origin)!=0:
        return landing(model.greedy,origin)=="soft"
    h,v,f = origin
    insist((h,v,model.key(h,v,f)) not in model.frame,"known zero on SC control")
    return diagnostic(model,origin,change=(1,1))[1]=="soft"


def step_event(model,origin,base,replay):
    original,a,l0,rows = base
    second,b,l1,_ = replay
    if second==original:
        insist(base==replay,"non-deterministic path")
        return None
    index = next(k for k,(x,y) in enumerate(zip(original,second)) if x!=y)
    state = rows[index]["before"]
    mask = model.mask(state)
    moved = "empty" if mask==0 else "tie"
    insist(classify(mask)!="strict","different strict choice")
    x,y = int(original[index]),int(second[index])
    only,c,l2,_ = diagnostic(model,origin,change=(index+1,y))
    insist(only[:index+1]==second[:index+1],"wrong isolated prefix")
    return (index+1,24-index,*state,moved,mask,x,y,l0,l1,l2,a,b,c)


def validate_choices(event,legal,eligible):
    """Verify physical availability separately from membership of the winning set."""
    fuel,kind,mask,before,after = event[4:9]
    choices = tuple(a for a in (0,1,2) if a<=fuel)
    winners = tuple(a for a in choices if not mask or mask&(1<<a))
    insist(kind==("tie" if mask else "empty") and len(winners)>1,"change kind")
    insist(tuple(map(int,legal.split()))==choices and
           tuple(map(int,eligible.split()))==winners,"legal or maximizing choices")
    insist(before==min(winners) and after in winners and before!=after,"action change")


def score_rows(model,pools,old,stress):
    """Fly every start through evaluation.score. It takes no order or 1148 record."""
    if stress:
        selected = [[origin] for origin in PRESSURE]
        old_flags = [old[0][-35:][pools[4].index(s)] for s in PRESSURE]
    else:
        selected = pools
        old_flags = old[0][-355:]
    flags = {}
    for order in ORDERS:
        instance = model if order=="012" else Preference(model,"both",order)
        result = score(instance,selected)
        text = "".join(result)
        if order=="012":
            insist(text=="".join(old_flags),"original 030 outcome")
        if stress:
            one,two = map(int,result)
            both = one*two
            strict = all(classify(model.mask(s))=="strict" for s in PRESSURE)
            values = tuple(map(Q,(one,two,both,both*strict)))
        else:
            values = (sum(Q(g.count("1"),len(g)) for g in result)/5,)
        flags[order] = (text,values)
    return flags


class Check:
    def __init__(self):
        self.totals = defaultdict(Counter)
        self.events = {}
        self.launch = Counter()
        self.picks = defaultdict(Counter)
        self.reasons = defaultdict(Counter)
        self.copies = Counter()
        self.partition = Counter()
        self.control = Counter()
        self.units = self.exposures = 0
        self.addresses = {}
        self.full = defaultdict(dict)
        self.origins = {}

    def targeted(self,model,name,arm,seed,pools,old,slot,origin):
        base = diagnostic(model,origin)
        first = model.mask(origin)
        insist(annotate(model,origin,base[0])==old[3][-1][slot],"B5 original tape")
        self.exposures += 1
        self.picks[origin,arm][first]+=1
        book = {}
        for scope,order in CASES:
            path = base if order=="012" else diagnostic(Preference(model,scope,order),origin)
            landed = int(path[1]=="soft")
            event = step_event(model,origin,base,path)
            if event:
                key = (name,arm,seed,5,slot,scope,order)
                insist(key not in self.events,"launch repetition")
                self.events[key] = event
                cause = (event[5],event[0],event[9],event[10],event[11],*event[12:])
                self.reasons[origin,arm,scope,order][cause]+=1
            self.launch[origin,arm,scope,order]+=landed
            self.partition[name,origin,arm,order]+=landed*(scope=="both")
            book[scope,order] = landed
        self.addresses[name,arm,seed,slot] = book
        self.origins[name,arm,seed,slot] = origin

    def observe(self,timer,inputs,name,focus,pilot):
        clock = monotonic()
        stress = name.startswith("SC")
        with timer.batch():
            seeds,pools = inputs.starts(name)
            strong = [] if stress else [(pools[4].index(s),s) for s in SENSITIVE if s in pools[4]]
            if focus and not strong:
                return
            for _,s in strong:
                self.copies[s]+=1
        for i in range(0,2 if pilot else len(seeds),2):
            with timer.batch():
                for arm,seed,model,old in inputs.dyad(name,seeds[i:i+2]):
                    timer.check()
                    if not focus:
                        rows = score_rows(model,pools,old,stress)
                        metrics = METRICS if stress else ("landing",)
                        for order,(text,values) in rows.items():
                            self.full[name][arm,seed,order]=text
                            self.units += len(text)
                            for metric,x in zip(metrics,values,strict=True):
                                self.totals[name,arm,metric][order]+=x
                        if stress:
                            self.control[arm]+=int(local(model))
                    for slot,origin in strong:
                        self.targeted(model,name,arm,seed,pools,old,slot,origin)
                        timer.check()
        print("timing only" if pilot else "scored",name,"s",round(monotonic()-clock,3),
              "selected launch occurrences",len(strong),flush=True)

    def compare_positions(self,timer,inputs,focus):
        # Reopen the new receipts only after every decision has been taken.
        from tools.orders_tables import read_record
        for panel in ("SH","SC"):
            if focus and panel=="SC":
                continue
            group = inputs.config[panel]["splits"]
            width = 355 if panel=="SH" else 2
            for s,seeds in group.items():
                with timer.batch():
                    table = read_record("replay",s)
                    for arm in (FULL_SH if panel=="SH" else EXAMINE):
                        missing = dict(table[arm]["misses"])
                        for i,seed in enumerate(seeds):
                            if not focus:
                                for k,order in enumerate(ORDERS):
                                    bit = 1<<(0 if k==0 else 10+k)
                                    expected = bytearray([49])*width
                                    for q in range(width):
                                        if missing.get(width*i+q,0)&bit:
                                            expected[q] = 48
                                    insist(self.full[s][arm,seed,order]==expected.decode("ascii"),
                                           f"end result {s} {arm} {seed} {order}")
                            if panel=="SH":
                                for z in range(35):
                                    key = (s,arm,seed,z)
                                    if key not in self.addresses:
                                        continue
                                    mask = missing.get(355*i+320+z,0)
                                    row = self.addresses[key]
                                    insist(mask==sum((1-row[c])<<j for j,c in enumerate(CASES)),
                                           "one of 16 targeted settings differs")

    def compare_exports(self,timer,folder,focus):
        with timer.batch():
            n = 0
            with (folder/"orders_cases.csv").open(encoding="utf-8-sig",newline="") as f:
                seen = set()
                for line,r in enumerate(csv.DictReader(f)):
                    if line%256==0:
                        timer.check()
                    if not r["split"].startswith("SH") or r["arm"] not in FULL_SH:
                        continue
                    origin = tuple(int(r[k]) for k in ("h","v","fuel"))
                    if origin not in SENSITIVE:
                        continue
                    key = (r["split"],r["arm"],int(r["seed"]),int(r["bucket"]),
                           int(r["index0"]),r["scope"],r["order"])
                    insist(key not in seen and key in self.events,"unknown event")
                    insist(self.origins[key[0],key[1],key[2],key[4]]==origin,"wrong launch")
                    event = (int(r["tick1"]),int(r["left"]),int(r["height_before"]),
                             int(r["velocity_before"]),int(r["fuel_before"]),r["kind"],int(r["mask"]),
                             int(r["original_thrust"]),int(r["changed_thrust"]),
                             *(int(r[c]) if r[c] else None for c in
                               ("original_lost1","changed_lost1","once_lost1")),
                             r["original"],r["changed"],r["once"])
                    insist(self.events[key]==event,"first divergence, viability or outcome")
                    validate_choices(event,r["legal"],r["eligible"])
                    seen.add(key)
                insist(seen==set(self.events),"missed event in CSV")
                print("Checked",len(seen),"targeted events, states, losses, first-only and final outcomes")
            if focus:
                return
            labels = set()
            with (folder/"orders_splits.csv").open(encoding="utf-8-sig",newline="") as f:
                for r in csv.DictReader(f):
                    s,a,b,o,c = (r[k] for k in ("split","A","B","order","metric"))
                    if r["scope"]!="both" or (a,b) not in (("live","peer"),("joint","live")):
                        continue
                    insist(s in self.full and o in ORDERS and r["panel"]==s[:2],"wrong split")
                    if s.startswith("SC"):
                        insist(c in METRICS and (a,b)==("joint","live"),"wrong stress row")
                    else:
                        insist(c=="landing","wrong holdout row")
                    people = 6 if s.startswith("SC") else 20
                    den = int(r["denominator"])
                    insist(den>0 and int(r["A_units"])-int(r["B_units"])==int(r["delta_units"]),
                           "signed paired units")
                    key = (s,a,b,o,c)
                    insist(key not in labels,"repeated aggregate")
                    labels.add(key)
                    for arm,x in ((a,"A_units"),(b,"B_units")):
                        observed = self.totals[s,arm,c][o]/people
                        insist(observed==Q(int(r[x]),den),"original scorer or weighted split")
                    n += 1
            insist(n==36*2*6+16*4*6,"incomplete table")
            print("Checked",n,"paired split totals")
            reported = read_json(folder/"orders.json")["original"]
            insist(all(self.control[k]==reported["SC-"+k]["stats"]["control"] for k in EXAMINE),
                   "one-step SC control")

    def report(self,focus,detail):
        insist(self.copies==Counter(dict(zip(SENSITIVE,[7,5,2],strict=True))) and
               self.exposures==len(self.addresses)==14*20*3,"target coverage")
        for origin in SENSITIVE:
            for a in FULL_SH:
                print("Initial",origin,a,sorted(self.picks[origin,a].items()))
                print("Landed",origin,a,[self.launch[(origin,a)+key] for key in CASES])
                for o in (("102","120","201") if detail else ("102",)):
                    print("Change",origin,a,o,dict(self.reasons[origin,a,"both",o]))
            if detail:
                for a,b in (("joint","live"),("live","peer")):
                    gaps = [self.launch[(origin,a)+key]-self.launch[(origin,b)+key] for key in CASES]
                    print("Paired counts",origin,a,b,gaps)
        keys = sorted({(s,origin) for s,origin,_,_ in self.partition})
        insist(len(keys)==14 and len({s for s,_ in keys})==13,"position count")
        for s,origin in keys:
            if detail or s in ("SH19","SH22"):
                print(s,origin,"counts 012/102/120/201",{
                    a:[self.partition[s,origin,a,k] for k in ("012","102","120","201")] for a in FULL_SH})
        evidence = [[list(k),v] for k,v in sorted(self.events.items())]
        print("Event digest",sha256(canonical(evidence)).hexdigest())
        if focus:
            return
        insist(self.units==36*20*3*355*6+16*6*2*2*6,"incomplete 030 score")
        print("Full binary outcomes checked",self.units)
        for panel,arms in (("SH",FULL_SH),("SC",EXAMINE)):
            names = sorted(k for k in self.full if k.startswith(panel))
            for arm in arms:
                if panel=="SC":
                    for c in METRICS:
                        print("SC",arm,c,[int(sum(self.totals[s,arm,c][o] for s in names)) for o in ORDERS])
                    print("H15 single missing-row control",arm,self.control[arm])
                else:
                    print("SH",arm,[f"{float(sum(self.totals[s,arm,'landing'][o] for s in names)*100/720):.9f}"
                                    for o in ORDERS])
            if panel=="SH":
                for a,b in (("live","peer"),("joint","live")):
                    result = []
                    for o in ORDERS:
                        signed = [self.totals[s,a,"landing"][o]-self.totals[s,b,"landing"][o] for s in names]
                        result.append((o,f"{float(sum(signed)*100/720):+.9f}",sum(v>0 for v in signed),
                                       signed.count(0),sum(v<0 for v in signed)))
                    print("SH",a,b,result)
        digest = sha256()
        for s,block in sorted(self.full.items()):
            for key,line in sorted(block.items()):
                digest.update(canonical([s,*key,line]))
        print("Outcome digest",digest.hexdigest())


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--minutes",type=float,default=55)
    p.add_argument("--preview",action="store_true")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--pilot",action="store_true")
    mode.add_argument("--focus",action="store_true")
    p.add_argument("--detail",action="store_true")
    args = p.parse_args()
    timer = ReplayBudget(args.minutes,start=START,allow_acceptance=True)
    check = Check()
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            inputs = Original()
            inputs.sources(timer.check)
            panels = ("SH",) if args.focus else ("SC","SH")
            names = [s for panel in panels for s in sorted(inputs.config[panel]["splits"])]
        for name in names:
            if not args.pilot or name in ("SC01","SH01"):
                check.observe(timer,inputs,name,args.focus,args.pilot)
        with timer.batch():
            modules = inputs.sources(timer.check)
            print("Matched",len(modules),"original project modules against 030")
        if not args.pilot:
            folder = ROOT/(".work/round6/preview" if args.preview else "report")
            check.compare_positions(timer,inputs,args.focus)
            check.compare_exports(timer,folder,args.focus)
            with timer.batch():
                check.report(args.focus,args.detail)
    print("elapsed",round(monotonic()-START,3),"longest",round(timer.max_elapsed,3),
          "peak",working_set_peak())


if __name__=="__main__":
    main()
