"""Rebuild the feedback study exclusively from committed observations."""
from base64 import b64encode
from pathlib import Path
from tempfile import TemporaryDirectory
import zlib

from ..codec import ROOT, atomic, canonical, hash_bytes, hash_file, read_json
from ..multi.exports import csv_bytes
from ..runtime import working_set_peak
from .collect import collect, packed
from .sensitivity import diagnostics
from .tables import exports


def write_changed(path, data):
    if not path.exists() or hash_file(path) != hash_bytes(data):
        atomic(path,data)


def escaped(obj):
    return canonical(obj).decode("utf-8").replace("<","\\u003c").replace(">","\\u003e")


def page(folder, payload, timer, web=None):
    assets = Path(web or ROOT/"web/feedback")
    def load(name):
        return (assets/name).read_text(encoding="utf8")
    bundles = {}
    for name, digest in payload["exports"].items():
        timer.between()
        if Path(name).name != name or not name.startswith("feedback_"):
            raise ValueError("unexpected data filename")
        content = (folder/name).read_bytes()
        if hash_bytes(content) != digest:
            raise ValueError("altered export "+name)
        if name.endswith(".csv"):
            bundles[name] = b64encode(zlib.compress(content,6)).decode("ascii")
    archive = read_json(folder/"feedback_flights.json")
    if (archive["source"] != payload["hashes"]["scores"] or
            sorted(archive["streams"]) != list(payload["config"]["splits"])):
        raise ValueError("flight archive belongs to a different study")
    styles = "\n".join(load(n+".css") for n in ("flight","charts","responsive"))
    values = dict(CSS=styles, DATA=escaped(payload), RECORDS=escaped(archive),
                  EXPORTS=escaped(bundles), SKY=load("sky.svg"), ICONS=load("icons.svg"),
                  JS="\n".join(load(n+".js") for n in ("base","flight","plots","inspect","errors","main")))
    template = load("index.html")
    for key, text in values.items():
        token = "@@"+key+"@@"
        if template.count(token) != 1:
            raise ValueError("missing page slot " + token)
        template = template.replace(token,text)
    return template.encode("utf8")


def print_summary(data):
    for name in data["config"]["order"]:
        row = data["table"][name]
        print(name, *(f"{k}={row[k]['mean']:.7f}" for k in ("auc","end","strict","b5")),
              row["counts"])
    for left,right,metric in data["plan"]["primary"]:
        x = data["effects"][left+"-"+right][metric]
        print(left, right, metric, f"{x['mean']:+.7f} [{x['adjusted_low']:+.7f}, "
              f"{x['adjusted_high']:+.7f}]", x["positive"],x["ties"],x["negative"], x["verdict"])
    for name,match in data["match"].items():
        print("Exposure",name,match["adequate"],*(round(match[k][p],7)
              for k in ("draw","step") for p in ("mean_tv","max_gap")))
    print("Decisions",data["verdict"])


def build(timer, *, dest=None, web=None, html=True):
    dest = Path(dest or timer.root/"report")
    timer.between()
    dest.mkdir(exist_ok=True,parents=True)
    payload,rows,peers,origins,misses,streams = collect(timer)
    timer.between()
    payload["sensitivity"] = diagnostics(rows,peers,origins,misses,payload["config"])
    print_summary(payload)
    checks = {}
    with TemporaryDirectory(dir=dest,prefix=".build-",suffix=".tmp") as tmp:
        stage = Path(tmp)
        def put(name, body):
            timer.between()
            checks[name] = hash_bytes(body)
            atomic(stage/name,body)

        for label,records in exports(rows,peers,origins,misses,payload):
            put("feedback_"+label+".csv",csv_bytes(records))
        series = {m:[[r["split"],r["seed"],r["auc"],r["end"],r["strict"]] for r in group]
                  for m,group in rows.items()}
        packet = dict(source=payload["hashes"]["scores"],streams=streams,peers=peers,
                      students=series,misses=packed(misses))
        put("feedback_flights.json",canonical(packet)+b"\n")
        payload["exports"] = checks.copy()
        put("feedback.json",canonical(payload)+b"\n")
        if html:
            put("feedback.html",page(stage,read_json(stage/"feedback.json"),timer,web))
        for name, digest in checks.items():
            timer.between()
            if hash_file(stage/name) != digest:
                raise ValueError("incorrect staged report "+name)
        timer.between()
        for name, digest in checks.items():
            if not (dest/name).exists() or hash_file(dest/name) != digest:
                (stage/name).replace(dest/name)
    print("Built",len(checks),"files. Peak MiB",round((working_set_peak() or 0)/2**20,1))
    return payload


def render(timer, *, folder=None, web=None, dest=None):
    timer.between()
    folder = Path(folder or timer.root/"report")
    payload = read_json(folder/"feedback.json")
    if hash_file(timer.root/"runs/081/scores.json") != payload["hashes"]["scores"]:
        raise ValueError("report does not match the score archive")
    output = page(folder,payload,timer,web)
    timer.between()
    write_changed(Path(dest or folder/"feedback.html"),output)
    print("Offline page",len(output),"bytes",hash_bytes(output))
