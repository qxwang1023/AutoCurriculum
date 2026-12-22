"""Portable HTML with no network, server, framework, font or build dependencies."""
from time import monotonic

from .codec import ROOT, canonical, hash_bytes
from .replays import build_replays
from .runtime import Budget, exclusive, working_set_peak
from .stress import analyze as stress_analysis
from .tables import prepare_tables, publish


def render(payload, web):
    def source(name):
        return (web/name).read_text(encoding="utf-8")
    document = source("index.html")
    chunks = {
        "CSS": "\n".join(source(n) for n in ("style.css", "research.css")),
        "JS": "\n".join(source(n) for n in ("flight.js", "charts.js", "breakdown.js", "stress.js", "report.js")),
        "ICONS": source("icons.svg"), "SCENE": source("scene.svg"),
        "PAD": source("pad.svg"), "LANDER": source("lander.svg"),
        "DATA": canonical(payload).decode("utf-8").replace("<", "\\u003c").replace(">", "\\u003e")
    }
    for name, body in chunks.items():
        token = "@@" + name + "@@"
        if document.count(token) != 1:
            raise ValueError("template placeholder mismatch: " + name)
        document = document.replace(token, body)
    return document.encode("utf-8")


def build_report(primary="009", secondary="010", *, minutes=10, start=None, root=ROOT, dest=None, web=None):
    start = monotonic() if start is None else start
    timer = Budget(minutes, root, start=start, allow_acceptance=True)
    timer.between()
    out = dest or root/"report"
    with exclusive(root):
        result, files = prepare_tables(primary, secondary, root, timer)
        replay, diagnostics = build_replays(root, result["main"], result["alternate"], timer, progress=True)
        have_stress = all((root/"runs"/run/"manifest.json").is_file() for run in ("003", "006", "011", "012"))
        if have_stress and primary == "009":
            diagnostics["stress"] = stress_analysis(root=root, timer=timer)
        timer.between()
        files["diagnostics.json"] = canonical(diagnostics) + b"\n"
        html = render(dict(**result, replay=replay, diagnostics=diagnostics), web or ROOT/"web")
        files["index.html"] = html
        publish(out, result, files, timer)
        print(f"report/index.html  {len(html):,} bytes  sha256={hash_bytes(html)}")
        print(f"Elapsed {monotonic()-start:.2f}s  peak RSS {(working_set_peak() or 0)/1048576:.1f} MiB")
