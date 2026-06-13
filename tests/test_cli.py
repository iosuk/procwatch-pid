import tempfile
import unittest
from pathlib import Path

from procwatch import cli
from procwatch.model import WatchSpec


class Recorder:
    def __init__(self):
        self.calls = []

    def __call__(self, spec):
        self.calls.append(spec.command)
        return 4242


class ParserTest(unittest.TestCase):
    def test_defaults(self):
        args = cli.build_parser().parse_args(["run/app.pid", "--restart", "run/app"])
        self.assertEqual(args.pid_file, Path("run/app.pid"))
        self.assertEqual(args.restart, ["run/app"])
        self.assertEqual(args.interval, 2.0)
        self.assertEqual(args.max_restarts, 3)
        self.assertFalse(args.once)

    def test_restart_is_required(self):
        with self.assertRaises(SystemExit):
            cli.build_parser().parse_args(["run/app.pid"])


class TickTest(unittest.TestCase):
    def test_live_pid_does_not_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            pid_file = Path(tmp) / "app.pid"
            pid_file.write_text("5150\n", encoding="utf-8")
            spec = WatchSpec.build(pid_file, ["run/app"])
            launcher = Recorder()
            event = cli.tick(spec, cli.PidState(), launcher=launcher, probe=lambda pid: True)
            self.assertEqual(event, "wait")
            self.assertEqual(launcher.calls, [])

    def test_stale_pid_launches(self):
        with tempfile.TemporaryDirectory() as tmp:
            pid_file = Path(tmp) / "app.pid"
            pid_file.write_text("5150\n", encoding="utf-8")
            spec = WatchSpec.build(pid_file, ["run/app"])
            launcher = Recorder()
            event = cli.tick(spec, cli.PidState(), launcher=launcher, probe=lambda pid: False)
            self.assertEqual(event, "restart")
            self.assertEqual(launcher.calls, [("run/app",)])


class RunTest(unittest.TestCase):
    def _spec(self, tmp, max_restarts=1):
        return WatchSpec.build(Path(tmp) / "app.pid", ["run/app"], 0.01, max_restarts)

    def test_once_returns_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            spec = self._spec(tmp)
            code = cli.run(
                spec,
                once=True,
                launcher=Recorder(),
                probe=lambda pid: False,
                sleeper=lambda _: None,
            )
            self.assertEqual(code, cli.EXIT_OK)

    def test_exhausted_returns_three(self):
        with tempfile.TemporaryDirectory() as tmp:
            pid_file = Path(tmp) / "app.pid"
            pid_file.write_text("5150\n", encoding="utf-8")
            spec = self._spec(tmp)
            launcher = Recorder()
            code = cli.run(spec, launcher=launcher, probe=lambda pid: False, sleeper=lambda _: None)
            self.assertEqual(code, cli.EXIT_EXHAUSTED)
            self.assertEqual(len(launcher.calls), 1)


if __name__ == "__main__":
    unittest.main()
