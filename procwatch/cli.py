"""Command line entry point for procwatch."""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

from .model import GIVE_UP, RESTART, PidState, SpecError, WatchSpec, pid_alive, read_pid

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_EXHAUSTED = 3


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="procwatch",
        description="Restart a command when its pid file goes stale.",
    )
    parser.add_argument("pid_file", type=Path, help="pid file to watch")
    parser.add_argument(
        "--restart",
        nargs="+",
        metavar="CMD",
        required=True,
        help="command to relaunch",
    )
    parser.add_argument("--interval", type=float, default=2.0, help="seconds between probes")
    parser.add_argument("--max-restarts", type=int, default=3, help="restart budget")
    parser.add_argument("--once", action="store_true", help="probe once and exit")
    return parser


def launch(spec: WatchSpec) -> int:
    """Start the restart command and return its pid."""
    proc = subprocess.Popen(list(spec.command))
    return proc.pid


def tick(spec: WatchSpec, state: PidState, launcher=launch, probe=pid_alive) -> str:
    """One probe cycle; relaunches the command when the pid is gone."""
    pid = read_pid(spec.pid_file)
    alive = pid is not None and probe(pid)
    event = state.observe(pid, alive, spec)
    if event == RESTART:
        launcher(spec)
    return event


def run(
    spec: WatchSpec,
    state: PidState | None = None,
    once: bool = False,
    launcher=launch,
    probe=pid_alive,
    sleeper=time.sleep,
) -> int:
    """Loop until the restart budget runs out or a single probe finishes."""
    state = state or PidState()
    while True:
        event = tick(spec, state, launcher=launcher, probe=probe)
        if event == GIVE_UP:
            return EXIT_EXHAUSTED
        if once:
            return EXIT_OK
        sleeper(spec.interval)


def main(argv=None, launcher=launch, probe=pid_alive, sleeper=time.sleep) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        spec = WatchSpec.build(args.pid_file, args.restart, args.interval, args.max_restarts)
    except SpecError as exc:
        parser.error(str(exc))
        return EXIT_USAGE
    return run(spec, once=args.once, launcher=launcher, probe=probe, sleeper=sleeper)


if __name__ == "__main__":
    sys.exit(main())
