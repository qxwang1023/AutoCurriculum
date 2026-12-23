"""Two independent selection panels. Rankings never read a T measurement."""
from fractions import Fraction

from ..batches import run_path
from ..codec import fingerprint, hash_file, read_json
from ..runtime import checkpoint
from .assign import registered
from .develop import table_rows
from .files import store
from .metrics import balance, fuel_score, summarize, teacher_score
from .plan import study


def order(rows):
    if not rows or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("empty or duplicate candidates")
    return sorted(rows, key=lambda r: (not r["adequate"], -Fraction(r["exact_score"]), int(r["id"])))


def fuel_rank(trial, group):
    value = fuel_score(group)
    return dict(id=trial["id"], adequate=True, score=float(value), exact_score=str(value))


def live_rank(trial, live, yoked, clock, peers, match):
    value, changes = teacher_score(live, yoked, clock)
    stats = summarize(live)[0]
    a = balance(stats, summarize(yoked)[0], match, peers)
    b = balance(stats, summarize(clock)[0], match)
    return dict(id=trial["id"], adequate=a["adequate"] and b["adequate"],
                score=float(value), exact_score=str(value), effects=list(map(float, changes)),
                yoked=a, clock=b)


def binding(root, number, rows_digest):
    folder = root / "runs" / number
    return dict(run=number, input=hash_file(folder / "manifest.json"), raw=rows_digest)


def trial_list(root, start, limit):
    result = []
    for j in range(start, start+limit):
        name = f"{j:03}"
        design = root / "configs/feedback" / (name+".json")
        folder = root / "runs" / name
        if not (design.exists() or folder.exists()):
            continue
        if not design.is_file() or not (folder / "development.json").is_file():
            raise ValueError("finish and summarize every declared trial before selection")
        result.append(name)
    if not result:
        raise ValueError("no completed trial")
    return result


def previous_choice(root, number, registration):
    folder = root / "runs" / number
    record = read_json(folder / "choice.json")
    panel = read_json(folder / "decision.json")
    if (record["assignment"] != registration or record["decision"] != fingerprint(panel)
            or record["ranking"] != order(record["ranking"])
            or record["winner"]["id"] != record["ranking"][0]["id"]
            or record["winner"] not in panel["designs"]):
        raise ValueError("selection history changed")
    return record


def decision(number, timer):
    root = timer.root
    plan, data, _ = registered(root)
    identity = data["identity"]
    limits = plan["limits"]
    if number == "081":
        fuel = previous_choice(root, "060", identity)
        teacher = previous_choice(root, "080", identity)
        if read_json(root / "runs/080/decision.json")["fuel"] != fuel["winner"]["fuel"]:
            raise ValueError("G used another encoding")
        return dict(stage="confirmation", assignment=identity, fuel=fuel["winner"]["fuel"],
                    rule=teacher["winner"]["rule"], fuel_id=fuel["winner"]["id"],
                    teacher_id=teacher["winner"]["id"], fuel_source=fingerprint(fuel),
                    teacher_source=fingerprint(teacher))
    if number not in ("060", "080"):
        raise ValueError("prepare 060, 080 or 081")
    stage = "fuel" if number == "060" else "teacher"
    trials = trial_list(root, 47 if stage == "fuel" else 61, limits[stage])
    result = dict(stage=stage, assignment=identity)
    inputs, ranks, candidates = [], [], {}
    if stage == "teacher":
        chosen = previous_choice(root, "060", identity)
        control = chosen["winner"]["id"]
        result.update(fuel=chosen["winner"]["fuel"], fuel_source=fingerprint(chosen))
        cfg, rows, _, _, digest = table_rows(control, timer)
        if cfg["arms"]["clock"]["fuel"] != result["fuel"]:
            raise ValueError("different E clock encoding")
        clock = rows["clock"]
        inputs.append(binding(root, control, digest))
    for i, run in enumerate(trials, 1):
        timer.between()
        cfg, rows, peers, _, digest = table_rows(run, timer)
        trial = cfg["binding"]["trial"]
        inputs.append(binding(root, run, digest))
        candidates[run] = trial
        if stage == "fuel":
            ranks.append(fuel_rank(trial, rows["clock"]))
        else:
            if cfg["arms"]["live"]["fuel"] != result["fuel"]:
                raise ValueError("E feedback experiment changed fuel")
            ranks.append(live_rank(trial, rows["live"], rows["yoked"], clock,
                                   peers["yoked"], plan["match"]))
        checkpoint(root, f"python run.py feedback prepare --run {number}", number,
                   "ranking "+run, i, len(trials))
    ranking = order(ranks)
    result.update(inputs=inputs, ranking=ranking,
                  designs=[candidates[x["id"]] for x in ranking[:limits["top"]]])
    return result


def verify_decision(folder, cfg, timer):
    plan, data, _ = registered(timer.root)
    number = cfg["number"]
    item = read_json(folder / "decision.json")
    if item != cfg["binding"] or item["assignment"] != data["identity"]:
        raise ValueError("changed decision")
    if number == "081":
        if item != decision(number, timer):
            raise ValueError("confirmation differs from panel winners")
        return
    stage = item["stage"]
    trials = trial_list(timer.root, 47 if stage == "fuel" else 61, plan["limits"][stage])
    if (sorted(x["id"] for x in item["ranking"]) != trials
            or item["ranking"] != order(item["ranking"]) or
            [x["id"] for x in item["designs"]] != [x["id"] for x in item["ranking"][:plan["limits"]["top"]]]):
        raise ValueError("trial list or ranking changed")
    for run in item["inputs"]:
        source = timer.root / "runs" / run["run"]
        if (hash_file(source / "manifest.json") != run["input"] or
                read_json(source / "development.json")["source"] != run["raw"]):
            raise ValueError("selection inputs changed")
    for trial in item["designs"]:
        if read_json(timer.root / "configs/feedback" / (trial["id"]+".json")) != trial:
            raise ValueError("shortlisted recipe changed")
    if stage == "teacher":
        fuel = previous_choice(timer.root, "060", data["identity"])
        if item["fuel_source"] != fingerprint(fuel) or item["fuel"] != fuel["winner"]["fuel"]:
            raise ValueError("fuel choice changed")


def prepare(number, timer):
    folder = run_path(number, timer.root)
    timer.between()
    path = folder / "decision.json"
    frozen = (folder / "manifest.json").exists() or (folder / "batches").exists()
    body = decision(number, timer)
    store(path, body, timer, create=not frozen)
    folder, cfg, meta, _ = study(number, timer, create=True)
    verify_decision(folder, cfg, timer)
    if number == "081":
        from .seal import verify_preflight
        verify_preflight(folder, cfg, meta, timer, create=not (folder / "batches").exists())
        print("Confirmation", body["fuel_id"], body["teacher_id"])
    else:
        print("Selected for panel", [t["id"] for t in body["designs"]])
        for item in body["ranking"]:
            print(item["id"], f"{item['score']:+.8f}", "eligible" if item["adequate"] else "exposure mismatch")
    print(number, len(meta["jobs"]), "jobs", meta["identity"])
    return body


def choose(number, timer):
    if number not in ("060", "080"):
        raise ValueError("rank only the held-out selection panels")
    folder = timer.root / "runs" / number
    plan, data, _ = registered(timer.root)
    cfg, rows, peers, _, digest = table_rows(number, timer)
    verify_decision(folder, cfg, timer)
    panel = cfg["binding"]
    ranks = []
    for trial in panel["designs"]:
        name = trial["id"]
        if number == "060":
            ranks.append(fuel_rank(trial, rows["fuel"+name]))
        else:
            ranks.append(live_rank(trial, rows["live"+name], rows["yoked"+name],
                                   rows["clock"], peers["yoked"+name], plan["match"]))
    ranking = order(ranks)
    win = next(t for t in panel["designs"] if t["id"] == ranking[0]["id"])
    result = dict(assignment=data["identity"], decision=fingerprint(panel), ranking=ranking,
                  evidence=binding(timer.root, number, digest), winner=win)
    store(folder / "choice.json", result, timer)
    print(number, "ranked", [(x["id"], round(x["score"], 8), x["adequate"]) for x in ranking],
          "winner", win["id"], fingerprint(result))
    return result
