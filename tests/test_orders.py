"""No fitting. Hand-built policies test evidence, controls, clocks and fail-closed reads."""
from base64 import b64encode
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zlib

from autocurriculum.codec import ROOT, hash_file
from autocurriculum.orders.baseline import independent_search, physical_control
from autocurriculum.orders.budget import NEW_LIMIT, ReplayBudget
from autocurriculum.orders.evidence import Series, packed, unpacked
from autocurriculum.orders.flight import BASE, ORDERS, SCOPES, TABLES, choose, eligible, fly, kind, launch_control
from autocurriculum.orders.inputs import Policy, Unknown, checked_frames, registration
from autocurriculum.runtime import Pause, exclusive


def model(rows):
    return Policy(lambda h, v, f: min(f, 4), rows)


class Orders(unittest.TestCase):
    def test_registered_families(self):
        plan = registration(ROOT)
        self.assertEqual(list(ORDERS), plan["orders"])
        self.assertEqual(list(SCOPES), plan["changes"])
        self.assertEqual(plan["primary"], ["SH", "live", "peer", "both", "end"])
        self.assertEqual(plan["fuel"], ["joint", "live"])

    def test_all_orders_and_fuel(self):
        for f in range(25):
            for m in range(2 << min(f, 2)):
                options = {j for j in range(3) if f >= j and (not m or m >> j & 1)}
                self.assertEqual(set(eligible(m, f)), options)
                for seq in permutations(range(3)):
                    order = "".join(map(str, seq))
                    a = next(j for j in seq if j in options)
                    for scope in SCOPES:
                        change = scope == "both" or (m == 0) == (scope == "empty")
                        expected = a if change else min(options)
                        self.assertEqual(choose(m, f, order, scope), expected)
                        self.assertEqual(TABLES[scope, order][min(f, 2)][m], expected)
        self.assertTrue(all(TABLES[s, "012"] == BASE for s in SCOPES))

    def test_missing_and_all_way_tie_are_different(self):
        self.assertEqual(kind(0), "empty")
        self.assertEqual(kind(7), "tie")
        self.assertEqual(kind(4), "strict")
        self.assertEqual(choose(0, 2, "201", "empty"), 2)
        self.assertEqual(choose(7, 2, "201", "empty"), 0)
        self.assertEqual(choose(6, 2, "021", "tie"), 2)
        self.assertEqual(choose(2, 2, "210", "both"), 1)

    def test_bad_masks_and_unaffordable_commands(self):
        for m in (-1, 8, 1.0, False, True, None, "0"):
            with self.assertRaises(ValueError):
                kind(m)
            with self.assertRaises(ValueError):
                choose(m, 3, "012", "both")
        for m, f in ((2, 0), (3, 0), (4, 1), (6, 1), (7, 1)):
            with self.assertRaises(Unknown):
                choose(m, f, "210", "tie")
        for order in ("011", "123", "01", "", None):
            with self.assertRaises(ValueError):
                choose(3, 3, order, "tie")
        for f in (-1, True, 1.5):
            with self.assertRaises(ValueError):
                eligible(0, f)

    def test_zero_only_on_absence(self):
        s = (1, 0, 0)
        self.assertEqual(model({}).mask(s), 0)
        self.assertEqual(fly(model({}), s, TABLES["both", "210"]).actions, bytes([0]))
        for value in (0, 2, 4, 8, None, False):
            with self.assertRaises(Unknown):
                model({s: value}).mask(s)
        for bad in ((0, 1, 3), (41, 0, 2), (3, 32, 2), (4, -33, 8), (4, -2, 25)):
            with self.assertRaises(Unknown):
                model({}).mask(bad)
        with self.assertRaises(Unknown):
            Policy(lambda *_: 3, {}).mask(s)

    def test_frames_refuse_invalid_changes(self):
        # key for height one, zero velocity, zero fuel is 768.
        key = bytes([255, 255, 255, 3])
        def read(tail):
            text = b64encode(zlib.compress(key + bytes(tail))).decode("ascii")
            return checked_frames(text, lambda: None)
        for tail in ([8, 0], [10, 0], [9], [9, 9, 0], [169, 0], [0]):
            with self.assertRaises(ValueError):
                read(tail)
        frames = read([9, 0])
        self.assertEqual(frames[0], {})
        self.assertEqual(frames[-1][1, 0, 0], 1)
        with self.assertRaises(TypeError):
            frames[-1][1, 0, 0] = 2

    def test_requery_after_fork(self):
        # A coasting start hits (1,-1,2), whereas a burn reaches (2,0,1).
        p = model({(1, -1, 2): 4, (2, 0, 1): 2})
        old = fly(p, (2, 0, 2))
        new = fly(p, (2, 0, 2), TABLES["empty", "102"])
        self.assertEqual(old.actions, bytes([0, 2, 0]))
        self.assertEqual(new.actions, bytes([1, 1, 0, 0]))
        self.assertEqual(new.masks, bytes([0, 2, 0, 0]))
        self.assertEqual((old.outcome, new.outcome), ("soft", "crash"))
        self.assertEqual(list(new.positions())[1][1], (2, 0, 1))
        self.assertEqual(new, fly(p, (2, 0, 2), once=(1, 1)))

    def test_negative_control_including_failure(self):
        for start, rows in (((1, 0, 0), {(1, 0, 0): 1}), ((1, -1, 2), {(1, -1, 2): 1})):
            p = model(rows)
            trace = fly(p, start)
            self.assertTrue(trace.strict)
            for rule in TABLES.values():
                self.assertEqual(fly(p, start, rule), trace)

    def test_limited_local_change(self):
        start = (15, -4, 8)
        self.assertEqual(physical_control(), [{1: "11222"}, {0: "02222"}])
        self.assertEqual(independent_search((1, -2, 2), 1), {2: "2"})
        self.assertEqual(independent_search((2, 0, 0), 1), {})
        self.assertEqual(launch_control(model({}), start).actions[:2], bytes([1, 0]))
        for mask in range(1, 8):
            p = model({(15, -4, 4): mask})
            self.assertEqual(launch_control(p, start), fly(p, start))
        with self.assertRaises(ValueError):
            launch_control(model({}), (14, -4, 8))
        with self.assertRaises(ValueError):
            fly(model({}), (1, 0, 0), once=(1, 2))


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(dir=ROOT / ".work" if (ROOT / ".work").is_dir() else ROOT)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "runs").mkdir()
        self.timer = ReplayBudget(2, self.root)
        self.timer.begin()

    def test_stop_retained_inside_batch(self):
        with self.assertRaises(Pause):
            with self.timer.batch():
                (self.root / "STOP_REQUESTED").touch()
                self.timer.check()
        self.assertTrue((self.root / "STOP_REQUESTED").is_file())
        with self.assertRaises(Pause):
            with self.timer.batch():
                self.fail()

    def test_memory_and_outer_wall(self):
        with patch("autocurriculum.orders.budget.working_set_peak", return_value=900 * 2**20):
            with self.assertRaises(Pause):
                self.timer.check()
        with self.assertRaises(Pause):
            with self.timer.batch():
                self.timer.outer_end = 0.0
                self.timer.between()

    def test_new_and_old_limits(self):
        with self.timer.batch():
            with self.assertRaises(Pause):
                self.timer.reserve(NEW_LIMIT+1)
            self.timer.used_bytes = 64_999_999
            with self.assertRaises(Pause):
                self.timer.reserve(1)
            self.timer.used_bytes = 1
            self.timer.since = 235_929_599
            with self.assertRaises(Pause):
                self.timer.reserve(1)

    def test_packed_guard(self):
        path = self.root / "record"
        payload = packed("foo", "SC01", [[3, 0]], .25)
        path.write_bytes(payload)
        self.assertEqual(unpacked(path, "foo", "SC01")[0], [[3, 0]])
        for tag, split in (("bar", "SC01"), ("foo", "SC02")):
            with self.assertRaises(ValueError):
                unpacked(path, tag, split)
        for blob in (payload[:-2], payload + b"unconsumed", payload.replace(b"SC01", b"SC11")):
            path.write_bytes(blob)
            with self.assertRaises(ValueError):
                unpacked(path, "foo", "SC01")

    def test_lock_and_write_once(self):
        with exclusive(self.root):
            with self.assertRaises(Pause):
                with exclusive(self.root):
                    self.fail()
        with self.timer.batch():
            self.timer.write_once("x.bin", b"a")
            path = self.timer.folder / "x.bin"
            stamp = path.stat().st_mtime_ns
            self.timer.write_once("x.bin", b"a")
            self.assertEqual(path.stat().st_mtime_ns, stamp)
            with self.assertRaises(ValueError):
                self.timer.write_once("x.bin", b"b")
            with self.assertRaises(ValueError):
                self.timer.write_once("../x.bin", b"b")
            self.assertEqual(path.read_bytes(), b"a")

    def test_intact_temp_is_counted_and_promoted_once(self):
        # Interrupt after flushing an ordinary payload, before the rename.
        folder = self.timer.folder
        folder.mkdir()
        partial = folder/".a.bin.tmp"
        partial.write_bytes(b"exactly this payload")
        before = partial.stat()
        again = ReplayBudget(2,self.root)
        again.begin()
        self.assertEqual(again.new_bytes,before.st_size)
        balance = again.used_bytes,again.since,again.new_bytes
        with again.batch():
            digest = again.write_once("a.bin",b"exactly this payload")
            self.assertEqual(hash_file(folder/"a.bin"),digest)
            self.assertEqual((folder/"a.bin").stat().st_mtime_ns,before.st_mtime_ns)
            self.assertFalse(partial.exists())
            self.assertEqual(again.write_once("a.bin",b"exactly this payload"),digest)
        self.assertEqual((again.used_bytes,again.since,again.new_bytes),balance)

    def test_truncated_temp_and_stop_preserve_prior_evidence(self):
        folder = self.timer.folder
        folder.mkdir()
        partial = folder/".b.bin.tmp"
        partial.write_bytes(b"broken")
        digest = hash_file(partial)
        when = partial.stat().st_mtime_ns
        fresh = ReplayBudget(2,self.root)
        fresh.begin()
        with fresh.batch():
            with self.assertRaisesRegex(Pause,"incomplete temporary file"):
                fresh.write_once("b.bin",b"broken and unfinished")
            self.assertFalse((folder/"b.bin").exists())
        with self.assertRaises(Pause):
            with fresh.batch():
                (self.root/"STOP_REQUESTED").touch()
                fresh.write_once("b.bin",b"broken")
        self.assertTrue((self.root/"STOP_REQUESTED").is_file())
        self.assertEqual((hash_file(partial),partial.stat().st_mtime_ns),(digest,when))
        self.assertFalse((folder/"b.bin").exists())
        self.assertEqual(fresh.new_bytes,len(b"broken"))

    @patch("autocurriculum.orders.evidence.provenance",return_value=dict(source="sample"))
    def test_interruption_after_last_unit_before_index(self,_):
        def series():
            return Series(self.timer,"audit",[],["a","b"],create=True)
        def interrupt(key):
            self.assertEqual(key,"b")
            raise Pause("interrupt after flush")
        with self.timer.batch():
            s = series()
            s.compute("a",lambda:[0])
            with self.assertRaisesRegex(Pause,"interrupt after flush"):
                s.compute("b",lambda:[1],after_write=interrupt)
            before = [(hash_file(p),p.stat().st_mtime_ns) for p in s.paths.values()]
            self.assertFalse(s.index.exists())
            repeat = series()
            self.assertFalse(repeat.closed)
            with self.assertRaises(ValueError):
                list(repeat.all())
            for key in repeat.keys:
                self.assertFalse(repeat.compute(key,self.fail))
            proof = repeat.close()
        with self.timer.batch():
            resumed = series()
            self.assertTrue(resumed.closed)
            self.assertEqual(resumed.summary(),proof)
            for j,key in enumerate(resumed.keys):
                self.assertFalse(resumed.compute(key,lambda:[j],verify=True))
            self.assertEqual(before,[(hash_file(p),p.stat().st_mtime_ns) for p in resumed.paths.values()])

    @patch("autocurriculum.orders.evidence.provenance", return_value=dict(source="sample"))
    def test_partial_and_complete(self, _):
        def series():
            return Series(self.timer, "audit", [], ["SC01", "SC02"], create=True)
        with self.timer.batch():
            store = series()
            store.compute("SC01", lambda: [10])
            path = store.paths["SC01"]
            digest = hash_file(path)
            with self.assertRaises(ValueError):
                list(store.all())
            resumed = series()
            self.assertFalse(resumed.compute("SC01", self.fail))
            self.assertEqual(hash_file(path), digest)
            resumed.compute("SC02", lambda: [20])
            resumed.close()
            self.assertEqual(list(series().all()), [("SC01", [10]), ("SC02", [20])])
            with self.assertRaises(ValueError):
                resumed.compute("SC02", lambda: [21], verify=True)
            path.unlink()
            with self.assertRaises(FileNotFoundError):
                series()
