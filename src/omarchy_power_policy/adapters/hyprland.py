"""The built-in laptop panel, through hyprctl."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .command import Result, Run

_RATE = re.compile(r"@([0-9]+(?:\.[0-9]+)?)Hz$")
# The name is interpolated into a Lua call, so only connector-shaped names
# Hyprland actually emits are accepted.
_CONNECTOR = re.compile(r"^[A-Za-z0-9._:-]+$")
_INTERNAL_PREFIXES = ("edp", "lvds", "dsi")
# Rates closer than this are the same mode (60.001 Hz is 60 Hz).
SAME_RATE_HZ = 1.0
# Right after a modeset Hyprland can report the old rate for a moment, so a
# change is re-read for this long before it counts as refused.
VERIFY_SECONDS = 1.5
_VERIFY_STEP_SECONDS = 0.1


@dataclass(frozen=True)
class InternalPanel:
    name: str
    width: int
    height: int
    x: int
    y: int
    scale: float
    refresh: float | None
    # Rates offered at the current resolution only: this plugin never changes
    # resolution, so a rate advertised for another one cannot be applied.
    modes: tuple[float, ...]
    # False while the panel is switched off (lid closed, idle blank): Hyprland
    # then holds a new mode until wake and keeps reporting the old rate.
    lit: bool = True

    @classmethod
    def from_monitor(cls, monitor: dict[str, Any]) -> InternalPanel:
        width, height = int(monitor.get("width") or 0), int(monitor.get("height") or 0)
        prefix = f"{width}x{height}@" if width and height else ""
        rates = set()
        for mode in map(str, monitor.get("availableModes", [])):
            matched = _RATE.search(mode)
            if matched and mode.startswith(prefix):
                rates.add(float(matched.group(1)))
        refresh = monitor.get("refreshRate")
        return cls(
            name=str(monitor.get("name", "")),
            width=width,
            height=height,
            x=int(monitor.get("x", 0)),
            y=int(monitor.get("y", 0)),
            scale=float(monitor.get("scale", 1)),
            refresh=float(refresh) if isinstance(refresh, (int, float)) else None,
            modes=tuple(sorted(rates)),
            lit=monitor.get("dpmsStatus", True) is not False,
        )


class HyprlandAdapter:
    def __init__(self, run: Run, sleep: Callable[[float], None] = time.sleep) -> None:
        self._run = run
        self._sleep = sleep

    def internal_panel(self) -> InternalPanel | None:
        """The one enabled eDP/LVDS/DSI monitor, or None when there is none,
        more than one, or a name that is not safe to use."""
        response = self._run(["hyprctl", "monitors", "-j"])
        if response.returncode != 0:
            return None
        try:
            monitors = json.loads(response.stdout)
        except json.JSONDecodeError:
            return None
        # Hyprland reports `disabled`; it has no `enabled` key.
        internal = [
            m
            for m in monitors
            if isinstance(m, dict)
            and not m.get("disabled", False)
            and str(m.get("name", "")).lower().startswith(_INTERNAL_PREFIXES)
        ]
        if len(internal) != 1 or not _CONNECTOR.match(str(internal[0].get("name", ""))):
            return None
        return InternalPanel.from_monitor(internal[0])

    def set_refresh(self, refresh: float) -> Result:
        panel = self.internal_panel()
        if panel is None:
            return Result(False, "Internal display is unavailable")
        if refresh not in panel.modes:
            return Result(False, "Requested refresh rate is not advertised")
        if panel.lit and panel.refresh is not None and abs(panel.refresh - refresh) <= SAME_RATE_HZ:
            # Every Hyprland reload re-runs the display sync; re-sending the
            # mode in effect would only flicker the panel through a modeset.
            # A dark panel is always sent it: its reported rate may be stale
            # beside a mode still waiting for wake, and nothing can flicker.
            return Result(True)
        if not panel.width or not panel.height:
            return Result(False, "Internal display has no active resolution")
        if not self._apply(panel, refresh):
            return Result(False, "Hyprland refused the refresh-rate change")
        return self._verify(refresh)

    def _apply(self, panel: InternalPanel, refresh: float) -> bool:
        mode = f"{panel.width}x{panel.height}@{refresh:.2f}"
        # Reuse the reported position: `auto` would move the panel off the
        # spot its monitor config pins it to.
        position = f"{panel.x}x{panel.y}"
        # A Lua-configured Hyprland refuses `keyword` outright, and a legacy
        # one has no `hl` table, so try each and let the reply decide.
        lua = (
            f'hl.monitor({{ output = "{panel.name}", mode = "{mode}", '
            f'position = "{position}", scale = {panel.scale:.2f} }})'
        )
        keyword = f"{panel.name},{mode}Hz,{position},{panel.scale}"
        for argv in (["hyprctl", "eval", lua], ["hyprctl", "keyword", "monitor", keyword]):
            response = self._run(argv)
            # `hyprctl keyword` prints its refusal to stdout and still exits 0.
            if response.returncode == 0 and response.stdout.strip() == "ok":
                return True
        return False

    def _verify(self, refresh: float) -> Result:
        """hyprctl can answer ok and leave the rate where it was, or commit the
        mode a moment later; re-read until it lands or the deadline passes."""
        waited = 0.0
        while True:
            panel = self.internal_panel()
            if panel is None or panel.refresh is None:
                return Result(False, "Internal display is unavailable")
            if not panel.lit:
                # Hyprland holds the mode until the panel wakes and reports the
                # old rate until then, so there is nothing to verify yet.
                return Result(True)
            if abs(panel.refresh - refresh) <= SAME_RATE_HZ:
                return Result(True)
            if waited >= VERIFY_SECONDS:
                return Result(False, f"Refresh rate stayed at {panel.refresh:.2f} Hz")
            self._sleep(_VERIFY_STEP_SECONDS)
            waited += _VERIFY_STEP_SECONDS
