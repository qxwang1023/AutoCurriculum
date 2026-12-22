"""Compare the 031 teacher implementations using only stored training lessons."""
from .codec import ROOT, canonical, fingerprint, read_json
from .matched.plan import code_fingerprint, inputs
from .multi.design import batch_key, jobs, load_pool, load_run, study
from .multi.policy_cached import Policy as Cached
from .multi.policy_clock import Policy as Reference
from .multi.runner import load_batch
from .runtime import Budget, exclusive
from .teachers import choose
from .training import stream


def roster(number, root=ROOT):
    """Validate the training sources without accessing evaluation pools or scores."""
    if number in ("031", "040", "041"):
        folder, cfg, meta = load_run(number, root)
        assignment = study(root)[1]
        if assignment["identity"] != meta["assignment"]:
            raise ValueError("changed training assignments")
    elif number == "042":
        folder = root / "runs" / number
        cfg = read_json(folder / "config.json")
        meta = read_json(folder / "manifest.json")
        if (cfg["number"] != number or meta["config"] != fingerprint(cfg)
                or meta["identity"] != fingerprint({k: v for k, v in meta.items() if k != "identity"})
                or meta["jobs"] != [batch_key(*j) for j in jobs(cfg)]
                or meta["source"] != code_fingerprint(cfg["methods"])):
            raise ValueError("changed 042 inputs")
        assignment = None
    else:
        raise ValueError("no registered 031 teacher in that run")
    method = "a031" if number in ("031", "040") else "adaptive"
    recipe = read_json(root / "configs/design/031.json")["recipe"]
    if cfg["methods"][method] != recipe or cfg["steps"] != 40000 or cfg["stride"] != 2000:
        raise ValueError("031 recipe or budget changed")
    keys = [key for key in meta["jobs"] if key.endswith("-" + method)]
    return folder, meta, assignment, recipe, keys


def history(source, key):
    folder, meta, assignment, recipe, keys = source
    if key not in keys:
        raise ValueError("choose a registered 031 training job")
    split, seed, method = key.split("-")
    if assignment is None:
        pool = inputs(folder, meta, split, "train")
    else:
        pool = load_pool(folder.parent.parent, assignment, split, "train")
    info, stamp = load_batch(folder, meta, key)
    raw = info["raw"]
    if (raw["method"] != method or raw["seed"] != int(seed) or raw["steps"] != 40000
            or stamp["extra_steps"] or stamp["decisions"] != fingerprint(raw["decisions"])
            or [s["step"] for s in raw["snapshots"]] != list(range(0, 40001, 2000))):
        raise ValueError("history does not match the training receipt")
    return raw, pool, recipe, stamp["hash"]


def compare(raw, pool, recipe, guard, *, at=None):
    """Check the entire stream, including time boundaries and any censored lesson."""
    budget, seed = raw["steps"], raw["seed"]
    if at is not None and not 0 <= at <= budget:
        raise ValueError("step outside the training budget")
    sizes = list(map(len, pool))
    old, new = Reference(sizes, recipe), Cached(sizes, recipe)
    teachers = [stream(seed, "teacher") for _ in range(2)]
    revisits = [stream(seed, "revisit") for _ in range(2)]
    tasks = [stream(seed, f"start-{i}") for i in range(len(sizes))]
    snapshots, decisions = raw["snapshots"], raw["decisions"]
    if not snapshots or snapshots[0]["step"] != 0 or len(snapshots) != len(decisions) or decisions[0] is not None:
        raise ValueError("invalid initial decision")
    frame, ticks, reused, censored = 1, 0, 0, 0
    previous = sample = None
    for index, (bucket, ix, text, outcome) in enumerate(raw["records"]):
        if index % 128 == 0:
            guard()
        ref, fast = old.plan(ticks, budget), new.plan(ticks, budget)
        if ref != fast:
            raise ValueError(f"different decision at {ticks} steps")
        if fast is previous:
            reused += 1
        previous = fast
        if (choose(ref.probabilities, teachers[0]) != bucket
                or choose(fast.probabilities, teachers[1]) != bucket
                or old.revisit(bucket, revisits[0]) is not None or new.revisit(bucket, revisits[1]) is not None):
            raise ValueError(f"different draw at {ticks} steps")
        if tasks[bucket].randrange(sizes[bucket]) != ix:
            raise ValueError(f"different task at {ticks} steps")
        origin = pool[bucket][ix]
        end = ticks + len(text)
        if at is not None and at <= end and sample is None:
            sample = dict(start=ticks, end=end, bucket=bucket, origin=origin, decision=fast)
        while frame < len(snapshots) and snapshots[frame]["step"] <= end:
            expected = [ticks, bucket, ix, fast.rule, fast.probabilities[bucket], fast.evidence]
            if canonical(decisions[frame]) != canonical(expected):
                raise ValueError(f"different saved decision at frame {frame}")
            frame += 1
        if outcome:
            for policy in (old, new):
                policy.record_lesson(bucket, ix, origin, text, outcome == "soft")
        elif end == budget:
            censored += 1
        else:
            raise ValueError("premature truncation")
        ticks = end
    if ticks != budget or frame != len(snapshots):
        raise ValueError("missing training steps or snapshots")
    guard()
    return dict(steps=ticks, lessons=len(raw["records"]), frames=frame, reused=reused, censored=censored), sample


def explain(number, key, at, start):
    timer = Budget(2, start=start, allow_acceptance=True)
    with exclusive():
        timer.between()
        raw, pool, recipe, _ = history(roster(number), key)
        counts, sample = compare(raw, pool, recipe, timer.check, at=at)
    decision = sample["decision"]
    before = sample["start"]
    _, boost, _ = next(p for p in recipe["schedule"] if before < p[0] * raw["steps"])
    print(f"031 | {key} | training steps {before + 1} to {sample['end']} | before feedback")
    print("Bucket    Wins / Last    Smoothed success    Time weight    Draw probability")
    for i, (wins, n) in enumerate(decision.evidence):
        rate = (wins + recipe["prior_count"] / 2) / (n + recipe["prior_count"])
        mark = ">" if i == sample["bucket"] else " "
        print(f"{mark} B{i+1}       {wins:2d} / {n:2d}             {rate:7.2%}          {boost[i]:5.2f}"
              f"             {decision.probabilities[i]:7.2%}")
    print(f"Training start h,v,f = {sample['origin']} | all {counts['lessons']} draws and"
          f" {counts['frames']} snapshots agree | no new interactions")
