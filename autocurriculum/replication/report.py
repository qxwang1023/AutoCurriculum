"""Build a self-contained bilingual offline report from the complete study."""
import json
from pathlib import Path

from ..codec import atomic, canonical, fingerprint, hash_bytes, hash_file
from ..orders.report import literal
from ..retention.catalogue import block
from ..retention.report import receipt
from .analysis import (SECONDARY, compare_primary, compile_study, historical, path_audit,
                       supplement)
from .enrollment import ROSTER, require
from .evidence import INDEX, RESULT
from .protocol import REGISTERED, STUDY, plain
from .statistics import primary
from .tables import READERS, tables
from .workflow import check_program

FINDINGS = "replication.json"
PAGE = "replication.html"
MANIFEST = "replication_index.json"
FILES = frozenset(READERS) | {FINDINGS}
MEMBERS = FILES | {PAGE, MANIFEST}
LIMIT = 12_000_000
ASSETS = ("style.css", "math.js", "integrity.js", "crosscheck.js", "locale.js", "overview.js",
          "replay.js", "results.js", "app.js")
SHARED = ("scene.js",)


def data(bundle, timer):
    rows = tables(bundle, timer)
    with timer.batch():
        rows[FINDINGS] = canonical(bundle.summary)+b"\n"
        require(sum(map(len, rows.values())) < LIMIT//3, "oversized table collection")
    return rows


def check_data(store, files, estimate):
    """Verify invariants tying the report to raw evidence without another practice replay."""
    require(set(files) == FILES, "wrong derived tables")
    body = json.loads(files[FINDINGS])
    require(files[FINDINGS] == canonical(body)+b"\n", "noncanonical report")
    check_program(store)
    study = store.study
    supplement(study)
    require(body["study"] == STUDY and body["version"] == "033" and body["schema"] == 1
            and body["registration"] == REGISTERED and body["diagnostics"] == SECONDARY
            and body["program"] == study.identity.hex(), "different study")
    roster = json.loads((store.timer.root / ROSTER).read_bytes())
    require(body["enrollment"] == roster["identity"] and body["overlap"] == roster["overlap"],
            "changed enrollment description")
    require(body["primary"] == estimate and body["historical"] == historical(study),
            "summary disagrees with indexed evidence")
    compare_primary(estimate, body["analysis"])
    require(body["independent"] == path_audit(store), "different independent study audit")
    require((body["clock"] is not None) == (RESULT in store.data), "different fixed-course status")
    if RESULT in store.data:
        require(body["clock"]["index"] == store.tags[RESULT].hex()
                and body["clock"]["independent"] == path_audit(store, True),
                "different fixed-course evidence")
    for key in READERS:
        raw = files[key]
        require(raw.endswith(b"\n") and b"\r" not in raw and raw.count(b"\n") > 1, "empty CSV " + key)
        raw.decode("utf8")
    return body


def fallback(subject):
    """Report the same rates even in a viewer that blocks inline scripts."""
    d = subject["denominator"]
    live, peer = [100*subject[arm]/d for arm in ("live", "peer")]
    net, low, high = [100*x/d for x in (subject["delta"], *subject["bootstrap"]["interval"])]
    wins, ties, losses = subject["signs"]
    zh, en = ("匹配通过", "practice matched") if subject["matched"] else (
        "匹配未通过", "practice mismatch")
    result = {"replicated": "达到复现标准 / Replication criteria met",
              "mean_only_no_replication": "均值为正但胜数不足 / Positive mean, too few wins",
              "negative_mean_only": "实时组均值更低 / Lower live mean",
              "opposite_direction": "同伴课表占优 / Peer course favored",
              "inconclusive": "区间包含零 / Interval includes zero",
              "inadequate_control": "匹配证据不足 / Inadequate practice match"}[subject["reason"]]
    return (f"{result} · NH · 40,000 步 / steps · 实时 / Live {live:.6f}% · 同伴 / Peer {peer:.6f}% · "
            f"差 / Gap {net:+.6f} pp · 95% [{low:+.6f}, {high:+.6f}] · "
            f"胜平负 / W T L {wins:d} / {ties:d} / {losses:d} · {zh} / {en}. "
            "复现需要匹配通过、区间下界大于零且至少 27 胜。"
            "Replication requires matched practice, a positive lower bound and at least 27 wins.")


def render(root, files, guard):
    """Embed exact text for download. A browser need not round-trip large JSON numbers."""
    assets = Path(root) / "web" / "replication"
    page = (assets / "page.html").read_text(encoding="utf8")
    parts = {name: (assets / name).read_text(encoding="utf8") for name in ASSETS}
    for name in SHARED:
        parts[name] = (assets.parent / "orders" / name).read_text(encoding="utf8")
    # The compact JSON block doubles as the source for the exact JSON download.
    sources = {"findings": json.loads(files[FINDINGS]),
               "downloads": {k: files[k].decode("utf8") for k in sorted(READERS)}}
    parts["fallback"] = fallback(sources["findings"]["primary"])
    for name, obj in sources.items():
        guard()
        parts[name] = literal(obj)
        parts[name+"_sha"] = hash_bytes(parts[name].encode("utf8"))
    require(parts["findings"].encode("utf8")+b"\n" == files[FINDINGS],
            "nonliteral report text cannot serve as an exact download")
    for name, content in parts.items():
        key = "@@"+name+"@@"
        require(page.count(key) == 1 and "</script" not in content.lower(),
                "missing placeholder or unsafe embedded content " + name)
        page = page.replace(key, content)
    require("@@" not in page and "file:///" not in page and "localhost:" not in page,
            "unresolved template or nonportable path")
    return page.encode("utf8")


def delivery(root, files, guard):
    require(set(files) == FILES, "incomplete tables or report")
    summary = json.loads(files[FINDINGS])
    output = {**files, PAGE: render(root, files, guard)}
    items = {name: receipt(raw) for name, raw in output.items()}
    index = dict(study=STUDY, schema=1, version="033", program=summary["program"],
                 enrollment=summary["enrollment"], registration=summary["registration"],
                 primary=fingerprint(summary["primary"]), evidence=summary["primary"]["evidence"][INDEX],
                 clock=summary["clock"]["index"] if summary["clock"] is not None else None,
                 outputs=items)
    output[MANIFEST] = canonical(index)+b"\n"
    return output


def validate(outputs, guard):
    require(set(outputs) == MEMBERS and sum(map(len, outputs.values())) <= LIMIT,
            "incomplete or oversized publication")
    index = json.loads(outputs[MANIFEST])
    require(index["study"] == STUDY and set(index["outputs"]) == MEMBERS-{MANIFEST},
            "different publication membership")
    for name, item in index["outputs"].items():
        guard()
        require(receipt(outputs[name]) == item, "changed report member " + name)
    page = outputs[PAGE]
    for name in ("findings", "downloads"):
        guard()
        raw = block(page, name)
        mark = f'<meta name="{name}-sha256" content="{hash_bytes(raw)}">'.encode("ascii")
        require(page.count(mark) == 1, "missing or inconsistent integrity check for " + name)
        if name == "findings":
            require(raw+b"\n" == outputs[FINDINGS], "changed embedded report")
            plain_summary = fallback(json.loads(raw)["primary"]).encode("utf8")
            require(page.count(plain_summary) == 1, "changed script-free summary")
        else:
            actual = json.loads(raw)
            require(set(actual) == set(READERS) and
                    all(actual[k].encode("utf8") == outputs[k] for k in READERS),
                    "changed embedded tables")
    guard()


def safe_folder(root, folder):
    relative = folder.relative_to(root)
    require(relative.parts and ".." not in relative.parts and folder.resolve().is_relative_to(root.resolve()),
            "destination outside project")
    here = root
    for part in relative.parts:
        here = here / part
        require(plain(here) and (not here.exists() or here.is_dir()), "linked or invalid destination")
    require(not ({p.name for p in folder.glob("replication*")} - MEMBERS), "unexpected neighboring report")
    for name in MEMBERS:
        final = folder/name
        temp = folder/("."+name+".tmp")
        require(plain(final) and (not final.exists() or final.is_file()) and plain(temp) and not temp.exists(),
                "report link or interrupted write " + name)


def publish(timer, folder, outputs, verify):
    """Never replace a changed result. The index is always written last."""
    with timer.batch():
        validate(outputs, timer.check)
        safe_folder(timer.root, folder)
        for name, raw in outputs.items():
            path = folder/name
            if path.exists():
                require(hash_bytes(raw) == hash_file(path), "preserve changed output " + name)
            else:
                require(not verify, "missing output " + name)
    for name in [*sorted(MEMBERS - {MANIFEST}), MANIFEST]:
        with timer.batch():
            path = folder/name
            if not verify and not path.exists():
                atomic(path, outputs[name])
            require(hash_file(path) == hash_bytes(outputs[name]), "report readback " + name)
    print("Verified" if verify else "Built", len(outputs), "reports", sum(map(len, outputs.values())),
          "bytes. Index", hash_bytes(outputs[MANIFEST]), flush=True)


def view(store, folder=None):
    """Fast file, template, sample and endpoint check. No practice execution or new inference."""
    timer = store.timer
    folder = folder or timer.root / "report"
    estimate = primary(store)
    with timer.batch():
        safe_folder(timer.root, folder)
        require(all((folder/n).is_file() for n in MEMBERS)
                and sum((folder/n).stat().st_size for n in MEMBERS) <= LIMIT, "incomplete publication")
        outputs = {name: (folder/name).read_bytes() for name in sorted(MEMBERS)}
        validate(outputs, timer.check)
        files = {k: outputs[k] for k in FILES}
        check_data(store, files, estimate)
        require(delivery(timer.root, files, timer.check) == outputs, "page or manifest drift")
    print("Verified indexed endpoint, enrollment, evidence references, downloads and page assets.",
          "Index", hash_bytes(outputs[MANIFEST]))


def build(store, progress, *, verify=False, reference=False, folder=None):
    """Replay all sealed streams, recalculate descriptors and compare or add missing files."""
    timer = store.timer
    findings = compile_study(store, progress, reference=reference)
    files = data(findings, timer)
    estimate = primary(store)
    with timer.batch():
        check_data(store, files, estimate)
        outputs = delivery(timer.root, files, timer.check)
    publish(timer, folder or timer.root / "report", outputs, verify)
