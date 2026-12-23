"""Rebuild all R tables, then compose an offline page without replaying training."""
from base64 import b64encode
from pathlib import Path
from tempfile import TemporaryDirectory
import zlib

from ..codec import ROOT, atomic, canonical, hash_bytes, hash_file, read_json
from ..feedback.collect import packed
from ..feedback.report import escaped, print_summary, write_changed
from ..multi.exports import csv_bytes
from ..runtime import working_set_peak
from .collect import collect
from .sensitivity import diagnostics
from .sharing import geometry
from .tables import exports


def page(folder, payload, timer, web=None):
    assets = Path(web or ROOT/"web/practice")
    def load(name):
        source = assets/name
        if not source.exists() and name in ("sky.svg","icons.svg","flight.css","charts.css","responsive.css"):
            source = assets.parent/"feedback"/name
        return source.read_text(encoding="utf8")
    bundles = {}
    for name, digest in payload["exports"].items():
        timer.between()
        if Path(name).name != name or not name.startswith("practice_"):
            raise ValueError("unexpected data filename")
        content = (folder/name).read_bytes()
        if hash_bytes(content) != digest:
            raise ValueError("altered export "+name)
        if name.endswith(".csv"):
            bundles[name] = b64encode(zlib.compress(content,6)).decode("ascii")
    archive = read_json(folder/"practice_flights.json")
    if (archive["source"] != payload["hashes"]["scores"] or
            sorted(archive["streams"]) != list(payload["config"]["splits"])):
        raise ValueError("flight archive belongs to a different study")
    styles = "\n".join(load(n+".css") for n in ("flight","charts","responsive","practice"))
    values = dict(CSS=styles, DATA=escaped(payload), RECORDS=escaped(archive),
                  EXPORTS=escaped(bundles), SKY=load("sky.svg"), ICONS=load("icons.svg"),
                  JS="\n".join(load(n+".js") for n in ("base","flight","plots","inspect","errors","context","main")))
    template = load("index.html")
    for key, text in values.items():
        token = "@@"+key+"@@"
        if template.count(token) != 1:
            raise ValueError("missing page slot " + token)
        template = template.replace(token,text)
    return template.encode("utf8")


def build(timer, *, dest=None, web=None, html=True):
    dest = Path(dest or timer.root/"report")
    timer.between()
    dest.mkdir(exist_ok=True,parents=True)
    payload,rows,peers,origins,misses,streams,alignment = collect(timer)
    timer.between()
    payload["sensitivity"] = diagnostics(rows,peers,origins,misses,alignment,payload)
    geometry_rows,payload["sharing"]=geometry(payload["config"],timer.between)
    print_summary(payload)
    checks = {}
    with TemporaryDirectory(dir=dest,prefix=".build-practice-",suffix=".tmp") as tmp:
        stage = Path(tmp)
        def put(name, body):
            timer.between()
            checks[name] = hash_bytes(body)
            atomic(stage/name,body)

        for label,records in exports(rows,peers,origins,misses,alignment,payload):
            put("practice_"+label+".csv",csv_bytes(records))
        put("practice_bins.csv",csv_bytes(iter(geometry_rows)))
        series = {m:[[r["split"],r["seed"],r["auc"],r["end"],r["strict"]] for r in group]
                  for m,group in rows.items()}
        packet = dict(source=payload["hashes"]["scores"],streams=streams,peers=peers,
                      students=series,misses=packed(misses),alignment=alignment,geometry=packed(geometry_rows))
        put("practice_flights.json",canonical(packet)+b"\n")
        payload["exports"] = checks.copy()
        put("practice.json",canonical(payload)+b"\n")
        if html:
            put("practice.html",page(stage,read_json(stage/"practice.json"),timer,web))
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
    payload = read_json(folder/"practice.json")
    if hash_file(timer.root/"runs/121/scores.json") != payload["hashes"]["scores"]:
        raise ValueError("report does not match the score archive")
    output = page(folder,payload,timer,web)
    timer.between()
    write_changed(Path(dest or folder/"practice.html"),output)
    print("Offline page",len(output),"bytes",hash_bytes(output))
