"""Per-session runtime state shared by the panel and the shell service.

It lives in $XDG_RUNTIME_DIR, so it is empty again after sign-in or reboot.
"""

from __future__ import annotations

import fcntl
import json
import os
from contextlib import contextmanager
from pathlib import Path

from .config import default_config_path

STATE_NAME = "omarchy-power-policy-state.json"


def runtime_path(config_path: Path) -> Path:
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR")
    if runtime_dir and config_path == default_config_path():
        return Path(runtime_dir) / STATE_NAME
    # A non-default config (tests, experiments) keeps its state beside it.
    return config_path.with_suffix(config_path.suffix + ".state")


def empty_runtime() -> dict:
    return {
        "activeSelection": None,
        "lastSource": None,
        "lastReport": {"applied": [], "errors": []},
    }


def read_runtime(path: Path) -> dict:
    runtime = empty_runtime()
    try:
        stored = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return runtime
    if isinstance(stored, dict):
        runtime.update((key, stored[key]) for key in runtime if key in stored)
    return runtime


def _write_runtime(path: Path, runtime: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(runtime), encoding="utf-8")
    temporary.replace(path)


@contextmanager
def locked_runtime(path: Path):
    """Read-modify-write the state while holding its lock.

    The panel and the service both update it, and an apply spends a second or
    two in hyprctl; unlocked, whichever finished last discarded the other's
    write. Nothing is written if the body raises.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path.with_name(path.name + ".lock"), "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        runtime = read_runtime(path)
        yield runtime
        _write_runtime(path, runtime)
