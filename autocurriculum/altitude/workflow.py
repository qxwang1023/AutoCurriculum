"""Serial admission, sealed original replication, and the one high-altitude comparison."""

from hashlib import sha256

from ..replication.enrollment import NAMES, require
from ..replication.evidence import MATCH as GATE, T, VERIFY, Y, practice_bytes, verify_payloads
from ..replication.flights import offline
from ..replication.practice import matching, reconstruct
from .capacity import ARMS, HEADER, HIGH, INDEX, MATCH, PEOPLE, PRIOR
from .estimation import published
from .evidence import Store, observation_block, old_proof, practice_proof
from .protocol import Program
from .scoring import evaluate

OLD_FLIGHTS = 2 * PEOPLE * 355 * 21 * 16


def open_store(timer):
    timer.begin()
    with timer.batch():
        timer.space()
        return Store(Program.open(timer))


def save(store, report, key, value=None):
    with store.timer.batch():
        store.append(key, value)
        report.saved(key)


def initialize(store, report):
    require(not store.records, "the program is already bound")
    save(store, report, HEADER)


def checked_practice(old, training):
    """Return the actual T payload including the student's recomputed policy digest."""
    limits = old.study.plan["match"]
    name = training.name
    digest, gate = training.receipt(limits)
    payload = practice_bytes(digest, gate)
    require((digest, gate) == old.training(name) and payload == old.data[T[name]]
            and gate.passes(limits), "incorrect practice reconstruction " + name)
    return payload


def practice(store, report, *, check_only=False):
    """Reference-implementation pass with no evaluation role. Restart the pool from split one."""
    require(HEADER in store.records, "bind the study before the practice check")
    require(not check_only or MATCH in store.records, "missing practice receipt")
    if MATCH in store.records and not check_only:
        return 0
    timer = store.timer
    old = store.program.previous
    limits = old.study.plan["match"]
    live, peer, payloads = [], [], []
    for name in NAMES:
        prior = reconstruct(old.study, name, reference=True, progress=report.cost)
        with timer.batch():
            require(prior.name == name, "wrong practice reconstruction")
            payloads.append(checked_practice(old, prior))
            live.extend(prior.rows["live"])
            peer.extend(prior.rows["peer"])
            report.verified("practice", name)
    with timer.batch():
        require(len(live) == len(peer) == 720, "missing practice rows")
        gate, _ = matching(live, peer, limits)
        require(gate == old.gate() and gate.passes(limits), "pooled practice check failed")
        payload = verify_payloads(p[:32] for p in payloads) + GATE.pack(*gate.values())
        require(payload == old.data[VERIFY], "changed pooled check")
        proof = sha256(b"".join(payloads) + payload).digest()
    if check_only:
        with timer.batch():
            require(proof == practice_proof(old), "changed practice receipt")
            store.program.unchanged()
            store.unchanged()
    else:
        save(store, report, MATCH, proof)
    return len(payloads)


def admit(old, training):
    """Check the whole held-out 355 × 21 × 16 outcome stream against the sealed Y."""
    with old.timer.batch():
        first = checked_practice(old, training)
    result = offline(old, training)
    with old.timer.batch():
        last = result.primary()
        require(result.name == training.name and last == old.data[Y[training.name]],
                "changed original held-out evaluation " + training.name)
        require(first == checked_practice(old, training), "practice changed during original recheck")
        return first + last


def group_limit(limit, jobs):
    require(limit is None or type(limit) is int and 1 <= limit <= len(jobs), "incorrect block count")


def continuing(store, jobs, resume):
    require(resume or not any(key in store.records for key in jobs) and store.pending is None,
            "continue the partially completed stage with --resume")


def verify(store, report, *, limit=None, resume=False):
    """All 36 production replications must pass before any high-grid policy evaluation."""
    require(MATCH in store.records, "complete the pooled practice check first")
    group_limit(limit, PRIOR)
    continuing(store, PRIOR, resume)
    old = store.program.previous
    done = 0
    for key, names in PRIOR.items():
        if key in store.records:
            continue
        proof = sha256()
        for name in names:
            training = reconstruct(old.study, name, progress=report.cost)
            require(training.name == name, "wrong original evaluation split")
            proof.update(admit(old, training))
            report.verified("verify", name, old_flights=OLD_FLIGHTS)
        save(store, report, key, proof.digest())
        done += 1
        if done == limit:
            break
    return done


def admitted_policies(store, name, report, *, reference=False):
    """Detach the two arms only after checking both original receipts once more."""
    require(store.ready and name in NAMES, "a complete prior pass is required")
    old = store.program.previous
    with store.timer.batch():
        store.program.unchanged()
        store.unchanged()
    training = reconstruct(old.study, name, reference=reference, progress=report.cost)
    require(training.name == name, "different training split")
    actual = admit(old, training)
    with store.timer.batch():
        require(sha256(actual).digest() == old_proof(old, (name,)), "changed admission")
        store.unchanged()
        old.unchanged()
        return training.policies(ARMS)


def high_block(store, key, report, *, reference=False, stage="score"):
    """No intermediate scores leave the block. Only a writer or a verifier receives its bytes."""
    require(store.ready and key in HIGH, "original admission incomplete")
    study = store.program.previous.study
    result = []
    for name in HIGH[key]:
        policies = admitted_policies(store, name, report, reference=reference)
        row = evaluate(store.timer, name, tuple(study.panel[name]["seeds"]), policies,
                       store.program.bins, study.original["arms"]["live"]["fuel"])
        report.verified(stage, name, old_flights=OLD_FLIGHTS, flights=row.flights, ticks=row.ticks)
        result.append(row)
    return observation_block(key, result)


def score(store, report, *, limit=None, resume=False):
    """One append per four whole splits, then one footer. No inference here."""
    require(store.ready, "complete all 36 original checks first")
    group_limit(limit, HIGH)
    continuing(store, HIGH, resume)
    if INDEX in store.records:
        return 0
    done = 0
    for key in HIGH:
        if key in store.records:
            continue
        save(store, report, key, high_block(store, key, report))
        done += 1
        if done == limit:
            break
    if store.next_key == INDEX:
        save(store, report, INDEX)
    return done


def replay(store, report, *, split=None, reference=False, pooled=False):
    """Read-only. A requested member expands to its entire four-split trajectory proof."""
    with store.timer.batch():
        release = published(store)
        require(split is None or split in NAMES, "unknown replay split")
    if pooled:
        practice(store, report, check_only=True)
    n = 0
    for key, names in HIGH.items():
        if split is not None and split not in names:
            continue
        body = high_block(store, key, report, reference=reference, stage="replay")
        with store.timer.batch():
            store.unchanged()
            require(body == store.records[key][:-32], "different counts or trajectories " + key)
            n += len(names)
    with store.timer.batch():
        require(n == (4 if split else len(NAMES)) and published(store) == release, "incomplete replay")
    return n
