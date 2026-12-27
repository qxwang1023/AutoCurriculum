"""Create a self-contained bilingual viewer, machine-readable tables and checksums."""
from base64 import b64decode, b64encode
import json
from pathlib import Path
import zlib

from ..codec import atomic, canonical, fingerprint, hash_bytes, hash_file
from .atlas import atlas
from .exports import tables
from .paired import require

OUTPUT_BUDGET = 40_000_000
ASSETS = ("style.css", "engine.js", "interface.js", "scene.js", "evidence.js", "synchronized.js")
CSV_NAMES = ("effects", "splits", "curves", "diagnostics", "uniform", "mechanism",
             "history", "cases", "random_paths")
MEMBERS = {"orders.html", "orders.json", *("orders_" + k + ".csv" for k in CSV_NAMES)}
DOWNLOADS = MEMBERS - {"orders.html"}


def literal(obj):
    """Do not allow HTML parser transitions from inside a JSON data block."""
    return canonical(obj).decode("utf-8").replace("<", r"\u003c").replace(">", r"\u003e")


def attachments(files):
    """Store the exact public bytes. The page's own checksum stays outside the page."""
    items = {}
    for name in sorted(DOWNLOADS):
        raw = files[name]
        require(isinstance(raw, bytes) and 0 < len(raw) <= OUTPUT_BUDGET, "invalid attachment")
        items[name] = dict(bytes=len(raw), sha256=hash_bytes(raw),
                           deflate=b64encode(zlib.compress(raw, 9)).decode("ascii"))
    return items


def render(root, report, projection, files):
    base = root / "web/orders"
    page = (base / "page.html").read_text(encoding="utf-8")
    entries = {name: (base / name).read_text(encoding="utf-8") for name in ASSETS}
    entries.update(findings=literal(report), catalogue=literal(projection),
                   attachments=literal(attachments(files)))
    for key, body in entries.items():
        token = "@@" + key + "@@"
        require(page.count(token) == 1, "missing or duplicate placeholder " + key)
        if key.endswith(".js"):
            require("</script" not in body.lower(), "unsafe embedded script")
        page = page.replace(token, body)
    require("@@" not in page and "file:///" not in page and "localhost:" not in page, "incomplete page")
    return page.encode("utf-8")


def validate_delivery(outputs, guard):
    """Reject stale receipts or embedded data before creating any public file."""
    require(set(outputs) == MEMBERS | {"orders_index.json"}, "incomplete delivery")
    index = json.loads(outputs["orders_index.json"])
    require(index["study"] == "1148" and set(index["outputs"]) == MEMBERS,
            "wrong study or output names")
    for name, receipt in index["outputs"].items():
        guard()
        raw = outputs[name]
        require(isinstance(raw, bytes) and raw and
                receipt == {"bytes":len(raw), "sha256":hash_bytes(raw)}, "stale receipt " + name)
    report = json.loads(outputs["orders.json"])
    require(index["results"] == report["digest"] == fingerprint(report["analysis"])
            and index["seals"] == report["seals"], "inconsistent analysis reference")
    page = outputs["orders.html"]

    def embedded(key):
        guard()
        token = f'<script type="application/json" id="{key}">'.encode("ascii")
        require(page.count(token) == 1, "missing or ambiguous data block " + key)
        start = page.index(token)+len(token)
        return json.loads(page[start:page.index(b"</script>", start)])

    require(embedded("findings") == report, "embedded findings differ from JSON")
    require(fingerprint(embedded("catalogue")) == report["catalogue"]["digest"],
            "embedded policy catalogue differs from JSON")
    saved = embedded("attachments")
    require(set(saved) == DOWNLOADS, "incomplete embedded downloads")
    for name, item in saved.items():
        guard()
        raw = outputs[name]
        require(item["bytes"] == len(raw) and item["sha256"] == hash_bytes(raw),
                "stale embedded download " + name)
        decoder = zlib.decompressobj()
        data = decoder.decompress(b64decode(item["deflate"], validate=True), len(raw)+1)
        require(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
                and data == raw, "invalid embedded payload " + name)
    guard()


def store(timer, folder, outputs, verify):
    """All products are reproducible. A stale file is an error, never auto-overwritten."""
    payload = sum(map(len, outputs.values()))
    require(payload <= OUTPUT_BUDGET, "derived exports exceed the report allocation")
    with timer.batch():
        validate_delivery(outputs, timer.check)
        require(not folder.is_symlink() and folder.resolve().is_relative_to(timer.root.resolve()),
                "invalid product location")
        for name, raw in outputs.items():
            p = folder/name
            require(name.startswith("orders") and Path(name).name == name and
                    not p.is_symlink() and isinstance(raw, bytes), "unsafe report member")
            if p.exists():
                require(hash_bytes(raw) == hash_file(p), "preserve differing output " + name)
            elif verify:
                raise ValueError("missing report member " + name)
            tmp = p.with_name("." + p.name + ".tmp")
            require(not tmp.exists() and not tmp.is_symlink(), "keep unfinished file " + tmp.name)
    for name, raw in outputs.items():
        with timer.batch():
            dest = folder/name
            if not verify and not dest.exists():
                atomic(dest, raw)
            require(hash_bytes(raw) == hash_file(dest), "report mismatch " + name)
    print("Verified" if verify else "Built", len(outputs), "products", payload, "bytes",
          "index digest", hash_bytes(outputs["orders_index.json"]), flush=True)


def build(timer, sources, replay, result, *, verify=False, folder=None, resume_command=None):
    from .cli import extension_series, uniform_series, ready
    from .fresh_stats import attach
    if (timer.folder / "fresh").exists():
        with timer.batch():
            original = extension_series(timer, sources)
        attach(timer, sources, result, original)
    files = tables(timer, result, replay)
    with timer.batch():
        uniform = uniform_series(timer, sources)
        ready(uniform)
    if resume_command is None and folder is None:
        resume_command = "python run.py orders report --minutes 90" + (" --verify" if verify else "")
    projection, events, probabilities = atlas(timer, sources, replay, uniform=uniform,
                                             resume_command=resume_command)
    with timer.batch():
        result["randomness"], files["orders_random_paths.csv"] = probabilities.result(result["uniform"])
        result["catalogue"] = dict(totals=projection["totals"], examples=projection["links"],
                                   digest=fingerprint(projection))
        files["orders_cases.csv"] = events
        files["orders.json"] = canonical(result) + b"\n"
        files["orders.html"] = render(timer.root, result, projection, files)
        outputs = {k: dict(bytes=len(v), sha256=hash_bytes(v)) for k, v in files.items()}
        files["orders_index.json"] = canonical(dict(study="1148", results=result["digest"],
                                                     seals=result["seals"], outputs=outputs)) + b"\n"
        print("Event coverage", result["catalogue"]["totals"], flush=True)
    store(timer, folder or timer.root / "report", files, verify)
