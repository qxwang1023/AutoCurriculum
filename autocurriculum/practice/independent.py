"""Independent verification of the practice rule from completed training paths."""
from collections import Counter, defaultdict

from ..codec import fingerprint
from ..feedback.witness import Witness
from .decode import fuel_key, recover


class Independent(Witness):
    """Rebuild row, action and outcome evidence. Never call a live teacher."""

    def __init__(self,cfg,job,sizes,tape=None):
        super().__init__(cfg,job,sizes,tape)
        self.row=fuel_key(self.arm["fuel"])
        self.count=defaultdict(Counter)
        self.success=set()
        self.links=defaultdict(set)
        self.first_tick=0
        self.observations=[]
        self.good_coasts={}
        self.latest={}
        self.extensions=Counter()
        self.minimum={}
        self.launch_fuel={}
        self.reasons=Counter()

    def draw(self,tick,b,i,k):
        self.first_tick=tick
        self.observations=[]
        super().draw(tick,b,i,k)
        if self.mode=="live":
            phase="early" if tick<self.spec.get("until",0) else "late"
            reason="fresh"
            if self.most_recent:
                reason=next(item[3] for item in self.most_recent if item[0]==i)
            self.reasons[phase+"_"+reason]+=1

    def action(self,tick,h,v,f,a,row):
        explored=self.explored
        super().action(tick,h,v,f,a,row)
        if self.mode=="live":
            self.observations.append(((h,v,self.row(h,v,f)),a,f,self.explored>explored))

    def finish(self,b,i,won):
        if self.mode!="live":
            return
        events=self.observations
        self.by_origin[b][i]=events[0][0]
        self.launch_fuel[b,i]=events[0][2]
        for j,(key,action,f,explored) in enumerate(events):
            self.count[key][action]+=1
            if not explored:
                self.latest[key]=action
            if self.spec["kind"]=="reserve":
                if key not in self.minimum or self.minimum[key]>f:
                    self.minimum[key]=f
            if self.spec["kind"] in ("economy","combined"):
                if action==0:
                    previous=self.good_coasts.get(key,False)
                    self.good_coasts[key]=won if self.spec["condition"]=="recent" else previous or won
            if self.first_tick<self.spec.get("until",0):
                if j+1<len(events):
                    target=events[j+1][0]
                    self.links[key].add(target)
                    if target in self.success:
                        self.success.add(key)
                elif won:
                    self.success.add(key)

    def evaluate_candidate(self,key,tick):
        if key is None:
            return [],-1
        spec=self.spec
        width=min(key[2]+1,3)
        n=[self.count[key][a] for a in range(width)]
        if spec["kind"]=="breadth":
            metric=spec["stat"]
        elif spec["kind"] in ("bridge","economy","frontier","reserve","combined"):
            early=tick<spec["until"]
            mode=spec["focus"]
            metric=spec.get("late","coast")
            if early:
                metric="actions" if mode=="balanced" else "coast"
                if key not in self.success:
                    if mode=="missing" or (mode in ("next","edge") and self.success.intersection(self.links[key])):
                        return n,-2
                    if mode in ("edge","known"):
                        return n,-.5
            elif spec["kind"] in ("economy","combined"):
                burn=self.latest.get(key,0)>0
                coast=self.good_coasts.get(key,False)
                condition=spec["condition"]
                if not ((coast or condition=="costly") and (burn or condition=="any")):
                    return n,spec["gain"]*n[0]
        else:
            raise ValueError("no independent reviewer for this method")
        if metric=="visits":
            value=sum(n)
        elif metric=="weakest":
            value=min(n)
        elif metric=="actions":
            value=width/sum(1/(v+1) for v in n)
        elif metric=="coast":
            value=n[0]
        else:
            raise ValueError("unrecognized count statistic")
        return n,value

    def review(self,tick,b):
        spec=self.spec
        early=tick<spec.get("until",0)
        width=spec.get("early_candidates",spec["candidates"]) if early else spec["candidates"]
        choices=self.sample.sample(range(self.sizes[b]),width)
        items=[]
        for index in choices:
            key=self.by_origin[b].get(index)
            counts,rank=self.evaluate_candidate(key,tick)
            if spec["kind"]=="reserve" and not early and counts:
                higher=self.launch_fuel[b,index]>self.minimum[key]
                coast=spec.get("when")=="burn" and self.latest.get(key,0)==0
                if higher or coast:
                    rank*=spec["factor"]
            cue="counts"
            if not counts:
                cue="unseen"
            elif early and rank==-2:
                cue="link" if spec.get("focus")!="missing" else "unbacked"
            elif (not early and spec["kind"] in ("economy","combined") and
                  self.latest.get(key,0)>0 and self.good_coasts.get(key,False)):
                cue="conflict"
            items.append([index,counts,rank,cue])
        self.most_recent=items
        ix,counts,score,_=min(items,key=lambda row:row[2])
        if spec["kind"]=="breadth":
            return ix,spec["stat"] if counts else "unseen",[width,counts or None]
        if spec["kind"] in ("economy","reserve","combined") and not early:
            return ix,"reserve" if spec["kind"]=="reserve" else "economy",[width,score]
        if spec["kind"] in ("frontier","reserve","combined") and tick<spec["search"] and score!=-2:
            options=[]
            for j,key in self.by_origin[b].items():
                if key in self.success or self.links[key].isdisjoint(self.success):
                    continue
                if "limit" not in spec or self.extensions[key]<spec["limit"]:
                    options.append(((j-ix)%self.sizes[b],j,key))
            if options:
                offset,other,key=min(options)
                self.extensions[key]+=1
                self.most_recent.append([other,*self.evaluate_candidate(key,tick),"extension"])
                return other,"frontier",[width,-2,ix,offset]
        return ix,"bridge" if early else spec.get("late","coast"),[width,score]


def inspect(cfg,job,info,stamp,tasks,tape,guard):
    raw=info["raw"]
    if (job[1]!=raw["seed"] or job[2]!=raw["method"] or
            stamp["tape"]!=(fingerprint(tape) if tape is not None else None)):
        raise ValueError("wrong student or donor")
    review=Independent(cfg,job,list(map(len,tasks)),tape)
    recover(cfg,tasks,info,stamp,guard,review)
    if review.mode=="live" and sum(review.reasons.values())!=len(raw["records"]):
        raise ValueError("incomplete teaching reasons")
    return dict(frames=len(raw["snapshots"]),steps=raw["steps"],counts=dict(review.stats),
                reasons=dict(review.reasons),
                q=fingerprint(info["q_hashes"]),explored=review.explored,
                evidence=review.view if review.mode=="live" else None)
