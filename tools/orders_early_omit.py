"""Renormalization checks for omissions at one archived checkpoint."""
from collections import Counter, defaultdict
from fractions import Fraction as Q
from math import lcm
from tools.orders_reference import ensure

WIDTHS = (107,89,71,53,35)
L = lcm(*WIDTHS)
WEIGHTS = tuple(L//w for w in WIDTHS)
BASE = (0,)*6


def plus(x, y):
    return tuple(a+b for a,b in zip(x,y,strict=True))


def combine(rows):
    return tuple(map(sum,zip(*rows,strict=True)))


def change_bucket(total, launch, width):
    """One start removed for all twenty students in this bucket."""
    ensure(width>=2,"cannot remove the whole bucket")
    return tuple(Q(L*(a-width*b),width*(width-1))
                 for a,b in zip(total,launch,strict=True))


def change_dyad(total, dyad):
    """20/18 times the remaining score, expressed as a change to the original sum."""
    return tuple(Q(a-10*b,9) for a,b in zip(total,dyad,strict=True))


class Omission:
    def __init__(self):
        self.partition = {}
        self.dyads = {}
        self.starts = defaultdict(lambda: BASE)
        self.slots = 0

    def put(self,name,seeds,starts,students,locations):
        ensure(name not in self.partition and len(students)==len(seeds)==20 and
               len(set(seeds))==20 and len(locations)==355,"incomplete omission inputs")
        full = combine(students)
        self.partition[name] = full
        for i in range(0,20,2):
            dyad = plus(students[i],students[i+1])
            delta = change_dyad(full,dyad)
            self.dyads[name,seeds[i],seeds[i+1]] = delta
            check = combine(students[:i]+students[i+2:])
            ensure(plus(full,delta)==tuple(Q(20*x,18) for x in check),"paired deletion")
        total = BASE
        for b,(bucket,n) in enumerate(zip(starts,WIDTHS,strict=True)):
            ensure(len(bucket)==n,"changed width")
            rows = [locations[b,i] for i in range(n)]
            sums = combine(rows)
            total = plus(total,tuple(x*WEIGHTS[b] for x in sums))
            for i,point in enumerate(bucket):
                delta = change_bucket(sums,rows[i],n)
                remaining = combine(rows[:i]+rows[i+1:])
                ensure(all(v+Q(L*old,n)==Q(L*new,n-1)
                           for v,old,new in zip(delta,sums,remaining,strict=True)), "bucket deletion")
                self.starts[tuple(point)] = plus(self.starts[tuple(point)],delta)
                self.slots += 1
        ensure(total==full,"paired student and start totals differ")

    def summary(self,guard):
        ensure((len(self.partition),len(self.dyads),self.slots)==(36,360,12780),
               "omission coverage")
        total = combine(self.partition.values())
        omitted = {k:tuple(-x for x in v) for k,v in self.partition.items()}
        for kind,values,n in (("partition",omitted,35), ("dyad",self.dyads,36),
                              ("launch",self.starts,36)):
            guard()
            patterns = Counter()
            lo, hi = [None]*6, [None]*6
            for k,(key,delta) in enumerate(values.items()):
                if k%256==0:
                    guard()
                diff = plus(total,delta)
                patterns["".join("+" if x>0 else "-" if x<0 else "0" for x in diff)] += 1
                for j,x in enumerate(diff):
                    if lo[j] is None or x<lo[j][0]:
                        lo[j] = x,key
                    if hi[j] is None or x>hi[j][0]:
                        hi[j] = x,key
            cross = sum(v for p,v in patterns.items() if "+" in p and "-" in p)
            ensure(sum(patterns.values())==len(values),"omission counts")
            print(kind,"mixed signs",cross,"of",len(values),dict(sorted(patterns.items())))
            for j,(a,b) in enumerate(zip(lo,hi,strict=True)):
                print(kind,j,"min and max pp",*(f"{float(Q(x[0],n*L)):+.9f}" for x in (a,b)),
                      "at",a[1],b[1])
        return total
