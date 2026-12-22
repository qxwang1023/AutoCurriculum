"""Assemble a self-contained, bilingual page with only archived flight paths."""
from base64 import b64encode
import re
import zlib

from ..codec import canonical, hash_file, read_json


def illustrate(replay,steps,stride):
    """Post-hoc illustrations from the same eight reserved ranks in every split."""
    keep = {}
    def offer(key,rank,record):
        if key not in keep or rank>keep[key][0]:
            keep[key] = (rank,record)

    for s,group in replay.items():
        for k,methods in group["seeds"].items():
            for j,(b,_,state) in enumerate(group["starts"]):
                for tick in range(steps//stride,0,-1):
                    paths = {m:r["actions"][tick][j] for m,r in methods.items()}
                    def lands(text):
                        h,v,_ = state
                        for a in text:
                            v += int(a)-1
                            h += v
                        return h<=0 and v>=-1
                    ok = {m:lands(seq) for m,seq in paths.items()}
                    for key,a,z,positive in (("gain","uniform","adaptive",True),
                                             ("miss","uniform","adaptive",False),
                                             ("fuel","original","uniform",True),
                                             ("signal","static","adaptive",True)):
                        if ok[z]!=positive or ok[a]==positive:
                            continue
                        length = max(len(paths[a]),len(paths[z]))
                        common = sum(x==y for x,y in zip(paths[a],paths[z]))
                        target = steps if key!="signal" else 10000
                        priority = (tick*stride==target,b==4,state[0]>=10,4<=length<=10,
                                    length-common,-abs(tick*stride-target),state[0])
                        item = dict(split=s,seed=k,task=j,cp=tick,left=a,right=z)
                        offer(key,priority,item)
    if not keep:
        s = next(iter(replay))
        k = next(iter(replay[s]["seeds"]))
        offer("sample",(0,),dict(split=s,seed=k,task=0,cp=steps//stride,left="uniform",right="adaptive"))
    return {key:keep[key][1] for key in ("gain","miss","fuel","signal","sample") if key in keep}


def matched_assets(study):
    """Optional supplementary cohort. Never merge its rows into the S estimates."""
    if study is None:
        return None,{}
    folder = study/"runs/042"
    dest = study/"report"
    if not (folder/"scores.json").is_file() or not (dest/"matched.json").is_file():
        return None,{}
    summary = read_json(dest/"matched.json")
    hashes = summary["hashes"]
    expected = {"matched_"+key+".csv" for key in
                ("students","means","effects","buckets","checkpoints","exposure")}
    if (hashes["scores"]!=hash_file(folder/"scores.json") or
            hashes["lock"]!=hash_file(folder/"lock.json") or
            summary["config"]!=read_json(folder/"config.json") or set(summary["exports"])!=expected):
        raise ValueError("matched report differs from its registered source")
    compressed = {}
    for name,digest in summary["exports"].items():
        file = dest/name
        if hash_file(file)!=digest:
            raise ValueError("supplementary table differs: "+name)
        compressed[name] = b64encode(zlib.compress(file.read_bytes(),6)).decode("ascii")
    return summary,compressed


def safe_object(value):
    return canonical(value).decode("utf-8").replace("<","\\u003c").replace(">","\\u003e")


def page(root,payload,replay,stage,*,study=None):
    folder = root/"web"
    def asset(name):
        return (folder/name).read_text(encoding="utf-8")
    def unique(svg,letter):
        for tag in re.findall(r' id="([^"]+)"',svg):
            svg = svg.replace(f'id="{tag}"',f'id="{letter}-{tag}"')
            svg = svg.replace(f'#{tag}"',f'#{letter}-{tag}"').replace(f'#{tag})',f'#{letter}-{tag})')
        return svg
    def lane(letter):
        lander = asset("lander.svg")
        if letter=="B":
            for a,b in (("#fff0a5","#adfff1"),("#ffc263","#66e7ca"),("#d87842","#159d98"),
                        ("#c77441","#168981"),("#ffde89","#92fff2"),("#f3a84e","#4ad8be")):
                lander = lander.replace(a,b)
        return (asset("lane.html").replace("@@LETTER@@",letter)
                .replace("@@PAD@@",unique(asset("pad.svg"),letter))
                .replace("@@SHIP@@",unique(lander,letter)))
    cfg = payload["config"]
    extra,extra_files = matched_assets(study)
    data = dict(payload,replay=replay,examples=illustrate(replay,cfg["steps"],cfg["stride"]))
    attachments = {name:b64encode(zlib.compress((stage/name).read_bytes(),6)).decode("ascii")
                   for name in payload["exports"]}
    blocks = dict(CSS="\n".join(asset(n+".css") for n in ("style","multisplit","inspection","profile","origins")),
                  FILES=canonical(attachments).decode("ascii"),
                  ICONS=asset("icons.svg"),SKY=asset("scene.svg"),LEFT=lane("A"),RIGHT=lane("B"),
                  JS="\n".join(asset(n+".js") for n in ("pair_flight","split_plots","inspection","profile","origins","split_guide")),
                  ORIGINS=asset("origins.html"),
                  INSPECTION=asset("inspection.html"),
                  PROFILE=asset("profile.html"),MATCHED=safe_object(extra),ADDITIONAL=safe_object(extra_files),
                  DATA=safe_object(data))
    template = asset("multisplit.html")
    for tag,body in blocks.items():
        token = "@@"+tag+"@@"
        if template.count(token)!=1:
            raise ValueError("template must reference "+tag+" exactly once")
        template = template.replace(token,body)
    if "@@" in template:
        raise ValueError("unresolved template")
    return template.encode("utf-8")
