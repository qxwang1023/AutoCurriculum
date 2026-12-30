"""Gate failures and process death against synthetic 1151 records in isolated roots."""

from contextlib import contextmanager
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from autocurriculum.altitude import estimation, workflow
from autocurriculum.altitude.capacity import HEADER, HIGH, INDEX, MATCH, PRIOR, SEQUENCE
from autocurriculum.altitude.cli import Progress
from autocurriculum.altitude.evidence import Store
from autocurriculum.altitude.protocol import Budget, PLAN, Reader
from autocurriculum.altitude.scoring import FUEL, Observation
from autocurriculum.codec import ROOT, read_json, write_json
from autocurriculum.replication.enrollment import NAMES, require
from autocurriculum.replication.evidence import MATCH as CODEC, T, VERIFY, Y, practice_bytes
from autocurriculum.replication.practice import Gate
from autocurriculum.runtime import Pause, exclusive

FIXTURE = "1151-isolated-automation-test"
GATE = Gate(0., 0., 0., 0., 1., 0.)


def digest(label):
    return sha256(("fixture " + label).encode("ascii")).digest()


def seeds(name):
    return tuple(range(20 * NAMES.index(name), 20 * (1 + NAMES.index(name))))


def build(study, name, *, reference=False, progress=None):
    """Fake deterministic students, with valid 20-window inputs to the *real* pooled gate."""
    rows = {}
    for arm in ("live", "peer"):
        rows[arm] = [
            dict(seed=seed, method=arm, draws=[[5] * 5] * 20, paid=[[400] * 5] * 20,
                 peer=dict(overlap=1., task_tv=0., padded=0, unused=0)) for seed in seeds(name)]
    return SimpleNamespace(name=name, rows=rows, receipt=lambda _: (digest(name), GATE),
                           policies=lambda arms: tuple((x, tuple(arms)) for x in seeds(name)))


def old_observation(old, training):
    return SimpleNamespace(name=training.name, primary=lambda: digest(training.name + "Y") + bytes(200))


def new_observation(timer, name, people, policies, bins, fuel):
    require(people == seeds(name) and policies == tuple((x, ("live", "peer")) for x in people)
            and bins == () and fuel == FUEL, "incorrect detached input")
    return Observation(name, ((0,) * 5, (0,) * 5), digest(name + "H"), 94560, 945600)


class Guard(Budget):
    def check(self):
        if (ROOT / "STOP_REQUESTED").exists():
            raise Pause("STOP_REQUESTED preserved")
        super().check()


def load(root):
    require(root.resolve() != ROOT and (root / FIXTURE).read_bytes() == b"unit test", "test directory only")
    timer = Guard(2, root=root)
    timer.begin()
    plan = read_json(ROOT / PLAN)
    spec = SimpleNamespace(timer=Reader(timer), plan=plan, panel={n: dict(seeds=list(seeds(n))) for n in NAMES},
                           original=dict(arms=dict(live=dict(fuel=FUEL))))
    data = {T[n]: practice_bytes(digest(n), GATE) for n in NAMES}
    data.update({Y[n]: digest(n + "Y") + bytes(200) for n in NAMES})
    data[VERIFY] = sha256(b"".join(digest(n) for n in NAMES)).digest() + CODEC.pack(*GATE.values())
    old = SimpleNamespace(study=spec, timer=spec.timer, data=data, training=lambda n: (digest(n), GATE),
                          gate=lambda: GATE, unchanged=timer.check)
    program = SimpleNamespace(identity=digest("program"), timer=timer, previous=old, plan=plan,
                              unchanged=timer.check, bins=())
    return Store(program), Progress(timer, "fixture", quiet=True)


@contextmanager
def fixture(root):
    with (exclusive(root), patch.object(workflow, "reconstruct", side_effect=build) as training,
          patch.object(workflow, "offline", side_effect=old_observation) as prior,
          patch.object(workflow, "evaluate", side_effect=new_observation) as high,
          patch.object(estimation, "ROOT", root)):
        store, log = load(root)
        yield SimpleNamespace(store=store, log=log, run=(store, log), training=training, prior=prior, high=high)


def all_stages(case):
    if HEADER not in case.store.records:
        workflow.initialize(*case.run)
    workflow.practice(*case.run)
    workflow.verify(*case.run, resume=True)
    workflow.score(*case.run, resume=True)


def child(root, switch):
    """Exit without cleanup in a real subprocess with an exclusive kernel lock."""
    from autocurriculum.orders import budget

    require(root.resolve() != ROOT and (root / FIXTURE).read_bytes() == b"unit test", "test directory only")
    normal = budget.atomic
    with fixture(root) as case:
        verified = case.log.verified
        saved = case.log.saved

        def edge(stage, name, **data):
            verified(stage, name, **data)
            if switch == "stop" and stage == "score" and name == "NH07":
                (root / "STOP_REQUESTED").write_bytes(b"test only")
                case.store.timer.check()
            if switch == "memory" and stage == "practice" and name == "NH35":
                os._exit(91)

        def finished(key):
            saved(key)
            if switch == "after" and key == "V05.bin":
                os._exit(91)

        def interrupt(path, payload):
            if switch in ("short", "full") and path.name == "H02.bin":
                with path.with_name("." + path.name + ".tmp").open("xb") as stream:
                    stream.write(payload[:89] if switch == "short" else payload)
                    stream.flush()
                    os.fsync(stream.fileno())
                    os._exit(91)
            normal(path, payload)

        case.log.verified = edge
        case.log.saved = finished
        with patch.object(budget, "atomic", interrupt):
            try:
                all_stages(case)
            except Pause as exc:
                if switch == "stop" and str(exc) == "STOP_REQUESTED preserved":
                    raise SystemExit(75)
                raise


class Admission(unittest.TestCase):
    def area(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        (root / FIXTURE).write_bytes(b"unit test")
        return root

    def test_no_practice_no_old_or_high_publication(self):
        with fixture(self.area()) as case:
            for action in (workflow.practice, workflow.verify, workflow.score, workflow.replay):
                with self.assertRaises(ValueError):
                    action(*case.run)
            case.training.assert_not_called()
            case.prior.assert_not_called()
            case.high.assert_not_called()
            with self.assertRaises(ValueError):
                estimation.primary(case.store)

    def test_last_split_practice_failure_and_invalid_pooled_exchange(self):
        for reason in ("digest", "pooled", "threshold"):
            with self.subTest(reason=reason), fixture(self.area()) as case:
                def altered(study, name, **opts):
                    student = build(study, name, **opts)
                    if name == NAMES[-1]:
                        if reason == "digest":
                            student.receipt = lambda _: (bytes(32), GATE)
                        elif reason == "threshold":
                            student.receipt = lambda _: (digest(name), Gate(.0300001, 0., 0., 0., 1., 0.))
                        else:
                            student.rows["peer"][-1]["peer"]["overlap"] = 0.
                    return student

                workflow.initialize(*case.run)
                case.training.side_effect = altered
                with self.assertRaises(ValueError):
                    workflow.practice(*case.run)
                self.assertEqual(case.training.call_count, 36)
                self.assertTrue(all(call.kwargs["reference"] for call in case.training.call_args_list))
                self.assertEqual(case.store.next_key, MATCH)
                case.prior.assert_not_called()
                case.high.assert_not_called()
                with self.assertRaises(ValueError):
                    workflow.verify(*case.run)

    def test_last_old_y_failure_blocks_all_high_flights_and_preserves_earlier_blocks(self):
        root = self.area()
        with fixture(root) as case:
            def altered(old, training):
                result = old_observation(old, training)
                if training.name == NAMES[-1]:
                    result.primary = lambda: bytes(232)
                return result

            workflow.initialize(*case.run)
            workflow.practice(*case.run)
            case.prior.side_effect = altered
            with self.assertRaisesRegex(ValueError, "NH36"):
                workflow.verify(*case.run)
            self.assertEqual(case.prior.call_count, 36)
            self.assertEqual(case.store.next_key, "V06.bin")
            with self.assertRaises(ValueError):
                workflow.score(*case.run)
            case.high.assert_not_called()
            durable = case.store.records.copy()
        with fixture(root) as case:
            self.assertEqual(case.store.records, durable)
            with self.assertRaisesRegex(ValueError, "resume"):
                workflow.verify(*case.run)
            self.assertEqual(workflow.verify(*case.run, resume=True), 1)
            self.assertEqual([x.args[1] for x in case.training.call_args_list], list(NAMES[-6:]))
            case.high.assert_not_called()

    def test_high_pass_checks_t_before_y_and_y_before_each_new_observation(self):
        root = self.area()
        with fixture(root) as case:
            workflow.initialize(*case.run)
            workflow.practice(*case.run)
            workflow.verify(*case.run)
        with fixture(root) as case:
            case.store.program.previous.training = lambda name: (bytes(32), GATE)
            with self.assertRaisesRegex(ValueError, "practice"):
                workflow.score(*case.run)
            case.prior.assert_not_called()
            case.high.assert_not_called()
        with fixture(root) as case:
            case.prior.side_effect = lambda old, student: SimpleNamespace(name=student.name,
                                                                          primary=lambda: bytes(232))
            with self.assertRaisesRegex(ValueError, "held-out"):
                workflow.score(*case.run)
            case.high.assert_not_called()
            self.assertEqual(case.store.next_key, "H01.bin")

    def test_blocks_are_not_individuals_and_there_is_no_early_estimate(self):
        with fixture(self.area()) as case:
            workflow.initialize(*case.run)
            workflow.practice(*case.run)
            self.assertEqual(workflow.verify(*case.run, limit=1), 1)
            self.assertEqual(case.prior.call_count, 6)
            self.assertEqual(workflow.verify(*case.run, resume=True), 5)
            self.assertEqual(workflow.score(*case.run, limit=2), 2)
            self.assertEqual(case.high.call_count, 8)
            with self.assertRaises(ValueError):
                estimation.closure(case.store, "b" * 40)
            with self.assertRaises(ValueError):
                workflow.score(*case.run)
            self.assertEqual(workflow.score(*case.run, resume=True), 7)
            self.assertEqual(case.high.call_count, 36)
            self.assertEqual(case.prior.call_count, 72)
            self.assertEqual(case.training.call_count, 108)
            self.assertEqual(case.log.original, 343526400)
            self.assertEqual(case.log.flights, 3404160)
            self.assertEqual(tuple(case.store.records), SEQUENCE)
            with self.assertRaisesRegex(ValueError, "commit"):
                estimation.primary(case.store)
            write_json(case.store.timer.root / estimation.CLOSURE, estimation.closure(case.store, "b" * 40))
            result = estimation.primary(case.store)
            self.assertEqual(result["signs"], [0, 36, 0])
            self.assertEqual(result["reason"], "inconclusive")
            self.assertTrue(result["no_variation"])
            self.assertEqual(workflow.replay(*case.run, split="NH23", reference=True), 4)
            self.assertEqual([x.args[1] for x in case.high.call_args_list[-4:]], list(NAMES[20:24]))
            self.assertTrue(all(x.kwargs["reference"] for x in case.training.call_args_list[-4:]))
            self.assertEqual(workflow.replay(*case.run, pooled=True), 36)
            self.assertEqual(case.store.next_key, None)

    def test_different_replay_with_same_counts_rejected(self):
        with fixture(self.area()) as case:
            all_stages(case)
            write_json(case.store.timer.root / estimation.CLOSURE, estimation.closure(case.store, "b" * 40))

            def changed(*args):
                from dataclasses import replace
                return replace(new_observation(*args), digest=bytes(32))

            case.high.side_effect = changed
            with self.assertRaisesRegex(ValueError, "trajectories"):
                workflow.replay(*case.run, split="NH32")
            self.assertEqual(tuple(case.store.records), SEQUENCE)

    def test_no_partial_sample_or_unsafe_block_sizes(self):
        for limit in (-1, 0, True, .5, 10):
            with self.assertRaises(ValueError):
                workflow.group_limit(limit, HIGH)
        with self.assertRaises(ValueError):
            workflow.group_limit(7, PRIOR)

    def test_real_process_exit_stop_lock_release_and_exact_resumption(self):
        with fixture(self.area()) as clean:
            all_stages(clean)
            expected = clean.store.records.copy()
        cases = {"memory": MATCH, "after": "V06.bin", "short": "H02.bin",
                 "full": "H02.bin", "stop": "H02.bin"}
        code = ("import sys; sys.path.insert(0,'tests'); from pathlib import Path; "
                "from test_altitude_workflow import child; child(Path(sys.argv[1]),sys.argv[2])")
        for switch, next_key in cases.items():
            with self.subTest(interrupt=switch):
                root = self.area()
                result = subprocess.run([sys.executable, "-S", "-B", "-c", code, str(root), switch],
                                        cwd=ROOT, timeout=60, capture_output=True)
                self.assertEqual(result.returncode, 75 if switch == "stop" else 91, result.stderr[-1000:])
                if switch == "stop":
                    flag = root / "STOP_REQUESTED"
                    self.assertEqual(flag.read_bytes(), b"test only")
                    with self.assertRaises(Pause):
                        load(root)
                    # This is the explicitly marked, synthetic stop file in our isolated directory.
                    self.assertNotEqual(root.resolve(), ROOT)
                    flag.unlink()
                with fixture(root) as case:
                    self.assertEqual(case.store.next_key, next_key)
                    if switch in ("short", "full"):
                        self.assertEqual(case.store.pending[0], next_key)
                    all_stages(case)
                    self.assertEqual(case.store.records, expected)
                    self.assertEqual(case.store.records[INDEX], expected[INDEX])
                    self.assertEqual(case.store.fragment is not None, switch == "short")
                    if switch == "memory":
                        self.assertEqual(case.training.call_args_list[0].args[1], "NH01")
                    if next_key == "H02.bin":
                        self.assertEqual(case.training.call_args_list[0].args[1], "NH05")


if __name__ == "__main__":
    unittest.main()
