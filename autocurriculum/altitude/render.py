"""Build a portable, offline report from the complete analysis with exact CSV downloads."""

from hashlib import sha256
import re

from ..codec import canonical, fingerprint, hash_file, read_json
from ..replication.enrollment import require
from ..replication.protocol import plain
from .estimation import primary
from .panels import ROSTERS
from .protocol import ROOT
from .publication import (MAX_REPORT, TARGET, checked_bytes, combine, identity, install, paths, read)
from .review import trainer_source
from .tables import percent, projections

ASSETS = ROOT / "web" / "altitude"
HTML = "altitude.html"
INDEX = "altitude_index.json"
OUTPUT_LIMIT = 13_000_000
TOTAL_LIMIT = 23_000_000
SCRIPTS = ("trainer", "flight", "experiments", "reader", "clearance", "common", "overview", "explorer", "mechanism",
           "robustness", "diagnostics", "materials", "app")
STYLES = ("base", "charts", "explorer")
TOKEN = re.compile(r"@@([A-Z_]+)@@")


def digest(raw):
    return sha256(raw).hexdigest()


def source(name):
    file = ASSETS / name
    require(plain(ASSETS) and plain(file) and file.is_file() and file.resolve().parent == ASSETS.resolve(),
            "missing presentation source " + name)
    return file.read_text(encoding="utf8")


def bundle():
    """Assemble trusted local code only. No third-party loader or external resource."""
    scripts = "\n".join(trainer_source() if name == "trainer" else source(name+".js") for name in SCRIPTS)
    styles = "\n".join(source(name+".css") for name in STYLES)
    shell = source("shell.html")
    require("</script" not in scripts.lower() and "</style" not in styles.lower()
            and "url(" not in styles.lower() and "@import" not in styles.lower()
            and not re.search(r"\b(?:fetch|eval|import|require|Worker|WebSocket|XMLHttpRequest)\s*\(", scripts)
            and not re.search(r"<(?:iframe|object|base|link)\b|(?:src|action)\s*=", shell, re.I),
            "non-local or unsafe presentation asset")
    return shell, styles, scripts


def external_numbers(obj, path=()):
    """Preserve decimal strings for integers that a browser JSON number cannot represent exactly."""
    if type(obj) is int and abs(obj) >= 2**53:
        yield path, str(obj)
    elif isinstance(obj, dict):
        for key, value in sorted(obj.items()):
            yield from external_numbers(value, (*path, key))
    elif isinstance(obj, (tuple, list)):
        for i, value in enumerate(obj):
            yield from external_numbers(value, (*path, i))


def static_summary(data):
    """Keep the primary estimate accessible even when JavaScript is disabled."""
    obj = data["primary"]
    den = obj["denominator"]
    verdict = {
        "gain": ("高空仍支持实时优势", "The live advantage persists at altitude"),
        "loss": ("高空支持同伴优势", "The peer curriculum has the advantage at altitude"),
        "unresolved": ("高空未能确认优势", "The high starts leave the advantage unresolved"),
    }[obj["decision"]]
    def value(count, signed=False):
        require(type(count) is int, "noninteger primary estimate")
        return ("+" if signed and count > 0 else "") + percent(count, den)

    live, peer = (value(obj[k]) + "%" for k in ("live", "peer"))
    gap = value(obj["delta"], True)
    interval = "[" + ", ".join(value(x, True) for x in obj["bootstrap"]["interval"]) + "]"
    totals = " / ".join(str(int(k)) for k in obj["signs"])
    return (f"<h1>NH · {verdict[0]}</h1>"
            f"<p>高度 21–24，六序全成率。实时 {live}，同伴 {peer}。"
            f"差 {gap} 个百分点，95% 区间 {interval}。拆分胜 / 平 / 负为 {totals}。</p>"
            f'<h2 lang="en">{verdict[1]}</h2>'
            f'<p lang="en">Heights 21–24. All-six pass rates were {live} live and {peer} peer. '
            f"Gap {gap} pp, 95% interval {interval}. Split wins / ties / losses were {totals}.</p>"
            "<p>静态摘要未在此浏览器核验。启用 JavaScript 后可核验数据与回放。<br>"
            '<span lang="en">This static summary has not been verified in this browser. '
            "Enable JavaScript to verify the data and replay flights.</span></p>")


def embedded(shell, styles, scripts, raw, assets, summary=""):
    """Hash the same newline-terminated bytes the file reader makes available for download."""
    require(all(b"<" not in x and b"\r" not in x and x.endswith(b"\n") for x in (raw, assets)),
            "unsafe content in offline JSON")
    values = dict(REPORT=raw.decode("utf8"), REPORT_HASH=digest(raw),
                  RESOURCES=assets.decode("utf8"), RESOURCES_HASH=digest(assets),
                  SCRIPT=scripts, STYLE=styles, SUMMARY=summary)
    require(sorted(TOKEN.findall(shell)) == sorted(values), "missing or repeated report section")
    output = TOKEN.sub(lambda m: values[m[1]], shell).encode("utf8")
    require(len(output) < OUTPUT_LIMIT and b"\r" not in output, "oversized or noncanonical offline page")
    return output


def role_checks(root, data):
    """A membership digest for the original holdout, used only to label interactive points."""
    out = {}
    for panel, role in (("NH", "configs/replication-roster.json"), ("SH", "runs/1100/manifest.json")):
        source = read_json(root/role)["splits"]
        roster = data["panels"][panel]["enrollment"]
        for name in ROSTERS[panel]:
            spec = source[name]
            code = spec["files"]["sealed"]
            require(spec["seed"] == roster[name]["seed"] and re.fullmatch("[0-9a-f]{64}", code),
                    "different holdout input")
            out[name] = code
    require(len(out) == 72, "missing role labels")
    return out


def entries(raw_files):
    return {key: dict(sha256=digest(value), bytes=len(value)) for key, value in sorted(raw_files.items())}


def generate(data, roles, guard):
    """In memory until the full output and its index have been checked."""
    raw = canonical(data) + b"\n"
    require(len(raw) <= MAX_REPORT, "report over size limit")
    exports = projections(data, guard)
    contents = {key: dict(text=blob.decode("ascii"), rows=count, sha256=digest(blob))
                for key, (blob, count) in exports.items()}
    resources = dict(schema=1, holdouts=roles, numbers=list(external_numbers(data)), tables=contents)
    assets = canonical(resources) + b"\n"
    shell, styles, scripts = bundle()
    guard()
    page = embedded(shell, styles, scripts, raw, assets, static_summary(data))
    outputs = {TARGET: raw, HTML: page, **{k: b for k, (b, _) in exports.items()}}
    index = dict(schema=1, study="1151", version="034", program=data["program"], analysis=data["analysis"],
                 checksum=data["checksum"], source=fingerprint([shell,styles,scripts]),
                 resources=digest(assets), outputs=entries(outputs),
                 rows={k: count for k, (_,count) in exports.items()})
    outputs[INDEX] = canonical(index) + b"\n"
    require(sum(map(len, outputs.values())) <= TOTAL_LIMIT, "oversized offline export")
    guard()
    return outputs


def publish(folder, outputs, guard, *, check):
    """Existing publications are immutable. A matching prefix is reusable after interruption."""
    require(plain(folder) and folder.is_dir() and TARGET in outputs and HTML in outputs
            and tuple(outputs)[-1] == INDEX, "incomplete offline bundle")
    for key, blob in outputs.items():
        guard()
        require(re.fullmatch(r"altitude(?:_[a-z]+)?\.(?:json|html|csv)", key) and len(blob) <= OUTPUT_LIMIT,
                "invalid offline output")
        path = folder / key
        require(plain(path) and path.resolve().parent == folder.resolve(), "linked offline output")
        if check or key == TARGET or path.exists():
            require(checked_bytes(path, OUTPUT_LIMIT) == blob, "different offline output " + key)
    if not check:
        for key, blob in outputs.items():
            if key not in (TARGET, INDEX):
                install(folder / key, blob, guard, OUTPUT_LIMIT)
        guard()
        install(folder / INDEX, outputs[INDEX], guard, OUTPUT_LIMIT)
    for key, blob in outputs.items():
        guard()
        require(hash_file(folder / key) == digest(blob), "offline checksum changed " + key)


def execute(store, args, command):
    """Render uses a verified summary. Report replays both entire panels as well."""
    timer = store.timer
    main = primary(store)
    with timer.batch():
        context = identity(store)
        existing = paths(timer.root).exists()
    full = args.stage == "report"
    saved = read(store, main, context) if args.check or existing or not full else None
    if full:
        from .analysis import one

        for cohort in ROSTERS:
            expected = saved["panels"][cohort] if saved is not None else None
            one(store, context, main, cohort, command, args.cross_engine, expected)
        if saved is None:
            saved = combine(store, context, main)
    with timer.batch():
        roles = role_checks(timer.root, saved)
        outputs = generate(saved, roles, timer.check)
        timer.check()
    with timer.batch():
        require(identity(store) == context, "different analysis before offline delivery")
        publish(paths(timer.root).parent, outputs, timer.check, check=args.check)
        store.unchanged()
        store.program.unchanged()
    print("Checked" if args.check else "Ready", "report/"+HTML,
          "| files including index", len(outputs), "| total B", sum(map(len, outputs.values())),
          "| index SHA-256", digest(outputs[INDEX]))
