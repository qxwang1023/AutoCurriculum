"""Audit assigned starts and the two transfer grids before reading any new scores."""

import argparse
from collections import Counter, defaultdict
from itertools import islice
from pathlib import Path
import re
import sys
from time import monotonic
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.altitude.grid import BANDS, BRIDGE, CUTS, HIGH, audit, launches
from autocurriculum.codec import canonical, fingerprint, hash_bytes, hash_file, read_json
from autocurriculum.replication.enrollment import (NAMES, ROLES, check_roles, coordinates,
                                                    require, role_hash, role_identity)
from autocurriculum.replication.history import assigned
from autocurriculum.replication.protocol import Budget
from autocurriculum.replays import CASES
from autocurriculum.runtime import exclusive, working_set_peak
from autocurriculum.support.registry import CHALLENGE, assignment

ARCHIVE = "2dae0029f441de074f0b3d89749444b152e1628067331cb939ce338cc8f1496b"
SPEC = "configs/altitude-grid.json"
ASSIGNED = re.compile(r"runs/(\d+)/(?:inputs/)?(?:[^/]+/)?(train|dev|sealed)\.json(?:\.gz)?$")


def inventory(root, timer):
    key = root / "versions/033/manifest.json"
    require(hash_file(key) == ARCHIVE, "changed 033 input inventory")
    index = read_json(key)
    source = key.with_name("source.zip")
    require(hash_file(source) == index["sha256"], "changed 033 source archive")
    names = ["autocurriculum/" + name + ".py" for name in (
        "world", "pools", "support/registry", "replication/history", "replication/enrollment",
        "replays", "example")]
    names.extend(("configs/replication-roster.json", "configs/replication.json"))
    with ZipFile(source) as archive:
        for name in names:
            timer.check()
            require(hash_file(root / name) == index["sources"][name] == hash_bytes(archive.read(name)),
                    "changed source of earlier launches " + name)
    return index


def read_input(root, records, key):
    path = root / key
    require(hash_file(path) == records[key], "changed launch file " + key)
    return read_json(path)


def history(root, index, timer):
    """Trace serializations to old assignment registries. Do not mine Q rows for starts."""
    records = index["records"]
    roster = read_json(root / "configs/replication-roster.json")
    high = coordinates(launches(HIGH))
    bridge = launches(BRIDGE)
    previous = defaultdict(set)
    per_study = Counter()
    files = Counter()
    identities = {}
    repeated = {}
    sh, nh = set(), Counter()

    def include(tag, role, groups):
        items = coordinates(groups)
        previous[role].update(items)
        common = items & high
        if common:
            repeated[tag + "/" + role] = sorted(common)

    for path in records:
        match = ASSIGNED.fullmatch(path)
        if match:
            files[match.groups()] += 1
    stream = iter(assigned(root, records, timer.check))
    while True:
        with timer.batch():
            chunk = list(islice(stream, 8))
            if not chunk:
                break
            for label, seed, ids, data in chunk:
                timer.check()
                check_roles(data)
                source = label.split("/")[0]
                per_study[source] += 1
                predicted = assignment("SC" if label.startswith("1100/SC") else "SH", seed)
                require(canonical(predicted) == canonical(data), "changed role list " + label)
                identities[label] = [seed, ids, {r: role_identity(data[r]) for r in ROLES}]
                for role, groups in data.items():
                    include(label, role, groups)
                if label.startswith("1100/SH"):
                    sh.update(coordinates(data["sealed"]))

    with timer.batch():
        # 001 specifies the generator seed. 002 onward use explicit input files.
        expected = {(k, r): n for k, n in per_study.items() if k != "001" for r in ROLES}
        require(files == expected and dict(per_study) == roster["history"]["registries"]
                and fingerprint(identities) == roster["history"]["original"], "registry coverage")
        require(tuple(roster["splits"]) == NAMES, "missing NH assignment")
        for tag, spec in {"PT01": roster["pilot"], **roster["splits"]}.items():
            timer.check()
            data = assignment("SH", spec["seed"])
            check_roles(data)
            for role, groups in data.items():
                require(role_hash(groups) == spec["files"][role], "changed generated role " + tag)
                include(tag, role, groups)
            if tag != "PT01":
                nh.update(coordinates(data["sealed"]))
        inventory_033 = dict(positions=nh.total(), distinct=len(nh), in_sh=len(sh & nh.keys()),
                             sh_distinct=len(sh), missing_from_sh=sorted(nh.keys() - sh))
        require(inventory_033["positions"] == 12780 and len(nh) == roster["overlap"]["distinct"]
                and len(sh & nh.keys()) == roster["overlap"]["distinct_in_old_sh"]["sealed"],
                "changed previous overlap")
        shifted = [k for k in sorted(records) if k.endswith("/shift.json")]
        require(shifted, "missing transfer pool")
        for path in shifted:
            timer.check()
            values = read_input(root, records, path)
            require(canonical(values) == canonical(bridge), "different historical transfer grid")
            include(path, "bridge", values)
        demo = read_input(root, records, "runs/001/config.json")["initial"]
        example = read_input(root, records, "runs/001/example.json")["replay"][0][:3]
        require(demo == example, "demo start mismatch")
        include("examples", "illustration", [[demo, *CASES, *CHALLENGE]])
        union = set().union(*previous.values())
        return dict(old_registries=dict(per_study), old_assignments=sum(per_study.values()),
                    stored_roles=sum(files.values()), reconstructed_001=3,
                    generated_nh_roles=3 * len(NAMES), engineering_roles=3, shift_files=shifted,
                    old_digest=fingerprint(identities), role_union={k: len(v) for k, v in previous.items()},
                    historical_union=len(union), nh=inventory_033,
                    bridge_previously_listed=len(union & coordinates(bridge)),
                    high_previously_listed=len(union & high), high_overlap_by_origin=repeated,
                    high_intersection=sorted(union & high))


def examine(root, timer):
    with timer.batch():
        manifest = inventory(root, timer)
        bands = audit(timer.check)
    old = history(root, manifest, timer)
    with timer.batch():
        bound = 20 * max(bands["high"]["widths"])
        require(bound <= 65535, "split count exceeds uint16")
        return dict(schema=1, study="1151", source=ARCHIVE, cuts=list(CUTS), horizon=24, ceiling=40,
                    speed=[-4, 1], fuel=[0, 24], bands=bands, history=old,
                    largest_split_arm_bucket=bound, split_count_bytes=36 * 2 * 5 * 2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit the deterministic audit instead of comparing it")
    parser.add_argument("--minutes", type=float, default=10)
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(args.minutes, ROOT, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        result = examine(ROOT, timer)
        with timer.batch():
            if args.json:
                print(canonical(result).decode("utf8"))
            else:
                require(canonical(result) == canonical(read_json(ROOT / SPEC)), "changed launch audit")
                for name in BANDS:
                    band = result["bands"][name]
                    print(name, band["feasible"], "/", band["candidates"], band["widths"])
                old = result["history"]
                print("Historical assignments", old["old_assignments"], "transfer pools", len(old["shift_files"]))
                print("NH in SH", old["nh"]["in_sh"], "high overlap", old["high_previously_listed"])
                print("Largest count", result["largest_split_arm_bucket"], "audit", fingerprint(result))
    print("Wall", round(monotonic() - start, 3), "s, max batch", round(timer.max_elapsed, 3),
          "s, peak", working_set_peak(), "B", file=sys.stderr if args.json else sys.stdout)


if __name__ == "__main__":
    main()
