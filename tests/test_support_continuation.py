"""Two volumes must cover exactly the preselected training pairs, once and in order."""
import gzip
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from autocurriculum.codec import canonical, hash_file
from autocurriculum.precision.run import label
from autocurriculum.support import continuation
from autocurriculum.support.workflow import envelope


class VolumeTests(TestCase):
    def test_exact_prefix_including_order_at_a_partition_boundary(self):
        keys = ["z", "b", "a", "c"]
        self.assertEqual(continuation.partition(keys, ["b.json.gz", "z.json.gz"]),
                         (["z", "b"], ["a", "c"]))
        for keys_, names in [(keys, []), (keys, ["b"]), (keys, ["z", "a"]), (keys, keys),
                             (keys, ["z", "z"]), (keys, ["z", "x"]), (["z", "z"], ["z"])]:
            with self.subTest(names=names), self.assertRaises(ValueError):
                continuation.partition(keys_, [k+".json.gz" for k in names])

    def test_prefix_is_checked_and_aggregated_without_retraining(self):
        groups = [("SC01", 10, 11), ("SC01", 13, 12), ("SC02", 14, 15)]
        jobs = list(map(label, groups))
        meta = dict(plan=dict(bytes=2000), jobs=jobs, digest="registered")
        timer, results = Mock(), Mock()
        lock = {"files": {k: "receipt" for k in jobs}}
        with (TemporaryDirectory(dir=Path(__file__).resolve().parents[1]) as td,
              patch.object(continuation, "groups", return_value=groups),
              patch.object(continuation, "load", return_value=([], None, None)),
              patch.object(continuation.credit, "produce") as train):
            root = Path(td)
            (root/"manifest.json").write_bytes(b"{}")
            (root/"parts").mkdir()
            for i, key in enumerate(jobs[:2]):
                record = dict(key=key, peak=200-i, seconds=3+i, contributions=[], manifest="registered")
                part = root/"parts"/(key+".json.gz")
                part.write_bytes(gzip.compress(canonical(envelope(record)), mtime=0))

            def read():
                return continuation.bind_prefix(timer, SimpleNamespace(cfg={}), lock, root, meta, results)

            prefix, tail = read()
            self.assertEqual((list(prefix["files"]), tail), (jobs[:2], jobs[2:]))
            self.assertEqual(prefix["files"][jobs[1]], hash_file(part))
            self.assertEqual((prefix["seconds"], prefix["longest"], prefix["peak"]), (7., 4, 200))
            self.assertEqual(results.add.call_count, 2)
            train.assert_not_called()
            part.write_bytes(gzip.compress(canonical(envelope(dict(record, key=jobs[0]))), mtime=0))
            with self.assertRaisesRegex(ValueError, "changed training attribution"):
                read()
            (root/"summary.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "first volume"):
                read()
