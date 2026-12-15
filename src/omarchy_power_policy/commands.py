"""What each command does. Every command returns the full status, so a single
reply refreshes the panel."""

from __future__ import annotations

import json
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .adapters.command import Result
from .adapters.system import Snapshot
from .config import load_config, save_config
from .models import Config, Profile
from .policy import (
    SYSTEM_DEFAULT,
    ApplyReport,
    apply_profile,
    automatic_reason,
    automation_selection,
    selected_profile,
)
from .refresh import resolve_refresh
from .settings import SOURCES, SettingsError, apply_update, parse_update
from .state import config_lock_path, exclusive_lock, locked_runtime, read_runtime, runtime_path


class UsageError(Exception):
    """The command was called wrongly; the message says how."""


class Machine(Protocol):
    def snapshot(self) -> Snapshot: ...
    def set_power(self, profile: str) -> Result: ...
    def set_refresh(self, target: str | float) -> Result: ...
    def available_power_profiles(self) -> list[str]: ...


@dataclass(frozen=True)
class Context:
    config_path: Path
    machine: Machine
    power_source: Callable[[], str]

    @property
    def state_path(self) -> Path:
        return runtime_path(self.config_path)

    def load(self) -> Config:
        # Probing the daemon's profiles is only worth it when seeding.
        if self.config_path.exists():
            return load_config(self.config_path)
        return load_config(self.config_path, self.machine.available_power_profiles())


def status(ctx: Context, runtime: dict | None = None) -> dict:
    config = ctx.load()
    runtime = runtime if runtime is not None else read_runtime(ctx.state_path)
    snapshot = ctx.machine.snapshot()
    return {
        "activeSelection": runtime["activeSelection"],
        "powerSource": ctx.power_source(),
        "automaticApply": config.automatic_apply,
        "capabilities": snapshot.capabilities,
        "lastReport": runtime["lastReport"],
        "profiles": [_profile_entry(p, snapshot.internal_modes) for p in config.profiles],
        "mappings": {
            "onBattery": config.battery_profile_id,
            "pluggedIn": config.plugged_profile_id,
        },
        # What is in effect, as opposed to what the profile asks for.
        "actual": {"powerProfile": snapshot.power_profile, "refreshHz": snapshot.refresh_hz},
        # What the settings view can offer.
        "availablePowerProfiles": ctx.machine.available_power_profiles(),
        "internalModes": snapshot.internal_modes,
    }


def use(ctx: Context, profile_id: str) -> dict:
    """Apply a profile now. The mapping is unchanged, so the next power change
    follows it again."""
    config = ctx.load()
    profile = config.profile(profile_id)
    if profile_id != SYSTEM_DEFAULT and profile is None:
        raise UsageError(f"Unknown profile: {profile_id}")
    with locked_runtime(ctx.state_path) as runtime:
        runtime["activeSelection"] = profile_id
        report = ApplyReport()
        if profile is not None:
            report = apply_profile(profile, ctx.machine, ctx.machine.snapshot().capabilities)
        runtime["lastReport"] = report.to_dict()
    return status(ctx, runtime)


def sync(ctx: Context, event: str | None = None) -> dict:
    """Apply automatically if sign-in, the power source or the internal
    display calls for it. Safe to call any time: otherwise it does nothing."""
    if event not in (None, "display"):
        raise UsageError("Expected sync or sync display")
    config = ctx.load()
    source = ctx.power_source()
    message, errors = None, ()
    with locked_runtime(ctx.state_path) as runtime:
        reason = automatic_reason(runtime["lastSource"], source, display_changed=bool(event))
        runtime["lastSource"] = source
        if reason is not None:
            snapshot = ctx.machine.snapshot()
            if reason == "display-change" and snapshot.internal_modes is None:
                reason = None  # an external display came or went; not ours
            else:
                outcome, errors = _automatic_apply(
                    ctx, config, runtime, source=source, reason=reason, snapshot=snapshot
                )
                message = f"{reason} on {source}: {outcome}"
    payload = status(ctx, runtime)
    payload["sync"] = {"reason": reason, "message": message, "errors": list(errors)}
    return payload


def update_config(ctx: Context, action: str, update_json: str) -> dict:
    """Change persistent settings: automaticApply, and each power source's
    power profile and refresh target. The profile in effect is applied again
    when its settings change."""
    if action != "update":
        raise UsageError("Expected config update <json>")
    try:
        update = json.loads(update_json)
    except json.JSONDecodeError:
        raise UsageError("Configuration update must be JSON") from None
    # Config before runtime state, always: sync and use never take this lock.
    with exclusive_lock(config_lock_path(ctx.config_path)):
        available = ctx.machine.available_power_profiles()
        try:
            parsed = parse_update(update, available)
        except SettingsError as error:
            raise UsageError(str(error)) from None
        current = (
            load_config(ctx.config_path)
            if ctx.config_path.exists()
            else load_config(ctx.config_path, available)
        )
        config, forks = apply_update(current, parsed, available)
        save_config(ctx.config_path, config)
        edited = [key for key in SOURCES if key in parsed]
        if not edited:
            return status(ctx)
        with locked_runtime(ctx.state_path) as runtime:
            _apply_edited(ctx, config, runtime, edited, forks)
    return status(ctx, runtime)


def _apply_edited(
    ctx: Context, config: Config, runtime: dict, edited: list[str], forks: dict[str, str]
) -> None:
    """Apply an edited profile again if it is the one in effect."""
    source = ctx.power_source()
    for key in edited:
        profile_id = config.battery_profile_id if key == "onBattery" else config.plugged_profile_id
        selection = runtime["activeSelection"]
        # A shared profile in effect was split: on this source, its copy is
        # what is in effect now.
        if selection is not None and forks.get(key) == selection and SOURCES[key] == source:
            runtime["activeSelection"] = selection = profile_id
        profile = config.profile(profile_id)
        if profile is not None and selection == profile_id:
            report = apply_profile(profile, ctx.machine, ctx.machine.snapshot().capabilities)
            runtime["lastReport"] = report.to_dict()
            return


def _automatic_apply(
    ctx: Context, config: Config, runtime: dict, *, source: str, reason: str, snapshot: Snapshot
) -> tuple[str, tuple[str, ...]]:
    if not config.automatic_apply:
        return "automatic apply is off, nothing applied", ()
    if automation_selection(runtime["activeSelection"]) == SYSTEM_DEFAULT:
        return "System default is selected, nothing applied", ()
    profile = selected_profile(config, source, None)
    if profile is None:
        error = f"The mapped profile for {source} does not exist"
        runtime["lastReport"] = ApplyReport(errors=(error,)).to_dict()
        return "nothing applied", (error,)
    report = apply_profile(
        profile, ctx.machine, snapshot.capabilities, refresh_only=reason == "display-change"
    )
    # The panel highlights what the mapping actually applied.
    runtime["activeSelection"] = profile.id
    runtime["lastReport"] = report.to_dict()
    applied = ", ".join(report.applied) or "nothing"
    return f"profile {profile.id}, applied {applied}", report.errors


def _profile_entry(profile: Profile, modes: list[float] | None) -> dict:
    """A profile plus the Hz its refresh target resolves to on this panel."""
    entry = profile.to_dict()
    entry["resolvedRefreshHz"] = None
    if profile.refresh_target is not None and modes:
        # A malformed target in a hand-edited config shows as unknown.
        with suppress(ValueError, TypeError):
            entry["resolvedRefreshHz"] = resolve_refresh(profile.refresh_target, modes)
    return entry
