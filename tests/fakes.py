"""Test doubles shared across the test modules."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from omarchy_power_policy.adapters.command import CommandResult, Result
from omarchy_power_policy.adapters.system import Snapshot

# Shaped like `hyprctl monitors -j` on Hyprland 0.56: there is no "enabled"
# key, only "disabled".
LAPTOP = {
    "name": "eDP-1",
    "disabled": False,
    "width": 2560,
    "height": 1600,
    "x": 1920,
    "y": 0,
    "scale": 2.0,
    "refreshRate": 60.001,
    "availableModes": ["2560x1600@60.00Hz", "2560x1600@165.00Hz"],
}
EXTERNAL = {
    "name": "HDMI-A-1",
    "disabled": False,
    "width": 1920,
    "height": 1080,
    "x": 0,
    "y": 0,
    "scale": 1.25,
    "refreshRate": 60.0,
    "availableModes": ["1920x1080@60.00Hz"],
}


def monitors(*items: dict) -> str:
    return json.dumps(list(items))


class ScriptedRun:
    """A `run` callable that answers by command and records every call."""

    def __init__(self, replies: dict[str, CommandResult] | None = None) -> None:
        self.replies = replies or {}
        self.calls: list[list[str]] = []

    def __call__(self, argv: list[str]) -> CommandResult:
        self.calls.append(argv)
        for prefix, reply in self.replies.items():
            if " ".join(argv).startswith(prefix):
                return reply
        return CommandResult(0, "ok", "")

    def count(self, prefix: str) -> int:
        return sum(1 for argv in self.calls if " ".join(argv).startswith(prefix))


class FakeMachine:
    """Stands in for SystemAdapters: records what was applied, never touches
    the real system."""

    def __init__(self, modes: tuple[float, ...] | None = (60.0, 165.0)) -> None:
        self.modes = list(modes) if modes else None
        self.power = "balanced"
        self.refresh = 60.0
        self.calls: list[tuple[str, object]] = []
        self.refresh_result = Result(True)
        self.snapshots = 0

    def snapshot(self) -> Snapshot:
        self.snapshots += 1
        return Snapshot(self.power, self.refresh if self.modes else None, self.modes)

    def set_power(self, profile: str) -> Result:
        self.calls.append(("power", profile))
        self.power = profile
        return Result(True)

    def set_refresh(self, target: str | float) -> Result:
        self.calls.append(("refresh", target))
        return self.refresh_result

    def available_power_profiles(self) -> list[str]:
        return ["performance", "balanced", "power-saver"]


_JS_HARNESS = r"""
const vm = require("node:vm");
const fs = require("node:fs");
const [source, body, input] = process.argv.slice(-3);
// `.pragma library` is a QML directive, not JavaScript.
const code = fs.readFileSync(source, "utf8").replace(/^\.pragma .*$/m, "");
const context = {};
vm.runInNewContext(code, context);
const run = new Function("context", "input", body);
console.log(JSON.stringify(run(context, JSON.parse(input))));
"""


def run_js(source: Path, body: str, payload: object) -> object:
    """Load a QML `.pragma library` file under Node, run `body` (JavaScript
    with `context`, the file's globals, and `input`, the JSON payload) and
    return what it returns."""
    node = shutil.which("node")
    if node is None:
        if os.environ.get("CI"):
            pytest.fail("CI must run the JavaScript tests; node is missing")
        pytest.skip("node is not installed")
    output = subprocess.run(
        [node, "-e", _JS_HARNESS, str(source), body, json.dumps(payload)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return json.loads(output)
