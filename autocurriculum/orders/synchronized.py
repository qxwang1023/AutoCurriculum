"""Descriptive, synchronized fresh-order results for the final SH policies.

The separate decision-diagram audit found that three ticks suffice on this
particular roster. Check this for every reachable suffix before representing
the distribution with 6**3 equal-mass rows. Never generalize it to earlier
policies or use it to truncate a trajectory.
"""
from collections import Counter
from fractions import Fraction

from ..world import HORIZON, step
from .flight import ORDERS, TABLES, eligible
from .paired import PAIRS, SCALE, WEIGHTS, indices, require
from .uniform import DEN, POWERS, Value

TICKS = 3
SIZE = 6**TICKS
CONSTANT = tuple(j*(SIZE-1)//5 for j in range(6))


def vector(policy, start, guard):
    """Landing under every prefix. A free suffix must have zero or unit probability."""
    value = Value(policy,guard)

    def solve(state,t):
        left = HORIZON-t
        num = value(state,left)
        if num==0 or num==POWERS[left]:
            return bytes([int(num>0)]) * 6**(TICKS-t)
        require(t<TICKS, "landing still depends on a later priority")
        mask = policy.mask(state)
        tail = {}
        for a in eligible(mask,state[2]):
            after,_,end = step(state,a,left)
            if end:
                tail[a] = bytes([int(end=="soft")]) * 6**(TICKS-t-1)
            else:
                tail[a] = solve(after,t+1)
        f = min(2,state[2])
        return b"".join(tail[TABLES["both",o][f][mask]] for o in ORDERS)

    return solve(start,0)


def decode(position):
    require(type(position) is int and 0<=position<SIZE, "prefix number")
    return [ORDERS[position//36],ORDERS[position//6%6],ORDERS[position%6]]


def depends(bits):
    """All coordinates whose replacement can change the binary outcome."""
    require(len(bits)==SIZE,"incomplete tick pattern")
    return "".join(str(t) for t,step in enumerate((36,6,1),1)
                   if any(h!=bits[k-k//step%6*step] for k,h in enumerate(bits)))


def separation(x,y):
    """Report every outcome pair that no whole-order deployment gives here."""
    require(len(x)==len(y)==SIZE, "incomplete landing vector")
    fixed = {(x[j],y[j]) for j in CONSTANT}
    all_pairs = Counter(zip(x,y,strict=True))
    for pair in sorted(set(all_pairs)-fixed):
        def switches(k):
            a,b,c = decode(k)
            return (a!=b)+(b!=c), k
        selected = min((i for i,v in enumerate(zip(x,y,strict=True)) if v==pair),key=switches)
        yield dict(at=selected, pair=list(pair), multiplicity=all_pairs[pair],
                   mass=str(Fraction(all_pairs[pair],SIZE)))


def compress(rows):
    """Columns with equal paired sums in *every* partition share one representation."""
    require(len(rows)==36 and all(len(v)==SIZE for v in rows),"partition table")
    ids = {}
    slots = []
    for column in zip(*rows,strict=True):
        slots.append(ids.setdefault(column,len(ids)))
    return dict(index=slots,columns=[list(x) for x in ids])


class Synchronized:
    """Reduce flexible starts and retain all original counts for the unchanged starts."""
    def __init__(self):
        self.pending = {}
        self.splits = {}
        self.examples = {a+"-"+b:[] for a,b in PAIRS}
        self.both = Counter()
        self.patterns = {}
        self.third = []

    def add(self,member,start,bucket,index,v,hits,guard):
        require(len(hits)==6 and 0<=v<=DEN,"incorrect synchronization data")
        if v in (0,DEN):
            require(all(k==int(v!=0) for k in hits),"deterministic probability")
            return
        guard()
        bits = vector(member.policy(),start,guard)
        require(len(bits)==SIZE and [bits[j] for j in CONSTANT]==list(hits),"six fixed landings")
        require(sum(bits)*POWERS[HORIZON-TICKS]==v,"conditional fresh probability")
        require(set(hits)=={0,1},"fresh-only indicator requires more paired records")
        key = (member.split,member.seed,bucket,index,tuple(start))
        row = self.pending.setdefault(key,{})
        require(member.arm not in row,"duplicate student and start")
        pattern = depends(bits)
        require(pattern,"fractional outcome with no dependence")
        self.patterns.setdefault(member.arm,Counter())[pattern] += 1
        if "3" in pattern:
            j = next(k for k,v in enumerate(bits) if v!=bits[k-k%6])
            self.third.append(dict(split=member.split,arm=member.arm,seed=member.seed,
                                   bucket=bucket+1,index=index,origin=list(start),
                                   first=j-j%6,second=j,hits=[bits[j-j%6],bits[j]]))
        row[member.arm] = bits

    def include(self,name,records,law):
        require(name.startswith("SH") and name not in self.splits,"split identity")
        data = {}
        for arm,record in records.items():
            fixed = [sum(n*w for n,w in zip(record["hits"][j],WEIGHTS,strict=True))
                     for j in indices("both")]
            values = [fixed[0]]*SIZE
            n = 0
            for (split,seed,b,i,start),paths in self.pending.items():
                require(split==name,"mixed launch groups")
                if arm not in paths:
                    continue
                n += 1
                bits = paths[arm]
                for k,h in enumerate(bits):
                    values[k] += (h-bits[0])*WEIGHTS[b]
            require(n==law[arm]["fractional"] and
                    sum(values)*POWERS[HORIZON-TICKS]==law[arm]["scores"][0],
                    "synchronized support and mean")
            require([values[j] for j in CONSTANT]==fixed,"fixed priorities disagree")
            data[arm] = values
        self.splits[name] = data
        for (split,seed,b,i,start),paths in sorted(self.pending.items()):
            for a,other in PAIRS:
                if a not in paths or other not in paths:
                    continue
                label = a+"-"+other
                self.both[label] += 1
                for example in separation(paths[a],paths[other]):
                    self.examples[label].append(dict(split=split,seed=seed,bucket=b+1,
                                                     index=i,origin=list(start),**example))
        self.pending.clear()

    def result(self,registered):
        names = sorted(self.splits)
        require(not self.pending and names==[f"SH{i:02d}" for i in range(1,37)],"incomplete SH coverage")
        comparisons = {}
        for a,b in PAIRS:
            label = a+"-"+b
            grid = [[x-y for x,y in zip(self.splits[name][a],self.splits[name][b],strict=True)]
                    for name in names]
            mean = Fraction(sum(map(sum,grid)),SIZE*36*20*SCALE)
            require(mean==Fraction(registered[label]["delta"]), "wrong paired mean")
            comparisons[label] = dict(**compress(grid), examples=self.examples[label],
                                      variable_pairs=self.both[label])
        return dict(post_hoc=True,scope="both",panel="SH",steps=40000,ticks=TICKS,
                    priorities=list(ORDERS),splits=names,comparisons=comparisons,
                    patterns=self.patterns,third=self.third)
