"""Independent training, development, confirmation and paired stress assignments."""
import gzip
from random import Random

from ..adapt.registration import check_novel
from ..adapt.resources import RAW_LIMIT
from ..codec import canonical, fingerprint, hash_bytes, hash_file, read_json
from ..feedback.files import checked, store
from ..pools import build, height_shift
from ..precision.registration import COUNTS
from ..runtime import checkpoint

PLAN = "configs/support.json"
DOC = "docs/support-protocol.md"
REGISTRY = "runs/1100"
BLOCKS = {"SD": (8, 6), "SF": (8, 6), "ST": (8, 6), "SH": (36, 20), "SC": (16, 6)}
CHALLENGE = ((14, -4, 8), (15, -4, 8))
CONFIRM = ("SH", "SC")
ROLE = ("train", "dev", "sealed")
METHODS = ["clock", "prior", "live", "peer", "empirical", "cut", "joint", "shadow"]
STRESS = ["clock", "empirical", "cut", "live", "joint"]


def settings(root):
    plan = read_json(root / PLAN)
    base = checked(root / "runs/1042/config.json", plan["config_1042"])
    if (hash_file(root / "runs/1042/lock.json") != plan["lock_1042"]
            or (plan["registration"], plan["baseline"], plan["confirmation"], plan["stress"]) !=
            ("1100", "1101", "1142", "1143")
            or plan["methods"] != METHODS or plan["stress_methods"] != STRESS
            or (plan["generator"], plan["range"]) != (2612261100, [5300000000, 6300000000])
            or {s: tuple(v) for s, v in plan["blocks"].items()} != BLOCKS
            or plan["focus"] != [list(s) for s in CHALLENGE]
            or plan["match"] != read_json(root / "configs/adapt.json")["match"]
            or plan["cap"] != RAW_LIMIT or (plan["steps"], plan["stride"]) != (40000, 2000)
            or (plan["steps"], plan["stride"]) != (base["steps"], base["stride"])
            or base["arms"]["clock"]["fuel"] != base["arms"]["live"]["fuel"]
            or base["arms"]["cut"]["fuel"] != base["binding"]["1011"]["fuel"]):
        raise ValueError("support design differs from the registration")
    return plan, base


def roster(spec):
    n = sum(count for count, _ in BLOCKS.values())
    total = n + sum(count * size for count, size in BLOCKS.values())
    series = Random(spec["generator"]).sample(range(*spec["range"]), total)
    partitions, students = iter(series[:n]), iter(series[n:])
    result = {}
    for block, (count, size) in BLOCKS.items():
        if size < 2 or size % 2:
            raise ValueError("incomplete dyads")
        for i in range(count):
            result[f"{block}{i+1:02}"] = next(partitions), [next(students) for _ in range(size)]
    return result


def assignment(name, seed):
    """Only SC conditions B5 on the simultaneous absence of both starts from practice."""
    groups = build(seed)
    if name[:2] == "SC":
        rng = Random(f"pair-stress/{seed}")
        held = groups["sealed"][4]
        for target in CHALLENGE:
            if target in held:
                continue
            source, = (groups[key][4] for key in ROLE[:2] if target in groups[key][4])
            replacement = rng.choice([s for s in held if s not in CHALLENGE])
            source[source.index(target)] = replacement
            held[held.index(replacement)] = target
        for key in ROLE:
            groups[key][4].sort()
    if ({k: list(map(len, v)) for k, v in groups.items()} != COUNTS or
            len({s for pool in groups.values() for row in pool for s in row}) != 1782):
        raise ValueError("overlap or incorrect partition sizes")
    return groups


def _verify_novel(root, parts):
    previous = {}
    for tag in ("1000", "1050"):
        previous.update(read_json(root / "runs" / tag / "manifest.json")["splits"])
    if not previous.keys().isdisjoint(parts):
        raise ValueError("reused partition name")
    check_novel(root, {**previous, **parts})


def register(timer):
    root = timer.root
    plan, _ = settings(root)
    folder = root / REGISTRY
    path = folder / "manifest.json"
    fresh = not path.is_file()
    if fresh and any(d.name != "1100" for d in (root / "runs").glob("11[0-9][0-9]")):
        raise ValueError("cannot replace the original registration")
    parts = {}
    data = dict(protocol=hash_file(root / DOC), counts=COUNTS, splits=parts,
                config=store(folder / "config.json", plan, timer, create=fresh),
                shift=store(folder / "shift.json", height_shift(), timer, create=fresh))
    enroll = roster(plan)
    for name, (seed, ids) in enroll.items():
        timer.between()
        # Preserve the same canonical file digests as earlier studies for novelty checks.
        pools = assignment(name, seed)
        files = {role: hash_bytes(canonical(pools[role])+b"\n") for role in ROLE}
        archives = {}
        for role in ROLE:
            target = folder / name / (role+".json.gz")
            if target.is_file():
                encoded = target.read_bytes()
                if gzip.decompress(encoded) != canonical(pools[role]):
                    raise ValueError("changed partition: "+name)
            else:
                encoded = gzip.compress(canonical(pools[role]), compresslevel=8, mtime=0)
            archives[role] = store(target, encoded, timer, create=fresh)
        parts[name] = dict(seed=seed, seeds=ids, files=files, archives=archives)
        if fresh:
            checkpoint(root, "python run.py support register", "1100", name, len(parts), len(enroll))
    _verify_novel(root, parts)
    data["identity"] = fingerprint(data)
    store(path, data, timer, create=fresh)
    print("Registered", len(parts), "partitions", sum(len(r["seeds"]) for r in parts.values()),
          "student seeds", data["identity"], flush=True)
    return data


def registered(root):
    plan, base = settings(root)
    folder = root / REGISTRY
    result = read_json(folder / "manifest.json")
    entries = {name: (v["seed"], v["seeds"]) for name, v in result["splits"].items()}
    if (result["identity"] != fingerprint({k: v for k, v in result.items() if k != "identity"})
            or checked(folder / "config.json", result["config"]) != plan
            or hash_file(root / DOC) != result["protocol"] or result["counts"] != COUNTS
            or list(entries.items()) != sorted(roster(plan).items())):
        raise ValueError("changed support enrollment")
    return plan, base, result


def pools(root, data, name, role):
    if name not in data["splits"]:
        raise ValueError("unregistered split")
    allowed = ("train", "sealed", "shift") if name[:2] in CONFIRM else ("train", "dev")
    if role not in allowed:
        raise ValueError("not an available panel role")
    folder = root / REGISTRY
    if role == "shift":
        return checked(folder / "shift.json", data["shift"])
    info = data["splits"][name]
    result = checked(folder / name / (role+".json.gz"), info["archives"][role])
    if (list(map(len, result)) != COUNTS[role] or
            hash_bytes(canonical(result)+b"\n") != info["files"][role]):
        raise ValueError("changed assignment")
    return result
