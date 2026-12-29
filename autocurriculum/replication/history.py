"""Enrollment audit across early single pools, every registry and both new rosters."""
from collections import Counter
from itertools import combinations, product
from random import Random
import re
from zipfile import ZipFile

from ..codec import canonical, fingerprint, hash_bytes, hash_file, read_json
from ..support.registry import assignment
from .enrollment import (NAMES, PLAN, ROLES, check_roles, coordinates, proposal,
                         require, role_hash, role_identity)

# Registry 013 calls its seed split_seed. Run 042 stores the split map under inputs.
REGISTRIES = ("013", "042", "044", "082", "122", "1000", "1050", "1100")
SINGLE = tuple(f"{i:03}" for i in range(1, 13))
TOKEN = re.compile(rb"(?<![0-9])[56](?:_?[0-9]){9}(?![0-9])")


def inputs(root, base, guard):
    """Read signed, grade-free metadata only. Cross-check the original 032 inventory."""
    manifest = root / "versions/032/manifest.json"
    require(hash_file(manifest) == base["manifest"], "changed 032 inventory")
    index = read_json(manifest)
    require(index["version"] == base["version"] == "032", "unknown inventory")
    records = index["records"]
    names = {k: v for k, v in records.items()
             if k.endswith(("/manifest.json", "/config.json", "/choice.json",
                            "/shortlist.json", "/plan.json"))}
    names.update({k: v for k, v in index["sources"].items()
                  if k.startswith("configs/") or k.endswith((".py", ".js", ".md"))})
    distinct = set()
    archive = manifest.with_name("source.zip")
    require(hash_file(archive) == base["source_zip"] == index["sha256"], "changed 032 archive")
    with ZipFile(archive) as old_sources:
        for i, (name, digest) in enumerate(sorted(names.items())):
            if i % 12 == 0:
                guard()
            data = (root / name).read_bytes() if name in records else old_sources.read(name)
            require(hash_bytes(data) == digest, "changed historical input " + name)
            distinct.update(int(token.replace(b"_", b"")) for token in TOKEN.findall(data))
    return records, distinct, {"files": len(names), "identity": fingerprint(names)}


def assigned(root, records, guard):
    """Each role is checked against the archived file and the original generator."""
    def get(name):
        path = root / name
        require(hash_file(path) == records[name], "historical assignment changed " + name)
        return read_json(path)

    for number in SINGLE:
        guard()
        cfg = get(f"runs/{number}/config.json")
        if number == "001":
            yield "001", cfg["split"], [cfg["task_seed"], cfg["student_seed"]], assignment("SH", cfg["split"])
            continue
        data = {r: get(f"runs/{number}/inputs/{r}.json") for r in ROLES}
        yield number, cfg["split_seed"], cfg["seeds"], data
    for number in REGISTRIES:
        guard()
        base = "runs/" + number
        cfg = get(base + "/config.json")
        record = get(base + "/manifest.json")
        panel = record["inputs" if number == "042" else "splits"]
        folder = base + ("/inputs" if number in ("013", "042") else "")
        ext = ".json.gz" if number == "1100" else ".json"
        for split, item in sorted(panel.items()):
            guard()
            seed = item["split_seed" if number == "013" else "seed"]
            ids = cfg["splits"][split] if number == "042" else item["seeds"]
            data = {r: get(f"{folder}/{split}/{r}{ext}") for r in ROLES}
            yield number + "/" + split, seed, ids, data


def reject_collisions(panel, old_numbers, old_roles, guard):
    ids = set(old_numbers)
    digests = set(old_roles)
    for name, split in panel.items():
        guard()
        group = [split["seed"], *split["seeds"]]
        require(len(set(group)) == len(group) and ids.isdisjoint(group),
                "duplicate student or split seed " + name)
        ids.update(group)
        blocks = assignment("SH", split["seed"])
        check_roles(blocks)
        for role, groups in blocks.items():
            require(role_hash(groups) == split["files"][role], "changed pool " + name)
            identity = role_identity(groups)
            require(identity not in digests, "reused whole role " + name + "/" + role)
            digests.add(identity)


def overlap(left, right=None, *, other_splits=False):
    """Sizes of intersections. A pair is one comparison of physical coordinate sets."""
    if other_splits:
        require(len(left) == len(right), "incomplete list of within-panel roles")
        pairs = ((a, b) for i, a in enumerate(left) for j, b in enumerate(right) if i != j)
    else:
        pairs = combinations(left, 2) if right is None else product(left, right)
    freq = Counter(len(a & b) for a, b in pairs)
    return dict(pairs=sum(freq.values()), total=sum(x*n for x, n in freq.items()),
                minimum=min(freq), maximum=max(freq), histogram=sorted(map(list, freq.items())))


def pilot(spec):
    trial = spec["pilot"]
    numbers = Random(trial["generator"]).sample(range(*trial["range"]), 3)
    require(numbers == [trial["split"], *trial["seeds"]] and trial["eligible"] is False,
            "changed pilot assignment")
    return dict(seed=numbers[0], seeds=numbers[1:],
                files={r: role_hash(v) for r, v in assignment("SH", numbers[0]).items()})


def audit(root, guard):
    plan = read_json(root / PLAN)
    spec = plan["sample"]
    require(spec["historical"] == list(SINGLE + REGISTRIES), "missing historical assignments")
    records, literals, scan = inputs(root, plan["base"], guard)
    original = {}
    old_sh = {k: [] for k in ROLES}
    old_all = {k: set() for k in ROLES}
    old_ids, old_roles = set(), set()
    by_study = Counter()
    for name, seed, students, lists in assigned(root, records, guard):
        check_roles(lists)
        reference = assignment("SC" if name.startswith("1100/SC") else "SH", seed)
        require(canonical(reference) == canonical(lists), "historical role generator mismatch " + name)
        by_study[name.split("/")[0]] += 1
        roles = {r: role_identity(lists[r]) for r in ROLES}
        old_roles.update(roles.values())
        old_ids.update([seed, *students])
        original[name] = [seed, students, roles]
        for role in ROLES:
            cells = coordinates(lists[role])
            old_all[role].update(cells)
            if name.startswith("1100/SH"):
                old_sh[role].append(cells)
    require(all(len(v) == 36 for v in old_sh.values()), "missing old SH rows")
    panel = proposal(spec, guard)
    require(tuple(panel) == NAMES, "incorrect NH order")
    reject_collisions({"PT01": pilot(spec), **panel}, old_ids | literals, old_roles, guard)
    per_role = {role: [] for role in ROLES}
    for row in panel.values():
        guard()
        for role, lists in assignment("SH", row["seed"]).items():
            per_role[role].append(coordinates(lists))
    sealed = per_role["sealed"]
    counts = Counter(s for part in sealed for s in part)
    stats = dict(
        distinct=len(counts), launches=sum(counts.values()),
        multiplicity=sorted([k, v] for k, v in Counter(counts.values()).items()),
        within_new=overlap(sealed), within_old=overlap(old_sh["sealed"]),
        new_to_old_sh={role: overlap(sealed, starts) for role, starts in old_sh.items()},
        distinct_in_old_sh={k: len(set(counts) & set().union(*v)) for k, v in old_sh.items()},
        distinct_in_any_old={k: len(set(counts) & v) for k, v in old_all.items()},
        held_in_other_new_practice=overlap(sealed, per_role["train"], other_splits=True))
    return dict(schema=1, study="1150", splits=panel, identity=fingerprint(panel), pilot=pilot(spec),
                history=dict(registries=dict(by_study), original=fingerprint(original),
                             split_or_student_ids=len(old_ids), role_sets=len(old_roles),
                             source_scan=scan), overlap=stats)
