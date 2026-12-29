"""Write-once stages. Only a verified complete program may decode held-out outcomes."""
from .enrollment import NAMES, require
from .evidence import (CHECK, CLOCK, F, FIXED, INDEX, MATCH, PLAN, RESULT, T, TOTAL,
                       TRAIN, VERIFY, Y, practice_bytes, verify_payloads)
from .flights import offline
from .practice import matching, reconstruct
from .protocol import Study


def check_program(store):
    """A long computation must finish with exactly the program it began with."""
    store.unchanged()
    require(Study.open(store.timer) == store.study, "program changed during pass")


def initialize(store):
    with store.timer.batch():
        require(not store.data, "a study is already bound")
        store.append(PLAN, store.study.identity)
        store.unchanged()


def ready(store, key, clock):
    if clock:
        require(INDEX in store.data, "the primary study must be sealed first")
    require(key in store.data, "missing prerequisite " + key)


def train(store, report, *, clock=False, resume=False, after_write=None):
    """A checkpoint is either a full primary split or a fixed-course group of six."""
    ready(store, PLAN, clock)
    end = FIXED if clock else TRAIN
    jobs = F if clock else {key: (name,) for name, key in T.items()}
    require(resume or not any(k in store.data for k in jobs), "continue training with --resume")
    if end in store.data:
        return 0
    study, timer = store.study, store.timer
    new = 0
    for key, group in jobs.items():
        if key in store.data:
            continue
        payload = bytearray()
        for name in group:
            record = reconstruct(study, name, clock=clock, progress=report.cost)
            with timer.batch():
                if clock:
                    payload.extend(record.digest)
                else:
                    payload.extend(practice_bytes(*record.receipt(study.plan["match"])))
        with timer.batch():
            store.append(key, bytes(payload))
            if after_write:
                after_write(key)
            new += len(group)
            report.saved(key)
    with timer.batch():
        check_program(store)
        store.append(end, store.root_for(end))
        store.unchanged()
    return new


def verify(store, report, *, clock=False):
    """Independent trainer and audit for *all* splits. No evaluation role in this pass."""
    ready(store, FIXED if clock else TRAIN, clock)
    end = CHECK if clock else VERIFY
    if end in store.data:
        return 0
    study, timer = store.study, store.timer
    live, controls, proofs = [], [], []
    limits = study.plan["match"]
    for name in NAMES:
        prior = reconstruct(study, name, reference=True, progress=report.cost)
        with timer.batch():
            digest, gate = prior.receipt(limits)
            require((digest, gate) == store.training(name), "incorrect reconstruction " + name)
            live.extend(prior.rows["live"])
        if clock:
            fixed = reconstruct(study, name, reference=True, clock=True, progress=report.cost)
            with timer.batch():
                digest = fixed.digest
                require(digest == store.clock_training(name), "incorrect fixed-course reconstruction " + name)
                controls.extend(fixed.rows["clock"])
        else:
            controls.extend(prior.rows["peer"])
        proofs.append(digest)
        report.verified(name)
    with timer.batch():
        check_program(store)
        overall, _ = matching(live, controls, limits, clock=clock)
        codec = CLOCK if clock else MATCH
        payload = verify_payloads(proofs) + codec.pack(*overall.values())
        store.append(end, payload)
        store.unchanged()
    return len(proofs)


def score(store, report, *, clock=False, resume=False):
    """Reconstruct each previously sealed policy before reading the evaluation role."""
    ready(store, CHECK if clock else VERIFY, clock)
    end = RESULT if clock else INDEX
    require(clock or resume or not any(k in store.data for k in Y.values()),
            "continue evaluation with --resume")
    if end in store.data:
        return 0
    study, timer = store.study, store.timer
    fixed, totals = [], [0]*5
    new = 0
    for name in NAMES:
        if not clock and Y[name] in store.data:
            continue
        training = reconstruct(study, name, clock=clock, progress=report.cost)
        result = offline(store, training, clock=clock)
        with timer.batch():
            if clock:
                fixed.append(result.digest)
                totals = [x+y for x, y in zip(totals, result.fixed_counts(), strict=True)]
                report.verified(name)
            else:
                store.append(Y[name], result.primary())
                report.saved(Y[name])
        new += 1
    with timer.batch():
        check_program(store)
        payload = (verify_payloads(fixed) + TOTAL.pack(*totals)) if clock else store.root_for(INDEX)
        store.append(end, payload)
        store.unchanged()
    return new


def replay(store, report, *, clock=False, visitor=None, names=NAMES, reference=False):
    """Read-only verification. A partial replay can check a case but cannot infer a mean."""
    ready(store, RESULT if clock else INDEX, clock)
    require(names and tuple(n for n in NAMES if n in names) == tuple(names), "unknown replay range")
    require(not clock or tuple(names) == NAMES, "verify the entire fixed-course commitment")
    study, timer = store.study, store.timer
    fixed, totals = [], [0]*5
    for name in names:
        training = reconstruct(study, name, reference=reference, clock=clock, progress=report.cost)
        result = offline(store, training, clock=clock)
        with timer.batch():
            if clock:
                fixed.append(result.digest)
                totals = [x+y for x, y in zip(totals, result.fixed_counts(), strict=True)]
            else:
                require(result.primary() == store.data[Y[name]], "changed observation " + name)
        # A visitor may only build derived output in memory. The aggregate must pass first
        # before the caller can publish anything, including a partial fixed-control result.
        if visitor is not None:
            visitor(training, result)
        report.verified(name)
    with timer.batch():
        if clock:
            require(verify_payloads(fixed) + TOTAL.pack(*totals) == store.data[RESULT],
                    "changed fixed-course observations")
        check_program(store)
    return len(names)
