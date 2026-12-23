"""Reconstruct R feedback differences without loading the sealed evaluation."""
from ..codec import canonical, hash_bytes, hash_file
from ..feedback.files import StudyBudget
from ..feedback.report import escaped, write_changed
from ..multi.exports import csv_bytes
from ..runtime import exclusive, working_set_peak
from .choices import collect


def csv_rows(data):
    for item in data["cases"]:
        skip = ("left", "right", "seeds", "mismatch")
        out = {k:v for k,v in item.items() if k not in skip}
        out["mismatch"] = " ".join(item["mismatch"])
        for j, side in enumerate(("left","right")):
            cell = item[side] or {}
            out[side+"_seed"] = item["seeds"][j]
            for key in ("spent", "window", "mode", "bucket", "index", "cue", "proposal", "gate", "copied"):
                out[side+"_"+key] = cell.get(key)
        yield out


def outputs(root, data):
    web = root / "web/choices"
    def load(name):
        return (web/name).read_text(encoding="utf8")
    template = load("index.html")
    rows = csv_bytes(csv_rows(data))
    base = (web.parent / "precision/base.css").read_text(encoding="utf8")
    icons = (web.parent / "feedback/icons.svg").read_text(encoding="utf8")
    for key, value in dict(CSS=base+"\n"+load("choices.css"), ICONS=icons, DATA=escaped(data),
                           CSV=escaped(rows.decode("utf8")), JS=load("choices.js")).items():
        token = "@@"+key+"@@"
        if template.count(token) != 1:
            raise ValueError("missing or duplicate asset "+key)
        template = template.replace(token, value)
    return {"choices.json": canonical(data)+b"\n", "choices.csv": rows,
            "choices.html": template.encode("utf8")}


def build(minutes, start, *, check=False):
    timer = StudyBudget(minutes, start=start, allow_acceptance=True)
    with exclusive(timer.root):
        timer.between()
        data = collect(timer)
        print("First difference among real R courses", data["summary"])
        files = outputs(timer.root, data)
        timer.between()
        for name, payload in files.items():
            path = timer.root / "report" / name
            if not check:
                write_changed(path, payload)
            if hash_bytes(payload) != hash_file(path):
                raise ValueError("changed R evidence in "+name)
        print("Checked", len(files), "first-choice files. Peak MiB", round((working_set_peak() or 0)/2**20, 1))
