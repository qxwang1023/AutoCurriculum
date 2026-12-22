"""Build small interactive data from training records. Never rescore a sealed start."""
from collections import Counter
from statistics import fmean

from .batches import load_manifest, load_pool, paths, receipt_for
from .codec import ROOT, fingerprint, read_json, write_json
from .metrics import column_means
from .results import CORE
from .sealed import read_lock, read_score
from .snapshots import read_raw, unpack
from .student import Student, encode
from .teachers import make
from .training import job_id
from .world import HORIZON, rollout, step


# All four are training starts. Illustrations never enter evaluation summaries.
CASES = ((16, 1, 12), (6, -4, 6), (9, -1, 6), (9, -1, 20))


def lesson_history(raw, groups, cfg, cases):
    """Recover the reasons *at the actual draw*, before observing its outcome."""
    teacher = make(raw["method"], list(map(len, groups)), cfg["teacher"])
    histories = [[] for _ in cases]
    lookup = {s: i for i, s in enumerate(cases)}
    tick = 0
    for b, i, seq, outcome in raw["records"]:
        state = groups[b][i]
        if state in lookup and outcome:
            probs, mode, evidence = teacher.plan(tick, cfg["steps"])
            if mode in ("progress", "positive", "middle", "deficit"):
                evidence = evidence[b]
            if mode == "insufficient":
                evidence = [min(evidence)]
            histories[lookup[state]].append([tick, seq, mode, round(probs[b], 9), evidence])
        if outcome:
            teacher.record(b, outcome == "soft")
        tick += len(seq)
    return histories


def examples(raw, train, config, cases=CASES):
    histories = lesson_history(raw, train, config, cases)
    flights = [[] for _ in cases]
    for snap in raw["snapshots"]:
        model = Student.restore(snap["q"], raw.get("encoding", "width3"))
        for i, state in enumerate(cases):
            result = rollout(model.greedy, state)
            flights[i].append("".join(str(t["action"]) for t in result))
    return dict(flights=flights, draws=histories)


def block_overlap(stored, train, easy_dev, cfg):
    """An explanatory check with development probes only, after the lock."""
    # A shock run begins with the pre-block snapshot.
    first = unpack({**stored, "snapshots": stored["snapshots"][:1]})["snapshots"][0]
    model = Student.restore(first["q"], stored.get("encoding", "width3"))
    easy = set()
    for start in easy_dev:
        for item in rollout(model.greedy, start):
            easy.add(encode(item["before"], model.encoding))
    tick, changed = 0, set()
    for b, ix, seq, _ in stored["records"]:
        if tick >= stored["released"]:
            break
        if tick >= cfg["shock"]["at"]:
            state = train[b][ix]
            for j, ch in enumerate(seq):
                changed.add(encode(state, model.encoding))
                state, _, _ = step(state, int(ch), HORIZON-j)
        tick += len(seq)
    return dict(probe_keys=len(easy), update_keys=len(changed), intersection=len(easy & changed))


def visits_at_start(records, train, target, encoding):
    """Number of training updates to the same encoded row, separated by actual fuel."""
    h0, v0, _ = target
    key = encode(target, encoding)
    visits = Counter()
    for b, ix, seq, _ in records:
        h, v, f = train[b][ix]
        for ch in seq:
            if h == h0 and v == v0 and encode((h, v, f), encoding) == key:
                visits[f] += 1
            a = ord(ch) - 48
            v += a - 1
            f -= a
            h += v
    return visits


def failure_diagnostics(folder, data, target, train, timer):
    meta, cfg = load_manifest(folder)
    lock = read_lock(folder, meta)
    held = load_pool(folder, meta, "sealed")
    b, ix, state = target["bucket"], target["index"], tuple(target["state"])
    if held[b][ix] != state:
        raise ValueError("target state belongs to a different pool")
    encoding = cfg["student"]["encoding"]
    cases, visits, qs, observed = {}, Counter(), [], 0
    for m in CORE:
        cases[m] = []
        for seed in cfg["seeds"]:
            timer.between()
            key = job_id(m, seed, "base")
            end = read_score(folder, key, lock)["curve"][-1]
            commands = end["traces"][b][ix]
            won = end["bits"][b][ix] == "1"
            cases[m].append(dict(seed=seed, actions=commands, won=won))
            raw = read_raw(paths(folder, key)[0])
            visits.update(visits_at_start(raw["records"], train, state, encoding))
            s = Student.restore(raw["snapshots"][-1]["q"], encoding)
            q = s.q.get(encode(state, encoding))
            observed += int(q is not None)
            qs.append(q or [0.0, 0.0, 0.0])
    return dict(examples=cases, won=sum(e["won"] for group in cases.values() for e in group),
                n=len(qs), visits=dict(sorted(visits.items())), mean_q=column_means(qs), observed=observed)


def build_replays(root, study, alternate, timer, *, progress=False):
    folder = root/"runs"/study["number"]
    other = root/"runs"/alternate["number"]
    meta, cfg = load_manifest(folder)
    if meta["pools"] != load_manifest(other)[0]["pools"]:
        raise ValueError("sensitivity uses different starts")
    train = load_pool(folder, meta, "train")
    easy = load_pool(folder, meta, "dev")[0]
    specs = [dict(state=s, bucket=next(b for b, g in enumerate(train) if s in g)) for s in CASES]
    flights, overlaps = {}, {}
    for m in cfg["methods"]:
        flights[m], overlaps[m] = {}, []
        for seed in cfg["seeds"]:
            timer.between()
            base = job_id(m, seed, "base")
            raw = read_raw(paths(folder, base)[0])
            flights[m][str(seed)] = examples(raw, train, cfg)
            block = job_id(m, seed, "shock")
            rec = receipt_for(folder, meta, block)
            if not rec:
                raise ValueError("missing intervention")
            stored = read_json(paths(folder, block)[0])
            item = block_overlap(stored, train, easy, cfg)
            overlaps[m].append(dict(seed=seed, **item))
        if progress:
            print("Bound flights and classroom records", m, flush=True)
    target = study["failure"]
    before = failure_diagnostics(folder, study, target, train, timer)
    after = failure_diagnostics(other, alternate, target, train, timer)
    diagnostics = dict(target={k: v for k, v in target.items() if k != "examples"},
                       original=before, partial=after, block_overlap=overlaps)
    return dict(cases=specs, students=flights), diagnostics
