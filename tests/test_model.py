import os
import tempfile
import unittest
from pathlib import Path

from procwatch.model import (
    GIVE_UP,
    RESTART,
    WAIT,
    PidState,
    SpecError,
    WatchSpec,
    parse_pid,
    pid_alive,
    read_pid,
)


class ParsePidTest(unittest.TestCase):
    def test_plain_number(self):
        self.assertEqual(parse_pid("4212\n"), 4212)

    def test_first_field_wins(self):
        self.assertEqual(parse_pid("  77 boot.pid"), 77)

    def test_rejects_garbage(self):
        self.assertIsNone(parse_pid("not-a-pid"))

    def test_rejects_zero_and_negative(self):
        self.assertIsNone(parse_pid("0"))
        self.assertIsNone(parse_pid("-4"))

    def test_empty_text(self):
        self.assertIsNone(parse_pid("   \n"))


class ReadPidTest(unittest.TestCase):
    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(read_pid(Path(tmp) / "absent.pid"))

    def test_reads_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "app.pid"
            target.write_text("9182\n", encoding="utf-8")
            self.assertEqual(read_pid(target), 9182)

    def test_reads_noisy_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "app.pid"
            target.write_text("  9182  worker-a\n", encoding="utf-8")
            self.assertEqual(read_pid(target), 9182)


class PidAliveTest(unittest.TestCase):
    def test_rejects_invalid_pid(self):
        self.assertFalse(pid_alive(0))
        self.assertFalse(pid_alive(-1))

    def test_current_process_is_alive(self):
        self.assertTrue(pid_alive(os.getpid()))


class WatchSpecTest(unittest.TestCase):
    def test_build_normalises_types(self):
        spec = WatchSpec.build("run/app.pid", ["run/app"], "1.5", "2")
        self.assertEqual(spec.pid_file, Path("run/app.pid"))
        self.assertEqual(spec.command, ("run/app",))
        self.assertEqual(spec.interval, 1.5)
        self.assertEqual(spec.max_restarts, 2)

    def test_empty_command_rejected(self):
        with self.assertRaises(SpecError):
            WatchSpec.build("run/app.pid", [])

    def test_interval_must_be_positive(self):
        with self.assertRaises(SpecError):
            WatchSpec.build("run/app.pid", ["run/app"], 0)


class PidStateTest(unittest.TestCase):
    def setUp(self):
        self.spec = WatchSpec.build("run/app.pid", ["run/app"], 1.0, 1)

    def test_missing_pid_waits(self):
        state = PidState()
        self.assertEqual(state.observe(None, False, self.spec), WAIT)
        self.assertEqual(state.last_event, "no-pid")

    def test_live_pid_waits(self):
        state = PidState()
        self.assertEqual(state.observe(1234, True, self.spec), WAIT)
        self.assertEqual(state.restarts, 0)

    def test_dead_pid_restarts_once(self):
        state = PidState()
        self.assertEqual(state.observe(1234, False, self.spec), RESTART)
        self.assertEqual(state.observe(1234, False, self.spec), GIVE_UP)
        self.assertEqual(state.restarts, 1)
        self.assertEqual(state.ticks, 2)


if __name__ == "__main__":
    unittest.main()
