"""Settings the panel can change: checked here, since the panel is not trusted
to send only what the config file allows."""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any

from .config import seed_config
from .models import Config, Profile

# Update key -> the power source it edits.
SOURCES = {"onBattery": "battery", "pluggedIn": "plugged"}
_FIELDS = {"powerProfile", "refreshTarget"}
_NAMED_TARGETS = {"highest", "prefer60"}
MIN_HZ, MAX_HZ = 1, 1000
# The profile an edit creates when a source has none of its own.
_OWN = {"onBattery": ("on-battery", "On battery"), "pluggedIn": ("plugged-in", "Plugged in")}


class SettingsError(ValueError):
    """The update asks for something the config cannot hold."""


def parse_update(update: object, available: list[str]) -> dict[str, Any]:
    """A checked, normalized copy of a partial update; SettingsError otherwise.

    `available` is what `powerprofilesctl list` offers now; a power profile
    must be one of those, or None to leave it alone.
    """
    if not isinstance(update, dict) or not update:
        raise SettingsError("Expected a non-empty JSON object")
    unknown = set(update) - {"automaticApply", *SOURCES}
    if unknown:
        raise SettingsError(f"Unknown setting: {sorted(unknown)[0]}")
    parsed: dict[str, Any] = {}
    if "automaticApply" in update:
        if not isinstance(update["automaticApply"], bool):
            raise SettingsError("automaticApply must be true or false")
        parsed["automaticApply"] = update["automaticApply"]
    for key in SOURCES:
        if key in update:
            parsed[key] = _parse_source(key, update[key], available)
    return parsed


def _parse_source(key: str, fields: object, available: list[str]) -> dict[str, Any]:
    if not isinstance(fields, dict) or not fields:
        raise SettingsError(f"{key} must be a non-empty JSON object")
    unknown = set(fields) - _FIELDS
    if unknown:
        raise SettingsError(f"Unknown setting: {key}.{sorted(unknown)[0]}")
    parsed: dict[str, Any] = {}
    if "powerProfile" in fields:
        profile = fields["powerProfile"]
        if profile is not None and (not isinstance(profile, str) or profile not in available):
            raise SettingsError(f"Power profile is not offered here: {profile}")
        parsed["powerProfile"] = profile
    if "refreshTarget" in fields:
        parsed["refreshTarget"] = _parse_target(fields["refreshTarget"])
    return parsed


def _parse_target(target: object) -> str | int | float | None:
    if target is None or (isinstance(target, str) and target in _NAMED_TARGETS):
        return target
    # JSON booleans arrive as bool, which is an int in Python.
    if isinstance(target, bool) or not isinstance(target, (int, float)):
        raise SettingsError(f"Refresh rate must be highest, prefer60, a number or null: {target}")
    if not math.isfinite(target) or not MIN_HZ <= target <= MAX_HZ:
        raise SettingsError(f"Refresh rate must be between {MIN_HZ} and {MAX_HZ} Hz")
    return int(target) if float(target).is_integer() else float(target)


def apply_update(
    config: Config, update: dict[str, Any], available: list[str] | None = None
) -> tuple[Config, dict[str, str]]:
    """The config with a parsed update applied, and for each source whose
    profile had to be copied first (shared with the other source, or missing)
    the id it was mapped to before.

    `available` seeds a missing profile the way a first run would.
    """
    if "automaticApply" in update:
        config = replace(config, automatic_apply=update["automaticApply"])
    forks: dict[str, str] = {}
    for key in SOURCES:
        if key in update:
            config, forked_from = _edit_source(config, key, update[key], available)
            if forked_from is not None:
                forks[key] = forked_from
    return config, forks


def _mapped_id(config: Config, key: str) -> str:
    return config.battery_profile_id if key == "onBattery" else config.plugged_profile_id


def _remap(config: Config, key: str, profile_id: str) -> Config:
    if key == "onBattery":
        return replace(config, battery_profile_id=profile_id)
    return replace(config, plugged_profile_id=profile_id)


def _edit_source(
    config: Config, key: str, fields: dict[str, Any], available: list[str] | None
) -> tuple[Config, str | None]:
    mapped = _mapped_id(config, key)
    profile = config.profile(mapped)
    shared = config.battery_profile_id == config.plugged_profile_id
    forked_from = None
    if profile is None or shared:
        # Editing one power source must never change the other's profile.
        forked_from = mapped
        base = profile or _seeded(key, available)
        own_id, own_name = _OWN[key]
        profile = replace(base, id=_free_id(config, own_id), name=own_name)
        config = _remap(replace(config, profiles=(*config.profiles, profile)), key, profile.id)
    edited = replace(
        profile,
        power_profile=fields.get("powerProfile", profile.power_profile),
        refresh_target=fields.get("refreshTarget", profile.refresh_target),
    )
    profiles = tuple(edited if p.id == profile.id else p for p in config.profiles)
    return replace(config, profiles=profiles), forked_from


def _seeded(key: str, available: list[str] | None) -> Profile:
    seeded = seed_config(available)
    return seeded.profile(_OWN[key][0])  # type: ignore[return-value]


def _free_id(config: Config, base: str) -> str:
    taken = {p.id for p in config.profiles}
    if base not in taken:
        return base
    suffix = 2
    while f"{base}-{suffix}" in taken:
        suffix += 1
    return f"{base}-{suffix}"
