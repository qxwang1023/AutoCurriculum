"""Reduced ordered decision diagrams for simultaneous physical-tick priorities."""
from collections import Counter
from functools import lru_cache

from tools.orders_reference import ensure

ORDERS = ("012","021","102","120","201","210")
END = 25
TOTAL = 6**24


class SizeLimit(ValueError):
    pass


class Diagram:
    """Six ordered edges per relevant tick, integer-valued leaves."""
    def __init__(self,guard,limit=160000):
        self.guard = guard
        self.nodes = []
        self.unique = {}
        self.limit = limit

    def _new(self,key):
        if key not in self.unique:
            n = len(self.nodes)
            if n>=self.limit:
                raise SizeLimit("decision size bound")
            if not n%256:
                self.guard()
            self.unique[key] = n
            self.nodes.append(key)
        return self.unique[key]

    def constant(self,value):
        ensure(type(value) is int,"noninteger leaf")
        return self._new((END,value))

    def branch(self,t,children):
        vs = tuple(children)
        ensure(1<=t<END and len(vs)==6 and
               all(0<=v<len(self.nodes) and self.nodes[v][0]>t for v in vs),"bad tick")
        return vs[0] if min(vs)==max(vs) else self._new((t,vs))

    def expand(self,k,t):
        level,payload = self.nodes[k]
        ensure(t<=level and t<END,"passed a decision tick")
        return payload if t==level else (k,)*6

    def evaluate(self,k,orders):
        ensure(len(orders)==24 and all(0<=j<6 for j in orders),"bad priority sequence")
        while True:
            level,payload = self.nodes[k]
            if level==END:
                return payload
            k = payload[orders[level-1]]

    def fixed(self,k):
        return tuple(self.evaluate(k,(j,)*24) for j in range(6))

    def support(self,k):
        stack,seen,ticks = [k],set(),set()
        while stack:
            p = stack.pop()
            if p in seen:
                continue
            seen.add(p)
            if not len(seen)%512:
                self.guard()
            t,payload = self.nodes[p]
            if t<END:
                ticks.add(t)
                stack.extend(payload)
        return ticks

    def weighted(self,items,bias=0):
        """Sum effects at common priority indices, collecting constant terms."""
        work = 0

        def norm(pairs,scalar):
            result = Counter()
            for p,v in pairs:
                t,data = self.nodes[p]
                if t==END:
                    scalar += data*v
                else:
                    result[p] += v
            return tuple(sorted((p,v) for p,v in result.items() if v)),scalar

        @lru_cache(maxsize=24000)
        def apply(group,scalar):
            nonlocal work
            work += 1
            if work%128==0:
                self.guard()
            if work>self.limit*4:
                raise SizeLimit("composition work bound")
            if not group:
                return self.constant(scalar)
            t = min(self.nodes[p][0] for p,_ in group)
            updated = [(self.expand(p,t),v) for p,v in group]
            return self.branch(t,(apply(*norm(((children[j],v) for children,v in updated),scalar))
                                  for j in range(6)))

        try:
            return apply(*norm(items,bias))
        finally:
            apply.cache_clear()

    def transform(self,k,fn):
        @lru_cache(maxsize=None)
        def apply(p):
            t,payload = self.nodes[p]
            if t==END:
                return self.constant(fn(payload))
            return self.branch(t,map(apply,payload))

        try:
            return apply(k)
        finally:
            apply.cache_clear()

    def law(self,k):
        """Every tick contributes six possibilities, even an irrelevant tick."""
        frontier = {k:1}
        for t in range(1,END):
            next_layer = Counter()
            for i,(p,n) in enumerate(frontier.items()):
                if i%512==0:
                    self.guard()
                if self.nodes[p][0]==t:
                    for child in self.expand(p,t):
                        next_layer[child] += n
                else:
                    ensure(self.nodes[p][0]>t,"skipped active tick")
                    next_layer[p] += 6*n
            frontier = next_layer
        values = Counter()
        for p,n in frontier.items():
            level,v = self.nodes[p]
            ensure(level==END,"nonterminal node")
            values[v] += n
        ensure(sum(values.values())==TOTAL,"incorrect mass")
        return values

    def first(self,k,test,*,switches=True):
        """Earliest satisfying string, optionally minimizing the number of switches first."""
        count = 0

        @lru_cache(maxsize=None)
        def solve(p,t,prior):
            nonlocal count
            count += 1
            if count%256==0:
                self.guard()
            if count>=200000:
                raise SizeLimit("witness work bound")
            level,data = self.nodes[p]
            if level==END:
                if not test(data):
                    return None
                return (0,((prior if prior>=0 and switches else 0),)*(END-t))
            best = None
            for j,q in enumerate(self.expand(p,t)):
                child = solve(q,t+1,j if switches else -1)
                if child is None:
                    continue
                n,tail = child
                trial = (n+int(prior>=0 and j!=prior),(j,)+tail)
                if best is None or trial<best:
                    best = trial
            return best

        try:
            found = solve(k,1,-1)
            if found is None:
                return None
            changes,s = found
            ensure(test(self.evaluate(k,s)),"witness has wrong outcome")
            if switches:
                ensure(sum(a!=b for a,b in zip(s,s[1:]))==changes,"switch count")
            return s
        finally:
            solve.cache_clear()


def flight(diagram,read,origin):
    """A per-launch state recursion. Only completed decision diagrams are shared."""
    visited = 0

    @lru_cache(maxsize=None)
    def node(t,h,v,f):
        nonlocal visited
        visited += 1
        if not visited%512:
            diagram.guard()
        if visited>50000:
            raise SizeLimit("state work bound")
        m = read((h,v,f))
        ensure(type(m) is int and 0<=m<2**(1+min(2,f)),"mask invalid for remaining fuel")
        allowed = {str(a) for a in range(1+min(f,2)) if not m or m>>a&1}
        branches = {}
        for x in sorted(allowed):
            a = int(x)
            speed = v-1+a
            height = h+speed
            if height<1:
                branches[x] = diagram.constant(int(speed>=-1))
            elif height>40 or t==24:
                branches[x] = diagram.constant(0)
            else:
                branches[x] = node(t+1,height,speed,f-a)
        return diagram.branch(t,(branches[next(a for a in order if a in allowed)] for order in ORDERS))

    try:
        return node(1,*origin)
    finally:
        node.cache_clear()
