"""Build a bilingual single-file replay with exact downloadable tables and an external receipt."""
from base64 import b64decode, b64encode
import json
from pathlib import Path
import zlib

from ..codec import atomic, canonical, fingerprint, hash_bytes, hash_file
from ..orders.report import literal
from .catalogue import block, projection
from .evidence import detailed
from .exports import tables
from .protocol import STUDY, require

ASSETS = ("style.css", "model.js", "locale.js", "view.js", "results.js", "app.js")
SHARED = ("engine.js", "scene.js")
CSV_NAMES = ("curves", "splits", "margins", "students", "events", "attainment", "onsets",
             "mechanisms", "transitions", "omissions", "sparse", "subsets", "cases", "sc")
DOWNLOADS = {"retention.json", *("retention_" + k + ".csv" for k in CSV_NAMES)}
PAGE = "retention.html"
INDEX = "retention_index.json"
MEMBERS = DOWNLOADS | {PAGE, INDEX}
LIMIT = 25_000_000


def receipt(raw):
    return dict(bytes=len(raw), sha256=hash_bytes(raw))


def attachments(files):
    require(set(files) == DOWNLOADS, "unexpected download set")
    items = {}
    for name in sorted(files):
        raw = files[name]
        require(isinstance(raw, bytes) and 0 < len(raw) <= LIMIT, "bad download " + name)
        data = b64encode(zlib.compress(raw, 9)).decode("ascii")
        items[name] = dict(**receipt(raw), deflate=data)
    return items


def render(root, findings, catalogue, files):
    base = Path(root) / "web/retention"
    page = (base / "page.html").read_text(encoding="utf-8")
    parts = {key: (base/key).read_text(encoding="utf-8") for key in ASSETS}
    for key in SHARED:
        parts[key] = (base.parent/"orders"/key).read_text(encoding="utf-8")
    for key, item in (("findings", findings), ("catalogue", catalogue), ("downloads", attachments(files))):
        text = literal(item)
        parts[key] = text
        parts[key+"_sha"] = hash_bytes(text.encode("utf-8"))
    for key, text in parts.items():
        token = "@@" + key + "@@"
        require(page.count(token) == 1, "missing or ambiguous placeholder " + key)
        if key.endswith(".js"):
            require("</script" not in text.lower(), "script terminator in embedded text")
        page = page.replace(token, text)
    require("@@" not in page and "file:///" not in page and "localhost:" not in page, "incomplete page")
    return page.encode("utf-8")


def delivery(root, findings, catalogue, tables_only):
    require(set(tables_only) == DOWNLOADS-{"retention.json"}, "incorrect table set")
    report = dict(**findings, catalogue=fingerprint(catalogue))
    files = {**tables_only, "retention.json": canonical(report)+b"\n"}
    files[PAGE] = render(root, report, catalogue, files)
    index = dict(study=STUDY, schema=report["schema"], digests=report["digests"],
                 masks=report["summary"]["evidence"]["masks"], catalogue=report["catalogue"],
                 outputs={name: receipt(raw) for name, raw in files.items()})
    files[INDEX] = canonical(index)+b"\n"
    return files


def validate(outputs, guard):
    require(set(outputs) == MEMBERS and sum(map(len, outputs.values())) <= LIMIT,
            "incomplete or oversized publication")
    index = json.loads(outputs[INDEX])
    require(index["study"] == STUDY and set(index["outputs"]) == MEMBERS-{INDEX},
            "incorrect publication index")
    for name, item in index["outputs"].items():
        guard()
        require(receipt(outputs[name]) == item, "stale public member " + name)
    page = outputs[PAGE]
    data = {}
    for key in ("findings", "catalogue", "downloads"):
        guard()
        raw = block(page, key)
        tag = (f'<meta name="{key}-sha256" content="' + hash_bytes(raw) + '">').encode("ascii")
        require(page.count(tag) == 1, "missing page integrity check " + key)
        data[key] = json.loads(raw)
    findings = data["findings"]
    require(canonical(findings)+b"\n" == outputs["retention.json"]
            and findings["digests"] == index["digests"] and findings["schema"] == index["schema"]
            and index["masks"] == findings["summary"]["evidence"]["masks"]
            and findings["catalogue"] == index["catalogue"] == fingerprint(data["catalogue"])
            and findings["study"] == index["study"], "mismatched page and signed report")
    for name in ("summary", "diagnostics"):
        require(fingerprint(findings[name]) == index["digests"][name], "changed " + name)
    require(set(data["downloads"]) == DOWNLOADS, "incomplete embedded downloads")
    for name, item in data["downloads"].items():
        guard()
        raw = outputs[name]
        require(receipt(raw) == {"bytes": item["bytes"], "sha256": item["sha256"]},
                "download does not match table " + name)
        decoder = zlib.decompressobj()
        content = decoder.decompress(b64decode(item["deflate"], validate=True), len(raw)+1)
        require(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
                and content == raw, "malformed or changed download " + name)
    guard()


def verify_view(root, outputs, summary, guard):
    """Check the template against the shipped data without recomputing trajectories."""
    validate(outputs, guard)
    info = json.loads(outputs["retention.json"])
    require(canonical(info["summary"]) == canonical(summary), "different statistical summary")
    catalogue = json.loads(block(outputs[PAGE], "catalogue"))
    info.pop("catalogue")
    files = {k: outputs[k] for k in DOWNLOADS if k.endswith(".csv")}
    guard()
    actual = delivery(root, info, catalogue, files)
    guard()
    require(actual == outputs, "template or asset mismatch")


def publish(timer, folder, outputs, verify):
    """Preflight the entire set before adding any file. Preserve incomplete or changed results."""
    with timer.batch():
        validate(outputs, timer.check)
        require(not folder.is_symlink() and folder.resolve().is_relative_to(timer.root.resolve()),
                "invalid destination")
        extra = {p.name for p in folder.glob("retention*")} - MEMBERS
        require(not extra, "unrecognized neighboring retention reports")
        for name, raw in outputs.items():
            path = folder / name
            temp = path.with_name("." + name + ".tmp")
            require(not path.is_symlink() and not temp.exists() and not temp.is_symlink(),
                    "report link or unfinished output " + name)
            if path.exists():
                require(hash_bytes(raw) == hash_file(path), "protect changed report " + name)
            else:
                require(not verify, "missing report " + name)
    for name in sorted(MEMBERS - {INDEX}) + [INDEX]:
        with timer.batch():
            dest, raw = folder/name, outputs[name]
            if not verify and not dest.exists():
                atomic(dest, raw)
            require(hash_file(dest) == hash_bytes(raw), "report mismatch " + name)
    print("Verified" if verify else "Built", len(outputs), "products", sum(map(len, outputs.values())),
          "bytes | index", hash_bytes(outputs[INDEX]), flush=True)


def build(archive, store, *, verify=False, folder=None):
    timer = archive.timer
    findings, students, coordinates, samples = detailed(archive, store, "report --verify" if verify else "report")
    files = tables(timer, findings, students, coordinates, samples)
    catalogue = projection(archive)
    with timer.batch():
        outputs = delivery(timer.root, findings, catalogue, files)
    publish(timer, folder or timer.root/"report", outputs, verify)
