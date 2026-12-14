"""Running a command, and the outcome of a change."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from dataclasses import dataclass

TIMEOUT_SECONDS = 15


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


@dataclass(frozen=True)
class Result:
    """Whether a change took effect, and if not, why."""

    ok: bool
    message: str = ""

    def __bool__(self) -> bool:
        return self.ok


Run = Callable[[list[str]], CommandResult]


def run_command(argv: list[str]) -> CommandResult:
    try:
        completed = subprocess.run(
            argv, text=True, capture_output=True, check=False, timeout=TIMEOUT_SECONDS
        )
    except FileNotFoundError:
        return CommandResult(127, "", f"Command not found: {argv[0]}")
    except subprocess.TimeoutExpired:
        return CommandResult(124, "", f"Timed out: {argv[0]}")
    return CommandResult(completed.returncode, completed.stdout, completed.stderr)
