"""Build an offline paired replay and analysis from archived records alone."""
from base64 import b64encode
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from ..codec import atomic, canonical, hash_bytes, hash_file, read_json
from ..feedback.report import escaped, write_changed
from ..multi.exports import csv_bytes
from ..runtime import working_set_peak
from .atlas import restore
from .collection import assemble
from .tables import exports


def check_assets(folder, view, timer):
    """Never refresh a page from partially replaced or unrelated exports."""
    sources = {k: timer.root/"runs/1042"/(k+".json") for k in ("manifest", "lock", "scores", "config", "lesson", "course")}
    sources.update(registration=timer.root/"runs/1000/manifest.json", protocol=timer.root/"docs/adapt-protocol.md")
    if set(sources) != set(view["hashes"]) or any(hash_file(path) != view["hashes"][key]
                                                  for key, path in sources.items()):
        raise ValueError("different LH source data")
    if ("adapt_window.json" in view["exports"]) != (timer.root/"runs/1051/scores.json").is_file():
        raise ValueError("run the complete adapt report to include the available W results")
    for name, expected in view["exports"].items():
        timer.between()
        if (Path(name).name != name or not name.startswith("adapt_")
                or hash_file(folder/name) != expected):
            raise ValueError("invalid LH export "+name)
    if (folder/"adapt.json").read_bytes() != canonical(view)+b"\n":
        raise ValueError("unexpected report data")


def bundle(folder, view, timer):
    """One click for the tables. A separate in-page export holds the large flight archive."""
    target = BytesIO()
    with ZipFile(target, "w") as archive:
        for name in sorted([*view["exports"], "adapt.json"]):
            if name == "adapt_flights.json":
                continue
            timer.between()
            info = ZipInfo(name)
            info.create_system = 0
            archive.writestr(info, (folder/name).read_bytes(), compress_type=ZIP_DEFLATED)
    return b64encode(target.getvalue()).decode("ascii")


def fallback_examples(packet, cases, timer):
    """Small explicit records for readers whose browser lacks native decompression."""
    samples = {}
    for split in sorted({case["split"] for case in cases.values()}):
        timer.between()
        raw = restore(packet["streams"][split])
        for name, case in cases.items():
            if split == case["split"]:
                rows = raw[case["slot"]]
                samples[name] = [[line.split()[case["task"]] for line in group] for group in rows]
    return samples


def page(folder, view, timer):
    check_assets(folder, view, timer)
    web = timer.root/"web/adapt"
    packet = read_json(folder/"adapt_flights.json")
    if (packet["source"] != view["hashes"]["scores"] or packet["order"] != view["config"]["order"]
            or list(packet["streams"]) != list(view["config"]["splits"])
            or any(p["seeds"] != view["config"]["splits"][s] for s, p in packet["streams"].items())):
        raise ValueError("flight assignments differ")
    course = read_json(folder/"adapt_course.json")
    if view["hashes"]["course"] != view["exports"]["adapt_course.json"]:
        raise ValueError("different course file")
    window = None
    if "adapt_window.json" in view["exports"]:
        window = read_json(folder/"adapt_window.json")
        for k in ("manifest", "config", "lock", "scores"):
            if hash_file(timer.root/"runs/1051"/(k+".json")) != window["hashes"][k]:
                raise ValueError("unexpected W evidence")
    plain = fallback_examples(packet, view["flights"]["examples"], timer)

    def resource(name):
        return (web/name).read_text(encoding="utf-8")

    def svg(name):
        markup = (web.parent/name).read_bytes()
        if name == "lander.svg":
            # The page controls the exhaust according to this step's recorded thrust.
            markup = markup.replace(b'<g class="exhaust">', b'<g class="exhaust" display="none">')
        return "data:image/svg+xml;base64,"+b64encode(markup).decode("ascii")

    replacements = dict(CSS="\n".join(resource(f+".css") for f in ("base", "charts")),
                        JS="\n".join(resource(f+".js") for f in ("base", "flight", "evidence", "differences", "charts", "window", "main")),
                        DATA=escaped(view), WINDOW=escaped(window), COURSE=escaped(course),
                        FLIGHTS=escaped(packet), SAMPLES=escaped(plain),
                        BUNDLE=bundle(folder, view, timer), SKY=svg("scene.svg"), PAD=svg("pad.svg"),
                        LANDER=svg("lander.svg"))
    html = resource("index.html")
    for name, content in replacements.items():
        timer.between()
        slot = "@@"+name+"@@"
        if html.count(slot) != 1:
            raise ValueError("expected one template slot for "+name)
        html = html.replace(slot, content)
    return html.encode("utf-8")


def render(timer):
    folder = timer.root/"report"
    view = read_json(folder/"adapt.json")
    html = page(folder, view, timer)
    timer.between()
    write_changed(folder/"adapt.html", html)
    print("Updated standalone LH page", len(html), hash_bytes(html), flush=True)


def show(view):
    stats = view["analysis"]
    for name in view["config"]["order"]:
        row = stats["table"][name]
        print(name, f"area {row['auc']['mean']:.7f} end {row['end']['mean']:.5%}",
              "errors", row["counts"], "burns", row["burn"], flush=True)
    print("LH registered conclusions", stats["verdict"], flush=True)


def store_exports(timer, dest, parts):
    view, rows, peers, failures, states, omitted, streams = parts
    show(view)
    hashes = {}
    with TemporaryDirectory(dir=dest, prefix=".adapt-", suffix=".tmp") as tmp:
        stage = Path(tmp)

        def put(name, data):
            timer.between()
            if Path(name).name != name or name in hashes:
                raise ValueError("duplicate or invalid export name")
            hashes[name] = hash_bytes(data)
            atomic(stage/name, data)

        def save_tables(pages):
            for name, values in pages:
                if name == "errors" and not failures:
                    payload = (b"split,seed,method,bucket,index_zero_based,height,speed,fuel,actions,"
                               b"first_irreversible,height_before,speed_before,fuel_before,action,feasible,"
                               b"mask,kind,burn_instead_of_feasible_coast,strict_avoidable_burn\n")
                else:
                    payload = csv_bytes(values)
                put("adapt_"+name+".csv", payload)

        save_tables(exports(view, rows, peers, failures, states, omitted))
        packet = dict(schema=1, source=view["hashes"]["scores"], order=view["config"]["order"], streams=streams)
        put("adapt_flights.json", canonical(packet)+b"\n")
        put("adapt_course.json", (timer.root/"runs/1042/course.json").read_bytes())
        if (timer.root/"runs/1051/scores.json").is_file():
            from ..window.analysis import analyze
            from ..window.cli import display
            from ..window.registration import setup
            from ..window.tables import exports as window_tables
            timer.between()
            extra = analyze(timer, setup(timer))
            display(extra[0])
            put("adapt_window.json", canonical(extra[0])+b"\n")
            save_tables(window_tables(*extra))
            del extra
        view["exports"] = dict(hashes)
        put("adapt.json", canonical(view)+b"\n")
        put("adapt.html", page(stage, view, timer))
        for name, sha in hashes.items():
            timer.between()
            if hash_file(stage/name) != sha:
                raise ValueError("staged file changed")
        # Replacement is atomic per file. The previous self-contained page remains usable until last.
        timer.between()
        for name, sha in hashes.items():
            timer.check()
            if not (dest/name).is_file() or hash_file(dest/name) != sha:
                (stage/name).replace(dest/name)
    return hashes


def build(timer, dest=None):
    timer.between()
    folder = Path(dest or timer.root/"report")
    folder.mkdir(exist_ok=True, parents=True)
    parts = assemble(timer)
    hashes = store_exports(timer, folder, parts)
    print("LH files", len(hashes), "peak", working_set_peak(), "bytes, page", hashes["adapt.html"], flush=True)
    return parts[0]
