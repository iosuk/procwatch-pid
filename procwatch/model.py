"""Data model and pure helpers for the procwatch pid watcher."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

WAIT = "wait"
RESTART = "restart"
GIVE_UP = "give-up"


class SpecError(ValueError):
    """Raised when a watch spec cannot be built."""


def parse_pid(text: str) -> int | None:
    """Return the pid encoded in *text*, or None when it is unusable."""
    stripped = text.strip()
    if not stripped:
        return None
    try:
        pid = int(stripped.split()[0])
    except ValueError:
        return None
    return pid if pid > 0 else None


def read_pid(path: Path) -> int | None:
    """Read a pid file, tolerating a missing or unreadable file."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    return parse_pid(text)


def pid_alive(pid: int) -> bool:
    """Signal 0 probe: no exception means the process still exists."""
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


@dataclass(frozen=True)
class WatchSpec:
    """What to watch and what to relaunch when it disappears."""

    pid_file: Path
    command: tuple[str, ...]
    interval: float = 2.0
    max_restarts: int = 3

    def __post_init__(self) -> None:
        if not self.command:
            raise SpecError("restart command must not be empty")
        if self.interval <= 0:
            raise SpecError("interval must be positive")
        if self.max_restarts < 0:
            raise SpecError("max_restarts must not be negative")

    @classmethod
    def build(
        cls,
        pid_file: str | Path,
        command: list[str] | tuple[str, ...],
        interval: float = 2.0,
        max_restarts: int = 3,
    ) -> "WatchSpec":
        return cls(Path(pid_file), tuple(command), float(interval), int(max_restarts))


@dataclass
class PidState:
    """Rolling view of one watch loop."""

    pid: int | None = None
    restarts: int = 0
    ticks: int = 0
    last_event: str = "init"

    def observe(self, pid: int | None, alive: bool, spec: WatchSpec) -> str:
        self.ticks += 1
        self.pid = pid
        if pid is None:
            self.last_event = "no-pid"
            return WAIT
        if alive:
            self.last_event = "alive"
            return WAIT
        if self.restarts >= spec.max_restarts:
            self.last_event = "exhausted"
            return GIVE_UP
        self.restarts += 1
        self.last_event = "restart"
        return RESTART
