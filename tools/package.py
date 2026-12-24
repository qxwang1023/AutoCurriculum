"""Build or verify a numbered source snapshot. Does not require git or the network."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
_records = 0


def boundary(force=False):
    """Bound cold archive scans, including verification of historical data."""
    global _records
    _records += 1
    if not force and _records%64:
        return
    if (ROOT/"STOP_REQUESTED").exists():
        raise SystemExit("STOP_REQUESTED preserved. Repeat the archive command to resume.")
    state = ROOT/"STATE.json"
    if state.exists():
        info = json.loads(state.read_text(encoding="utf-8"))
        if info.get("status") in ("active","acceptance") and "deadline" in info:
            if datetime.now().astimezone() >= datetime.fromisoformat(info["deadline"]):
                raise SystemExit("Time budget reached before the next block of files.")


def digest(path):
    boundary()
    with path.open("rb") as fp:
        result = sha256()
        for block in iter(lambda: fp.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def sources():
    paths = ["run.py", "LICENSE", "README.md", "README.zh-CN.md", "CHANGELOG.md", ".gitignore",
             ".gitattributes", "run.cmd"]
    for name in paths:
        if (ROOT/name).is_file():
            yield ROOT/name
    for folder in ("autocurriculum", "configs", "tests", "tools", "web", "docs"):
        for path in sorted((ROOT/folder).rglob("*")):
            if path.suffix in {".py", ".js", ".json", ".css", ".html", ".md", ".svg", ".png"} and path.is_file():
                yield path


def relative(path):
    return path.relative_to(ROOT).as_posix()


def create(v, runs, change, *, include_report=False):
    boundary(True)
    path = ROOT / "versions" / v
    if path.exists():
        raise FileExistsError(path)
    path.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=path.parent, prefix="."+v+"-", suffix=".tmp") as work:
        dest = Path(work)/v
        dest.mkdir()
        _write(dest,v,runs,change,include_report)
        boundary(True)
        dest.rename(path)


def _write(dest,v,runs,change,include_report):
    source_hashes = {}
    with ZipFile(dest / "source.zip", "w") as out:
        for item in sources():
            key = relative(item)
            source_hashes[key] = digest(item)
            out.writestr(ZipInfo(key), item.read_bytes(), compress_type=ZIP_DEFLATED)
    files = {}
    for n in runs:
        folder = ROOT / "runs" / n
        if not folder.is_dir():
            raise FileNotFoundError(folder)
        for item in sorted(folder.rglob("*")):
            if item.is_file() and not item.name.startswith(".") and item.suffix != ".tmp":
                files[relative(item)] = digest(item)
    data = dict(version=v, change=change, sha256=digest(dest / "source.zip"),
                sources=source_hashes, records=files, runs=runs)
    if include_report:
        data["outputs"] = {relative(f): digest(f) for f in sorted((ROOT/"report").iterdir())
                           if f.suffix in {".csv", ".html", ".json"} and f.is_file()}
        if "report/index.html" not in data["outputs"]:
            raise ValueError("build the report before recording its checksums")
    (dest/"manifest.json").write_text(json.dumps(data, indent=2)+"\n", encoding="utf-8", newline="\n")
    (dest/"CHANGES.md").write_text(f"# {v}\n\n{change}\n\nExtract `source.zip` into an empty directory. "
                                   "Reuse the indexed runs from the repository root, keeping their relative paths. "
                                   "The manifest lists SHA-256 hashes for sources and inputs.\n", encoding="utf-8", newline="\n")


def verify(v, restore=False, *, check_report=False):
    boundary(True)
    path = ROOT/"versions"/v
    data = json.loads((path/"manifest.json").read_text(encoding="utf-8"))
    if digest(path/"source.zip") != data["sha256"]:
        raise ValueError("archive mismatch")
    with ZipFile(path/"source.zip") as z:
        if sorted(z.namelist()) != sorted(data["sources"]):
            raise ValueError("member mismatch")
        for key, h in data["sources"].items():
            boundary()
            if ".." in Path(key).parts or Path(key).is_absolute() or sha256(z.read(key)).hexdigest() != h:
                raise ValueError(key)
    for key, h in data["records"].items():
        if digest(ROOT/key) != h:
            raise ValueError("mismatch: " + key)
    if check_report:
        if not data.get("outputs"):
            raise ValueError("this version does not include a report index")
        for key, h in data["outputs"].items():
            if digest(ROOT/key) != h:
                raise ValueError("report differs from " + v + " in " + key)
        print(len(data["outputs"]), "verified report files")
    if restore:
        boundary(True)
        dest = ROOT/".work"/("restore-"+v)
        dest.parent.mkdir(parents=True,exist_ok=True)
        if dest.exists():
            raise FileExistsError(dest)
        with TemporaryDirectory(dir=dest.parent,suffix=".tmp") as work:
            stage = Path(work)/v
            with ZipFile(path/"source.zip") as z:
                for key in data["sources"]:
                    boundary()
                    z.extract(key,stage)
            boundary(True)
            stage.rename(dest)
    print(v, "ok", len(data["sources"]), "sources", len(data["records"]), "records", data["sha256"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("version")
    p.add_argument("--runs", nargs="+", default=[])
    p.add_argument("--change")
    p.add_argument("--restore", action="store_true")
    p.add_argument("--include-report", action="store_true", help="store generated output hashes at creation")
    p.add_argument("--check-report", action="store_true", help="also compare the local report with this version")
    args = p.parse_args()
    if not (args.version.isascii() and args.version.isdecimal() and len(args.version) == 3
            and all(n.isascii() and n.isdecimal() and (len(n) == 3 or len(n) == 4 and n[0] != "0")
                    for n in args.runs)):
        p.error("use a three-digit version and three- or four-digit run IDs")
    if args.change:
        create(args.version, args.runs, args.change, include_report=args.include_report)
    verify(args.version, args.restore, check_report=args.check_report)
