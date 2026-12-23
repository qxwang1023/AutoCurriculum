"""All legal greedy maximizers at every checkpoint, including ties and empty rows."""
from base64 import b64decode, b64encode
from math import isfinite
import zlib

from ..evaluation import score
from ..multi.failure import diagnose_path
from ..practice.decode import fuel_key

STEPS = tuple(range(0,40001,2000))


def encode_key(h,v,g):
    if not (1<=h<=40 and -32<=v<=31 and 0<=g<=5):
        raise ValueError("invalid 089 row")
    return (h<<9) + ((v+32)<<3) + g


def winners(group,scores):
    legal=scores[:min(3,group+1)]
    if len(scores)!=3 or not all(map(isfinite,scores)):
        raise ValueError("invalid values at a checkpoint")
    top=max(legal)
    return sum(1<<a for a,x in enumerate(legal) if x==top)


def pack(frames):
    """Delta-code sorted state IDs, followed by nonzero changes in greedy masks."""
    rows={}
    for j,(frame,step) in enumerate(zip(frames,STEPS,strict=True)):
        if frame["step"]!=step or (step==0 and frame["q"]):
            raise ValueError("missing or altered checkpoint")
        for h,v,g,*values in frame["q"]:
            key=encode_key(h,v,g)
            series=rows.setdefault(key,bytearray(len(STEPS)))
            if series[j]:
                raise ValueError("duplicate row")
            series[j]=winners(g,values)
        if len(rows)!=len(frame["q"]):
            raise ValueError("allocated row disappeared")
    block=bytearray()
    previous=0
    for key,series in sorted(rows.items()):
        jumps,rest=divmod(key-previous,255)
        block.extend([255]*jumps)
        block.append(rest)
        previous=key
        last=0
        for j in range(1,len(STEPS)):
            if series[j]!=series[j-1]:
                block.append(8*(j-last)+series[j])
                last=j
        block.append(0)
    return b64encode(zlib.compress(block,9)).decode("ascii")


def unpack(text):
    data=zlib.decompress(b64decode(text,validate=True))
    frames=[{} for _ in STEPS]
    pos=key=0
    while pos<len(data):
        old=key
        while pos<len(data) and data[pos]==255:
            key+=255
            pos+=1
        if pos==len(data):
            raise ValueError("incomplete row ID")
        key+=data[pos]
        pos+=1
        item=(key>>9,((key>>3)&63)-32,key&7)
        if key<=old or key!=encode_key(*item):
            raise ValueError("out of order row")
        prev=mask=0
        while pos<len(data) and data[pos]:
            gap,m=divmod(data[pos],8)
            pos+=1
            end=prev+gap
            if not (gap and end<len(STEPS) and 0<m<(1<<min(3,item[2]+1)) and mask!=m):
                raise ValueError("invalid change in policy")
            if mask:
                for t in range(prev,end):
                    frames[t][item]=mask
            prev,mask=end,m
        if pos==len(data) or not mask:
            raise ValueError("incomplete policy")
        pos+=1
        for t in range(prev,len(STEPS)):
            frames[t][item]=mask
    return frames


def verify(frames,text):
    """Independently compare every decoded set of maximizers to full-precision Q."""
    for frame,decoded in zip(frames,unpack(text),strict=True):
        if len(decoded)!=len(frame["q"]):
            raise ValueError("policy row count")
        for h,v,g,*scores in frame["q"]:
            choices=range(min(g,2)+1)
            expected=[a for a in choices if all(scores[a]>=scores[b] for b in choices)]
            recorded=decoded[h,v,g]
            if expected!=[a for a in range(3) if recorded&(1<<a)]:
                raise ValueError("lossy greedy policy")


class Frozen:
    def __init__(self,key,frame):
        self.key=key
        self.frame=frame

    def mask(self,state):
        h,v,f=state
        return self.frame.get((h,v,self.key(h,v,f)),0)

    def greedy(self,state):
        value=self.mask(state)
        return 0 if value<=1 else (value&-value).bit_length()-1


def evaluate(student,groups,shift,rule,guard):
    """No optimizer or teacher involved. Consume saved decisions once."""
    group=fuel_key(rule)
    curve=[]
    for tick,frame in zip(STEPS,unpack(student["policy"]),strict=True):
        guard()
        policy=Frozen(group,frame)
        traces=[] if tick==40000 else None
        curve.append(dict(step=tick,bits=score(policy,groups,traces=traces)))
    errors=[]
    for b,flags in enumerate(curve[-1]["bits"]):
        for i,flag in enumerate(flags):
            if flag=="1":
                continue
            path=traces[b][i]
            event=diagnose_path(groups[b][i],path)
            first=event["first_irreversible"]
            item=event["trace"][first-1]
            state=item["before"]
            mask=policy.mask(state)
            kind="unvisited" if not mask else "tie" if mask.bit_count()>1 else "strict"
            if policy.greedy(state)!=item["thrust"]:
                raise ValueError("inconsistent error record")
            errors.append(dict(b=b,i=i,kind=kind,mask=mask,path=path,first=first,state=list(state),
                               action=item["thrust"],possible=item["feasible"]))
    return dict(curve=curve,errors=errors,shift=score(policy,shift))
