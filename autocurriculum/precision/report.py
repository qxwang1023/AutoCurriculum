"""Offline Z reporting. Rebuilds from saved observations without policy execution."""
from base64 import b64encode
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import zlib

from ..codec import atomic,canonical,hash_bytes,hash_file,read_json
from ..feedback.report import escaped,print_summary,write_changed
from ..multi.exports import csv_bytes
from ..runtime import working_set_peak
from .collect import collect
from .tables import exports


def archive(folder, view, timer):
    """One reproducible, self-contained download for browsers limiting bursts."""
    output=BytesIO()
    with ZipFile(output,"w") as bundle:
        for name in sorted([*view["exports"],"precision.json"]):
            timer.between()
            payload=(folder/name).read_bytes()
            if name=="precision.json" and payload!=canonical(view)+b"\n":
                raise ValueError("summary differs from rendered study")
            info=ZipInfo(name)
            info.create_system=0
            bundle.writestr(info,payload,compress_type=ZIP_DEFLATED)
    return b64encode(output.getvalue()).decode("ascii")


def page(folder,view,timer):
    web=timer.root/"web/precision"
    def read(name):
        return (web/name).read_text(encoding="utf8")
    files={}
    for name,digest in view["exports"].items():
        timer.between()
        if Path(name).name!=name or not name.startswith("precision_") or hash_file(folder/name)!=digest:
            raise ValueError("unverified Z report asset "+name)
        if name.endswith(".csv"):
            files[name]=b64encode(zlib.compress((folder/name).read_bytes(),6)).decode("ascii")
    packet=read_json(folder/"precision_outcomes.json")
    if packet["source"]!=view["hashes"]["scores"] or list(packet["streams"])!=list(view["config"]["splits"]):
        raise ValueError("stale Z observations")
    html=read("index.html")
    resources=dict(CSS=read("base.css")+"\n"+read("panel.css"),
                   ICONS=(web.parent/"feedback/icons.svg").read_text(encoding="utf8"),
                   HIDDEN=escaped(files),DATA=escaped(view),OUTCOMES=escaped(packet),
                   BUNDLE=archive(folder,view,timer),
                   JS="\n".join(read(n+".js") for n in ("base","matrix","explore","analysis","main")))
    for label,content in resources.items():
        slot="@@"+label+"@@"
        if html.count(slot)!=1:
            raise ValueError("bad template slot "+label)
        html=html.replace(slot,content)
    return html.encode("utf8")


def render(timer):
    folder=timer.root/"report"
    view=read_json(folder/"precision.json")
    if hash_file(timer.root/"runs/123/scores.json")!=view["hashes"]["scores"]:
        raise ValueError("changed Z score index")
    data=page(folder,view,timer)
    timer.between()
    write_changed(folder/"precision.html",data)
    print("Refreshed Z page",len(data),hash_bytes(data))


def build(timer,dest=None):
    dest=Path(dest or timer.root/"report")
    timer.between()
    dest.mkdir(parents=True,exist_ok=True)
    view,rows,peers,misses,origins,streams,omissions=collect(timer)
    print_summary(view)
    print("Z exposure decisions and joint claims",view["verdict"])
    hashes={}
    with TemporaryDirectory(dir=dest,prefix=".precision-",suffix=".tmp") as tmp:
        stage=Path(tmp)
        def put(name,data):
            timer.between()
            hashes[name]=hash_bytes(data)
            atomic(stage/name,data)
        for label,values in exports(view,rows,peers,misses,origins,omissions):
            put("precision_"+label+".csv",csv_bytes(values))
        packet=dict(source=view["hashes"]["scores"],streams=streams)
        put("precision_outcomes.json",canonical(packet)+b"\n")
        view["exports"]=hashes.copy()
        put("precision.json",canonical(view)+b"\n")
        put("precision.html",page(stage,read_json(stage/"precision.json"),timer))
        for name,digest in hashes.items():
            timer.between()
            if hash_file(stage/name)!=digest:
                raise ValueError("staged bytes changed")
        timer.between()
        for name,digest in hashes.items():
            if not (dest/name).is_file() or hash_file(dest/name)!=digest:
                (stage/name).replace(dest/name)
    print("Z files",len(hashes),"peak MiB",round((working_set_peak() or 0)/2**20,1))
    return view
