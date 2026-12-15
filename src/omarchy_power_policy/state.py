"""Per-session runtime state shared by the panel and the shell service.

It lives in $XDG_RUNTIME_DIR, so it is empty again after sign-in or reboot.
"""

from __future__ import annotations

import fcntl
import json
import os
import time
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


# A command holds the lock for a second or two of hyprctl; its own commands
# time out at 15 s each. Longer than this, the holder is stuck.
LOCK_TIMEOUT_SECONDS = 30.0
_LOCK_POLL_SECONDS = 0.05


class StateBusy(Exception):
    """Another command held the state for longer than the deadline."""


def config_lock_path(config_path: Path) -> Path:
    """The lock a settings save holds while it reads, changes and writes."""
    return config_path.with_name(config_path.name + ".lock")


@contextmanager
def exclusive_lock(lock_path: Path, timeout: float | None = None):
    """Hold `lock_path` exclusively; give up after `timeout` seconds
    (LOCK_TIMEOUT_SECONDS by default) with StateBusy."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with open(lock_path, "a") as lock:
        _acquire(lock, LOCK_TIMEOUT_SECONDS if timeout is None else timeout)
        yield


@contextmanager
def locked_runtime(path: Path, timeout: float | None = None):
    """Read-modify-write the state while holding its lock.

    The panel and the service both update it, and an apply spends a second or
    two in hyprctl; unlocked, whichever finished last discarded the other's
    write. Nothing is written if the body raises. Waiting gives up after
    `timeout` seconds (LOCK_TIMEOUT_SECONDS by default) with StateBusy.
    """
    with exclusive_lock(path.with_name(path.name + ".lock"), timeout):
        runtime = read_runtime(path)
        yield runtime
        _write_runtime(path, runtime)


def _acquire(lock, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    while True:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return
        except BlockingIOError:
            if time.monotonic() >= deadline:
                raise StateBusy(
                    "Another Power Policy command is busy; nothing was changed"
                ) from None
            time.sleep(_LOCK_POLL_SECONDS)
