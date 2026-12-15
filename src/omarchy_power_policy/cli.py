"""Command line for the shell plugin. Every reply is one JSON object.

status                current state, for the panel
use <profile-id>      apply a profile now ("system-default" stops applying)
sync [display]        what the shell service calls on power and display events
config update <json>  change settings: {"automaticApply": bool, "onBattery" /
                      "pluggedIn": {"powerProfile": ..., "refreshTarget": ...}}
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from . import commands
from .adapters.command import run_command
from .adapters.system import SystemAdapters
from .adapters.upower import read_power_source
from .commands import Context, Machine, UsageError
from .config import default_config_path
from .state import StateBusy


@dataclass(frozen=True)
class Command:
    handler: Callable[..., dict]
    min_args: int
    max_args: int


COMMANDS: dict[str, Command] = {
    "status": Command(commands.status, 0, 0),
    "use": Command(commands.use, 1, 1),
    "sync": Command(commands.sync, 0, 1),
    "config": Command(commands.update_config, 2, 2),
}


@dataclass(frozen=True)
class CliResult:
    exit_code: int
    stdout: str


def run_cli(
    argv: list[str],
    *,
    config_path: Path | None = None,
    machine: Machine | None = None,
    power_source: Callable[[], str] | None = None,
) -> CliResult:
    ctx = Context(
        config_path=config_path or default_config_path(),
        machine=machine or SystemAdapters(),
        power_source=power_source or (lambda: read_power_source(run_command)),
    )
    try:
        handler, args = _route(argv)
        payload = handler(ctx, *args)
    except UsageError as error:
        return CliResult(2, json.dumps({"message": str(error)}))
    except StateBusy as error:
        return CliResult(1, json.dumps({"message": str(error)}))
    return CliResult(0, json.dumps(payload))


def _route(argv: list[str]) -> tuple[Callable[..., dict], list[str]]:
    name, args = (argv[0], argv[1:]) if argv else ("", [])
    command = COMMANDS.get(name)
    if command is None:
        raise UsageError(f"Expected one of: {', '.join(COMMANDS)}")
    if not command.min_args <= len(args) <= command.max_args:
        raise UsageError(f"Wrong number of arguments for {name}")
    return command.handler, args


def main() -> int:
    result = run_cli(sys.argv[1:])
    print(result.stdout)
    return result.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
