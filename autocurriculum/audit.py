"""Independent inspection of saved training interactions, before any scoring."""
from statistics import fmean

from .batches import load_manifest, load_pool, paths, receipt_for, run_path
from .codec import ROOT, canonical, fingerprint, read_json, write_json
from .runtime import Budget, checkpoint, exclusive
from .snapshots import read_raw
from .teachers import choose, make
from .training import job_id, jobs, learning_digest, stream


def require(ok, message):
    if not ok:
        raise ValueError(message)


def audit_flight(state, actions, result):
    """Independent arithmetic, including first contact and a strict 24-tick limit."""
    h, speed, fuel = state
    end = ""
    for n, char in enumerate(actions, 1):
        if end or char not in "012":
            raise ValueError("invalid or late action")
        burn = ord(char) - 48
        fuel -= burn
        if fuel < 0:
            raise ValueError("negative fuel")
        speed += burn - 1
        h += speed
        if h <= 0:
            end = "soft" if speed >= -1 else "crash"
        elif h > 40:
            end = "escape"
        elif n == 24:
            end = "timeout"
    require(actions and result == end, "incorrect outcome")


def inspect(raw, dev, config, train_pool, check):
    """Replay the teacher from past outcomes alone, independently of the Q table."""
    sizes = list(map(len, train_pool))
    seed, method = raw["seed"], raw["method"]
    teacher = make(method, sizes, config["teacher"])
    choose_rng = stream(seed, "teacher")
    tasks = [stream(seed, f"start-{i}") for i in range(len(sizes))]
    forced_rng = stream(seed, "intervention")
    shock = raw["variant"] == "shock"
    episode_block = []
    plan = config["shock"]
    budget = config["steps"]
    frames = raw["snapshots"]
    release = raw["released"]
    if shock:
        require(release is not None and release > plan["at"], "missing release")
        expected = [plan["at"], release] + list(range(
            release + plan["stride"], release + plan["until"] + 1, plan["stride"])) + [budget]
    else:
        require(release is None, "unexpected intervention")
        expected = list(range(0, budget + 1, config["stride"]))
    require([f["step"] for f in frames] == expected == [f["step"] for f in dev], "checkpoint clock")
    require([f["label"] for f in frames] == [f["label"] for f in dev], "checkpoint labels")
    require(len(frames) == len(raw["decisions"]), "decision count")
    by_step = dict(zip(expected, raw["decisions"]))
    if not shock:
        require(by_step[0] is None and not frames[0]["q"], "trained initial policy")
    tick = 0
    censored = 0
    for index, (b, ix, commands, result) in enumerate(raw["records"]):
        if index % 256 == 0:
            check()
        forced = shock and plan["at"] <= tick < release
        if forced:
            expected_b = len(sizes) - 1
            expected_ix = forced_rng.randrange(sizes[expected_b])
            decision = [tick, b, ix, "shock", 1.0, []]
            episode_block.append([b, ix])
        else:
            p, rule, evidence = teacher.plan(tick, budget)
            require(abs(sum(p) - 1) < 1e-12 and min(p) >= 0, "invalid distribution")
            expected_b = choose(p, choose_rng)
            expected_ix = tasks[expected_b].randrange(sizes[expected_b])
            decision = [tick, b, ix, rule, p[expected_b], evidence]
        require((b, ix) == (expected_b, expected_ix), "teacher or task stream diverged")
        audit_flight(train_pool[b][ix], commands, result)
        for step in range(tick + 1, tick + len(commands) + 1):
            if step in by_step:
                require(canonical(by_step[step]) == canonical(decision), "incorrect lesson provenance")
        tick += len(commands)
        if not result:
            censored += 1
            require(tick == budget or (shock and tick == plan["at"]), "premature censoring")
        elif not forced:
            teacher.record(b, result == "soft")
    require(tick == budget == raw["steps"], "unequal steps")
    require(len(episode_block) == (plan["episodes"] if shock else 0), "intervention count")
    return dict(steps=tick, episodes=len(raw["records"]), censored=censored,
                block=fingerprint(episode_block) if shock else None)


def audit(number, minutes, *, root=ROOT, start=None, verbose=True):
    folder = run_path(number, root)
    timer = Budget(minutes, root, start=start, allow_acceptance=True)
    timer.between()
    with exclusive(root):
        meta, config = load_manifest(folder)
        train_pool = load_pool(folder, meta, "train")
        records, shared_order, pre = {}, {}, {}
        times, peak = [], []
        cmd = f"python run.py audit --run {number} --minutes 10"
        total = len(meta["jobs"])
        for i, job in enumerate(jobs(config), 1):
            timer.between()
            method, seed, variant = job
            key = job_id(*job)
            receipt = receipt_for(folder, meta, key)
            require(receipt is not None, "missing " + key)
            raw_path, dev_path, _ = paths(folder, key)
            raw, dev = read_raw(raw_path), read_json(dev_path)
            require((raw["method"], raw["seed"], raw["variant"]) == job, "job metadata")
            require(raw.get("encoding", "width3") == config["student"].get("encoding", "width3"), "state encoding")
            require(learning_digest(raw) == receipt["learning"], "learning digest")
            require(receipt["probe_steps"] == 0, "unexpected probe cost")
            for row in dev:
                require([len(s) for s in row["bits"]] == meta["counts"]["dev"], "probe counts")
                require(all(set(s) <= {"0", "1"} for s in row["bits"]), "probe bits")
            entry = inspect(raw, dev, config, train_pool, timer.check)
            records[key] = entry
            if "shock" in config["variants"]:
                if variant == "shock":
                    require(shared_order.setdefault(seed, entry["block"]) == entry["block"], "hard starts differ")
                onset = config["shock"]["at"]
                frame = next((s for s in raw["snapshots"] if s["step"] == onset), None)
                if frame is not None:
                    digest = fingerprint(frame["q"])
                    require(pre.setdefault((method, seed), digest) == digest, "pre-intervention Q changed")
                    entry["pre_q"] = digest
                elif "base" in config["variants"]:
                    raise ValueError("shock time must be on the base grid for comparison")
            times.append(receipt["seconds"])
            peak.append(receipt["peak_bytes"] or 0)
            if i % len(config["methods"]) == 0:
                checkpoint(root, cmd, number, "audit " + key, i, total)
            if verbose and (i == total or i % 40 == 0):
                print(f"[{number} {i}/{total}] verified {key}", flush=True)
        result = dict(identity=meta["identity"], jobs=records, paired_hard_seeds=len(shared_order),
                      total_steps=sum(row["steps"] for row in records.values()),
                      batch_seconds=dict(mean=fmean(times), max=max(times), total=sum(times)),
                      peak_bytes=max(peak), inspected_lesson_count=sum(row["episodes"] for row in records.values()))
        dest = folder/"audit.json"
        if dest.exists():
            require(read_json(dest) == result, "prior audit differs")
        else:
            write_json(dest, result)
        if verbose:
            print(f"Verified {total} batches, {result['total_steps']} steps, {result['inspected_lesson_count']} lessons")
        return result
