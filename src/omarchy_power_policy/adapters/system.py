"""The real machine, as the commands see it."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

from ..refresh import resolve_refresh
from .command import Result, Run, run_command
from .hyprland import HyprlandAdapter
from .power_profiles import PowerProfilesAdapter


@dataclass(frozen=True)
class Snapshot:
    """What is in effect right now, read once per command."""

    power_profile: str | None
    refresh_hz: float | None
    internal_modes: list[float] | None

    @property
    def capabilities(self) -> dict[str, bool]:
        return {
            "powerProfile": self.power_profile is not None,
            "internalRefreshRate": self.internal_modes is not None,
        }


class SystemAdapters:
    def __init__(self, run: Run = run_command, sleep: Callable[[float], None] = time.sleep) -> None:
        self.power = PowerProfilesAdapter(run)
        self.display = HyprlandAdapter(run, sleep)

    def snapshot(self) -> Snapshot:
        panel = self.display.internal_panel()
        return Snapshot(
            power_profile=self.power.current(),
            refresh_hz=panel.refresh if panel else None,
            internal_modes=list(panel.modes) if panel and panel.modes else None,
        )

    def set_power(self, profile: str) -> Result:
        return self.power.set(profile)

    def set_refresh(self, target: str | float) -> Result:
        panel = self.display.internal_panel()
        if panel is None or not panel.modes:
            return Result(False, "Internal display is unavailable")
        try:
            refresh = resolve_refresh(target, list(panel.modes))
        except (ValueError, TypeError):
            # A hand-written target the panel cannot resolve, such as "max".
            return Result(False, f"Refresh target is not valid: {target}")
        return self.display.set_refresh(refresh)

    def available_power_profiles(self) -> list[str]:
        return self.power.available()
