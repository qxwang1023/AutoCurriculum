"""Portable report assembly, byte preservation and complete-tree entry points."""

from contextlib import nullcontext, redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import run
from autocurriculum.altitude import analysis, cli, render
from autocurriculum.codec import canonical, hash_bytes, hash_file
from autocurriculum.runtime import Pause


class Publication(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name)
        self.dest = self.folder/render.TARGET
        self.outputs = {render.TARGET:b"{}\n", render.HTML:b"<!doctype html>\n", "altitude_pairs.csv":b"ok\n",
                        render.INDEX:b"index\n"}
        self.guard = lambda: None
        self.dest.write_bytes(self.outputs[render.TARGET])

    def test_publish_after_verify_and_repeat_with_no_writes(self):
        before = self.dest.stat()
        render.publish(self.folder, self.outputs, self.guard, check=False)
        stats = {x.name:x.stat().st_mtime_ns for x in self.folder.iterdir()}
        for check in (True, False):
            render.publish(self.folder, self.outputs, self.guard, check=check)
            self.assertEqual({x.name:x.stat().st_mtime_ns for x in self.folder.iterdir()},stats)
            for key, blob in self.outputs.items():
                self.assertEqual(hash_file(self.folder/key),hash_bytes(blob))
        self.assertEqual(stats[render.TARGET], before.st_mtime_ns)

    def test_missing_and_conflicting_artifacts_do_not_authorize_overwrite(self):
        conflict = self.folder/render.INDEX
        with self.assertRaisesRegex(ValueError, "missing"):
            render.publish(self.folder, self.outputs, self.guard, check=True)
        self.assertEqual(list(self.folder.iterdir()), [self.dest])
        conflict.write_bytes(b"older\n")
        with self.assertRaisesRegex(ValueError, "different offline"):
            render.publish(self.folder, self.outputs, self.guard, check=False)
        self.assertEqual(conflict.read_bytes(), b"older\n")
        self.assertEqual(set(self.folder.iterdir()), {self.dest,conflict})
        for invalid in ("../elsewhere.csv","altitude.js","altitude.tmp","replication.html"):
            with self.assertRaises(ValueError):
                render.publish(self.folder, {invalid:b"?",**self.outputs}, self.guard, check=False)

    def test_interruption_never_advertises_incomplete_delivery(self):
        def guard():
            if (self.folder/render.HTML).exists():
                raise Pause("stop")

        with self.assertRaises(Pause):
            render.publish(self.folder,self.outputs,guard,check=False)
        self.assertFalse((self.folder/render.INDEX).exists())
        old = (self.folder/render.HTML).stat().st_mtime_ns
        render.publish(self.folder,self.outputs,self.guard,check=False)
        self.assertEqual((self.folder/render.HTML).stat().st_mtime_ns,old)
        self.assertTrue((self.folder/render.INDEX).is_file())

    def test_shell_preserves_json_newlines_and_rejects_bad_inputs(self):
        shell = render.source("shell.html")
        record, side = b'{"title":"raw"}\n', b'{"table":"a,b\\n1,2\\n"}\n'
        full = render.embedded(shell, "", "", record, side)
        for value in (record, side):
            self.assertIn(b">"+value+b"</script>",full)
            self.assertIn(hash_bytes(value).encode(),full)
        for bad in (b"bad",b"</script>\n", b"{}\r\n"):
            with self.assertRaises(ValueError):
                render.embedded(shell, "", "", bad, side)
        for bad in (shell+"@@SCRIPT@@",shell.replace("@@STYLE@@",""),shell.replace("@@REPORT@@","@@SHADOW@@")):
            with self.assertRaisesRegex(ValueError,"missing or repeated"):
                render.embedded(bad, "", "", record, side)

    def test_preserve_large_decimal_integers(self):
        item = {"launch":[2**53-1,2**53,-2**53,{"old":10**36}],"value":1.25}
        extra = list(render.external_numbers(item))
        self.assertEqual(extra,[(("launch",1),str(2**53)),(("launch",2),str(-2**53)),
                                (("launch",3,"old"),str(10**36))])
        self.assertIn(b'"1000000000000000000000000000000000000"',canonical(extra))


class Dispatch(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.old = self.root/"runs/1150/index.bin"
        self.new = self.root/"runs/1151/index.bin"
        self.closure = self.root/"configs/altitude-closure.json"
        self.expected = self.root/"report/altitude_index.json"
        for f in (self.old,self.new,self.closure,self.expected):
            f.parent.mkdir(exist_ok=True,parents=True)
        self.args = SimpleNamespace(original_only=False,run="009",sensitivity="010",from_study="original")

    def test_suffix_and_budget(self):
        with patch.object(run,"ROOT",self.root):
            self.old.touch()
            self.assertEqual(run.report_minutes(self.args),360)
            self.new.touch()
            with self.assertRaisesRegex(ValueError,"closure"):
                run.report_sequence(self.args)
            self.closure.touch()
            self.assertEqual(run.report_minutes(self.args),840)
            self.assertEqual(run.report_sequence(self.args),["original","replication","altitude"])
            self.args.from_study = "altitude"
            self.assertEqual(run.report_minutes(self.args),480)
            self.assertEqual(run.report_sequence(self.args),["altitude"])
            self.old.unlink()
            with self.assertRaisesRegex(ValueError,"1150"):
                run.report_sequence(self.args)

    def test_stale_published_assets_do_not_allow_silent_skip(self):
        self.expected.touch()
        with patch.object(run,"ROOT",self.root):
            with self.assertRaisesRegex(ValueError,"1151"):
                run.report_sequence(self.args)
            self.args.original_only = True
            self.assertEqual(run.report_sequence(self.args),["original"])

    def test_commands_keep_scope_and_existing_budget(self):
        self.args.minutes = 4.125
        with patch.object(cli,"main") as stage:
            run.rebuild_stage("altitude",self.args)
            stage.assert_called_once_with(["report","--minutes","4.125"],run.STARTED)
        for name in ("report --panel SH","render --cross-engine","render --json","report --resume"):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                cli.parse(name.split())
        for name in ("report --cross-engine --check","render --check","render","report"):
            args = cli.parse(name.split())
            self.assertEqual(args, cli.parse(cli.resume_command(args).split()[5:]))
            self.assertEqual(args.minutes, 10 if name.startswith("render") else 480)

    def test_render_and_full_report_have_distinct_costs(self):
        self.dest = self.root/"report"/render.TARGET
        self.dest.touch()
        store = Mock()
        store.timer = SimpleNamespace(root=self.root,batch=nullcontext,check=lambda: None)
        panel = {"NH":{"tag":"NH"},"SH":{"tag":"SH"}}
        for stage in ("report --check --cross-engine","render --check","report","render"):
            args = cli.parse(stage.split())
            with (patch.object(render,"primary",return_value={}),
                  patch.object(render,"identity",return_value={"same":True}),
                  patch.object(render,"read",return_value=dict(panels=panel)),
                  patch.object(render,"role_checks"),patch.object(render,"generate",return_value={render.INDEX:b"x"}),
                  patch.object(render,"publish") as output,patch.object(analysis,"one") as rebuild,
                  patch.object(render,"combine") as combine,redirect_stdout(StringIO())):
                render.execute(store,args,stage)
                self.assertEqual(rebuild.call_count,2 if stage.startswith("report") else 0)
                if rebuild.call_count:
                    self.assertEqual([op.args[-1] for op in rebuild.call_args_list],list(panel.values()))
                    self.assertTrue(all(op.args[-2] == args.cross_engine for op in rebuild.call_args_list))
                self.assertEqual(output.call_args.kwargs,dict(check=args.check))
                combine.assert_not_called()


if __name__ == "__main__":
    unittest.main()
