"""Trace every pre-034 run to its launch generator or the record it reuses."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys
from time import monotonic
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.altitude.grid import HIGH, launches
from autocurriculum.codec import canonical, fingerprint, hash_bytes, hash_file, read_json
from autocurriculum.orders.extension import offsets
from autocurriculum.pools import minimum_fuel
from autocurriculum.replication.enrollment import ROLES, require
from autocurriculum.replication.history import REGISTRIES, SINGLE
from autocurriculum.replication.protocol import Budget
from autocurriculum.runtime import exclusive, working_set_peak
from tools.altitude_origins import inventory, read_input

POOL = "autocurriculum/pools.py"
FIRST = "061ede4051722e7c717589344b147110c21264adacfe95e1c78ae472df81de1f"
LATER = "b6c69c157dec91d3c0739c2de43614f31cb0fa614dd84a4f8fee40b9a473dd87"
LITERAL = re.compile(rb"[\[(]\s*(2[1-4])\s*,\s*([+]?1|0|-[1-4])\s*,\s*([0-9]|1[0-9]|2[0-4])\s*[\])]")
BRANCHES = ("analyze", "audit", "extension", "fresh", "history", "replay", "uniform")
SECONDARY = {"1052": "1042", "1144": "1142", "1145": "1143", "1146": "1142", "1147": "1145"}
CATALOG = "configs/altitude-history.json"


def cut_literals(raw, name):
    """Do not confuse a cutoff associated with a height and speed with a launch."""
    tokens = [list(map(int, m.groups())) for m in LITERAL.finditer(raw)]
    if not tokens:
        return []
    require(name.startswith("configs/") and name.endswith(".json"), "review literal " + name)
    thresholds = json.loads(raw)["fuel"]["cuts"]
    relevant = [x for x in thresholds if 21 <= x[0] <= 24 and -4 <= x[1] <= 1 and 0 <= x[2] <= 24]
    require(tokens == relevant, "unclassified coordinate literals in " + name)
    return tokens


def archive_audit(root, index, timer):
    """Verify nested inventories and search distinct code/configuration members for triples."""
    programs, hits = set(), []
    variants = defaultdict(list)
    members = referenced = 0
    for n in range(1, 34):
        with timer.batch():
            path = root / f"versions/{n:03}"
            manifest = read_json(path / "manifest.json")
            require(manifest["version"] == f"{n:03}" and hash_file(path / "source.zip") == manifest["sha256"],
                    "historical source mismatch")
            for k, h in manifest["records"].items():
                require(index["records"].get(k) == h, "older record not covered by 033 " + k)
            referenced += len(manifest["records"])
            with ZipFile(path / "source.zip") as archive:
                require(sorted(archive.namelist()) == sorted(manifest["sources"]), "archive inventory")
                digest = manifest["sources"][POOL]
                require(digest == (FIRST if n == 1 else LATER), "unexpected launch generator")
                variants[digest].append(n)
                for j, (name, h) in enumerate(manifest["sources"].items()):
                    if j % 32 == 0:
                        timer.check()
                    members += 1
                    if h in programs or not (name.endswith((".py", ".js")) or name.startswith("configs/")):
                        continue
                    raw = archive.read(name)
                    require(hash_bytes(raw) == h, "changed archived source " + name)
                    programs.add(h)
                    hits.extend([n, name, item] for item in cut_literals(raw, name))
    candidates = sorted({tuple(item) for _, _, item in hits})
    require(set(candidates) <= set(launches(HIGH)[4])
            and all(f == minimum_fuel(h, v) + 1 for h, v, f in candidates),
            "old thresholds changed, inspect separately")
    return dict(versions=33, members=members, references=referenced, distinct_code_or_configs=len(programs),
                pool_variants=dict(variants), high_cutoff_occurrences=len(hits), high_cutoffs=candidates,
                configs_with_high_cutoffs=Counter(k for n, k, item in hits))


def fuel_stress(root, records, timer):
    """The 1148 extension and fresh replay also shifted fuel at the original heights."""
    rows = [Counter(), Counter()]
    for i in range(1, 37):
        with timer.batch():
            held = read_input(root, records, f"runs/1100/SH{i:02}/sealed.json.gz")
            for d, blocks, counts in zip((-1, 1), offsets(held), rows, strict=True):
                for old, new in zip(held, blocks, strict=True):
                    for (h, v, f), after in zip(old, new, strict=True):
                        require(h <= 16 and after == (h, v, min(24, max(f + d, 0))),
                                "unexpected 1148 launch change")
                        counts[after] += 1
    return {name: dict(slots=x.total(), distinct=len(x), digest=fingerprint(sorted(x.items())),
                       feasible=sum(f >= minimum_fuel(h, v) for h, v, f in x),
                       highest=max(h for h, v, f in x)) for name, x in zip(("minus", "plus"), rows)}


def check_registry(n, spec, records):
    """Registry names differ, but every role is tied to a byte-identical file."""
    parts = spec["inputs" if n == "042" else "splits"]
    folder = "runs/" + n + ("/inputs/" if n in ("013", "042") else "/")
    ext = ".json.gz" if n == "1100" else ".json"
    for label, split in parts.items():
        hashes = split["archives" if n == "1100" else "files"]
        for role in ROLES:
            path = folder + label + "/" + role + ext
            require(records[path] == hashes[role], "unbound role " + path)
    if n != "1050":
        require(spec["shift"] == records[folder + "shift.json"], "shift binding " + n)
    return len(parts)


def trace(root, index, timer):
    records = index["records"]

    def get(n, stem="manifest"):
        return read_input(root, records, f"runs/{n}/{stem}.json")

    with timer.batch():
        specs = {n: get(n) for n in REGISTRIES}
        names = {meta["identity"]: n for n, meta in specs.items()}
        counts = {n: check_registry(n, meta, records) for n, meta in specs.items()}
        require(len(names) == len(specs), "identical registry identifiers")
    links = {}
    for n in sorted(index["runs"]):
        with timer.batch():
            if n in SINGLE:
                if n == "001":
                    require(get(n, "config")["split"] == 36209, "demo generator")
                else:
                    spec = get(n)
                    for role in (*ROLES, "shift"):
                        require(spec["pools"][role] == records[f"runs/{n}/inputs/{role}.json"],
                                "changed single assignment " + n)
                links[n] = ["single"]
            elif n in REGISTRIES:
                links[n] = ["registry"]
            elif n == "043":
                inputs = get(n, "config")["spec"]["inputs"]
                require(all(get(key)["identity"] == v for key, v in inputs.items()), "043 source")
                links[n] = sorted(inputs)
            elif n == "124":
                require(get(n)["inputs"]["lock"] == records["runs/121/lock.json"], "124 source")
                links[n] = ["121"]
            elif n in SECONDARY:
                ancestor = SECONDARY[n]
                parent = f"runs/{ancestor}/manifest.json"
                require(get(n)["inputs"][parent] == records[parent], "changed source for " + n)
                links[n] = [ancestor]
            elif n == "1148":
                for branch in BRANCHES:
                    meta = get("1148/" + branch)
                    require(meta["enrollment"] == records["runs/1100/manifest.json"], "1148 roster")
                    for key, run in (("SH", "1142"), ("SC", "1143")):
                        for name in ("manifest", "lock"):
                            require(records[f"runs/{run}/{name}.json"] in meta["inputs"][key],
                                    "1148 practice commitment")
                links[n] = ["1142", "1143"]
            elif n == "1149":
                plan = read_json(root / "configs/retention.json")
                require(get(n)["inputs"] == fingerprint(plan["inputs"]), "1149 inputs")
                for branch in BRANCHES:
                    key = f"runs/1148/{branch}/index.json"
                    require(plan["inputs"][key] == records[key], "1149 branch")
                links[n] = ["1148"]
            elif n == "1150":
                plan = read_json(root / "configs/replication.json")
                require(plan["sample"]["source"] == "support.registry.assignment SH", "1150 generator")
                links[n] = ["generated_NH"]
            else:
                cfg, meta = get(n, "config"), get(n)
                parent = names[cfg["assignment"]]
                pool = specs[parent]["splits"]
                require(set(cfg["splits"]) <= pool.keys() and cfg["splits"], "unregistered " + n)
                if parent in ("044", "082"):
                    for label in cfg["splits"]:
                        require(meta["inputs"][label] == pool[label]["files"], "input hashes " + n)
                elif parent == "013":
                    require(meta["assignment"] == cfg["assignment"], "013 assignment")
                elif parent == "122":
                    require(meta["assignment"] == records["runs/122/manifest.json"], "122 assignment")
                elif parent == "1000":
                    require(meta["inputs"]["1000/manifest"] == records["runs/1000/manifest.json"],
                            "1000 assignment")
                elif parent == "1050":
                    require(meta["registry"] == records["runs/1050/manifest.json"], "1050 assignment")
                elif parent == "1100":
                    require(meta["inputs"]["1100"] == records["runs/1100/manifest.json"], "1100 assignment")
                else:
                    raise ValueError("unknown historical assignment " + n)
                links[n] = [parent]
    require(len(links) == len(index["runs"]) and all(x in links or x in ("single", "registry", "generated_NH")
            for edges in links.values() for x in edges), "incomplete launch ancestry")
    return dict(total=len(links), registered_splits=counts, origins=links,
                direct=Counter(x for entry in links.values() for x in entry))


def catalog(root, timer):
    with timer.batch():
        index = inventory(root, timer)
    return dict(archives=archive_audit(root, index, timer), runs=trace(root, index, timer),
                fuel_stress=fuel_stress(root, index["records"], timer))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--minutes", type=float, default=15)
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(args.minutes, ROOT, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        result = catalog(ROOT, timer)
    sources, runs = result["archives"], result["runs"]
    if args.json:
        print(canonical(result).decode("utf8"))
        return
    require(canonical(result) == canonical(read_json(ROOT / CATALOG)), "different historical catalog")
    print("Archive versions", sources["versions"], "members", sources["members"],
          "record references", sources["references"], "pool variants", len(sources["pool_variants"]))
    print("Distinct code/configuration contents", sources["distinct_code_or_configs"],
          "fuel cutoff entries", sources["high_cutoff_occurrences"], "distinct", len(sources["high_cutoffs"]))
    print("1148 fuel stress", result["fuel_stress"])
    print("Runs", runs["total"], "immediate input references", dict(runs["direct"]))
    print("Digest", fingerprint(result), "wall", round(monotonic() - start, 3),
          "s, max batch", round(timer.max_elapsed, 3), "s, peak", working_set_peak(), "B")


if __name__ == "__main__":
    main()
