"""Count the student's observed rows while keeping unseen training IDs eligible."""
from .learner import classifier


class Rule:
    def __init__(self,sizes,spec):
        self.start=[[None]*n for n in sizes]
        self.visits={}
        self.group=classifier(spec["fuel"])
        self.width=spec["candidates"]
        self.stat=spec["stat"]
        if not 1<=self.width<=min(sizes) or self.stat not in ("visits","actions","weakest","coast"):
            raise ValueError("unrecognized breadth statistic or width")

    def suggest(self,bucket,spent,budget,rng):
        starts=self.start[bucket]
        # An ID has no coordinates until a real training flight has finished.
        menu=rng.sample(range(len(starts)),self.width)
        def rank(i):
            row=starts[i]
            if row is None:
                return -1
            counts=self.visits[row]
            if self.stat=="actions":
                return len(counts)/sum(1/(1+n) for n in counts)
            if self.stat=="weakest":
                return min(counts)
            if self.stat=="coast":
                return counts[0]
            return sum(counts)
        i=min(menu,key=rank)
        first=starts[i] is None
        return i,"unseen" if first else self.stat,[self.width,None if first else list(self.visits[starts[i]])]

    def observe(self,bucket,index,origin,actions,explored,won,start,budget):
        h,v,f=origin
        for offset,c in enumerate(actions):
            row=h,v,self.group(h,v,f)
            if offset==0:
                self.start[bucket][index]=row
            if row not in self.visits:
                self.visits[row]=[0]*(min(f,2)+1)
            a=int(c)
            self.visits[row][a]+=1
            f-=a
            v+=a-1
            h+=v
