"""Build or check complete cohort summaries after reading a committed 1151 index."""

from ..codec import canonical, fingerprint
from ..replication.enrollment import require
from .estimation import primary
from .panels import PanelAudit, Progress, ROSTERS
from .publication import combine, identity, read, stage, verify_panel


def predecessor(timer, cohort):
    """Independent arithmetic on old envelopes, separately for each population."""
    if cohort == "NH":
        from tools.altitude_prior import old_panel

        with timer.batch():
            return old_panel(timer.root, timer)["endpoint"]
    from tools.replication_endpoint import historical

    return historical(timer.root, timer)


def one(store, context, main, cohort, command, cross_engine, expected=None):
    from tools.altitude_support import audit

    timer = store.timer
    engine = None
    if cross_engine:
        from tools.altitude_engine import run_js

        engine = run_js
    reference = predecessor(timer, cohort)
    log = Progress(timer, command, cohort)
    try:
        trial = PanelAudit(store, cohort, log, engine)
        trial.replay()
        body = trial.finish(reference, main, audit)
        with timer.batch():
            verify_panel(cohort, body, trial.study.panel, main)
            require(identity(store) == context, "different analysis input after reconstruction")
            if expected is not None:
                require(canonical(body) == canonical(expected), "different published panel " + cohort)
                print("Rebuilt and compared", cohort, "| exact SHA-256", fingerprint(body))
        if expected is None:
            stage(timer, context, cohort, body)
    finally:
        log.finish()


def show_bands(report):
    print("Paired all-six by band. Only NH high carries a confirmatory decision.")
    for cohort in ROSTERS:
        for name in ("original", "bridge", "high"):
            x = report["panels"][cohort]["bands"][name]["overall"]
            live, peer, gap = (100*x[k]/x["denominator"] for k in ("live", "peer", "delta"))
            print(f"{cohort} {name:8s}  live {live:.6f}%  peer {peer:.6f}%  gap {gap:+.6f} pp",
                  "| split W/T/L", *x["signs"])
    print("Analysis checksum", report["checksum"])


def execute(store, args, command):
    """The primary call and evidence check must finish before any transfer controls."""
    main = primary(store)
    with store.timer.batch():
        context = identity(store)
    if args.stage == "view" or args.check:
        saved = read(store, main, context)
        if args.stage == "view":
            if args.json:
                return canonical(saved).decode("utf8")
            show_bands(saved)
            return
    if args.stage == "analyze":
        for cohort in ([args.panel] if args.panel else ROSTERS):
            expected = saved["panels"][cohort] if args.check else None
            one(store, context, main, cohort, command, args.cross_engine, expected)
        if args.panel or args.check:
            return
    else:
        require(args.stage == "combine", "unexpected post-index stage")
    show_bands(combine(store, context, main))
