"""Early review based on evidence along observed transitions, with no model access."""
from .learner import classifier


class Rule:
    def __init__(self,sizes,spec):
        self.origin=[[None]*n for n in sizes]
        self.visits={}
        self.edges={}
        self.backed=set()
        self.group=classifier(spec["fuel"])
        self.width=spec["candidates"]
        self.early=spec["until"]
        self.kind=spec["focus"]
        self.late=spec.get("late","coast")
        self.early_width=spec.get("early_candidates",self.width)
        if (not 1<=self.width<=min(sizes) or not 1<=self.early_width<=min(sizes)
                or self.kind not in ("next","missing","edge","balanced","known","coast")
                or self.late not in ("actions","coast")):
            raise ValueError("invalid early prioritization")

    def suggest(self,bucket,spent,budget,rng):
        starts=self.origin[bucket]
        early=spent<self.early
        w=self.early_width if early else self.width
        menu=rng.sample(range(len(starts)),w)
        def score(i):
            row=starts[i]
            if row is None:
                return -1
            counts=self.visits[row]
            if early:
                missing=row not in self.backed
                if self.kind=="missing" and missing:
                    return -2
                if self.kind=="known" and missing:
                    return -.5
                if self.kind=="balanced":
                    return len(counts)/sum(1/(n+1) for n in counts)
                if self.kind in ("next","edge") and missing:
                    # No hypothetical successors. Every edge comes from a realized path.
                    for nxt in self.edges.get(row,()):
                        if nxt in self.backed:
                            return -2
                    if self.kind=="edge":
                        return -.5
            if not early and self.late=="actions":
                return len(counts)/sum(1/(n+1) for n in counts)
            return counts[0]
        ix=min(menu,key=score)
        value=score(ix)
        return ix,"bridge" if early else self.late,[w,value]

    def observe(self,bucket,index,origin,actions,explored,won,start,budget):
        h,v,f=origin
        key=h,v,self.group(h,v,f)
        self.origin[bucket][index]=key
        for offset,digit in enumerate(actions):
            if key not in self.visits:
                self.visits[key]=[0]*(min(2,f)+1)
            a=int(digit)
            self.visits[key][a]+=1
            v+=a-1
            h+=v
            f-=a
            if start>=self.early:
                key=h,v,self.group(h,v,f)
                continue
            if offset==len(actions)-1:
                if won:
                    self.backed.add(key)
            else:
                successor=h,v,self.group(h,v,f)
                self.edges.setdefault(key,set()).add(successor)
                if successor in self.backed:
                    self.backed.add(key)
                key=successor
