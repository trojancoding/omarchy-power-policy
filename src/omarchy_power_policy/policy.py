"""Pure policy decisions: which profile applies, when, and applying it.

Nothing here touches the system; adapters are passed in.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

from .models import Config, Profile

Source = Literal["battery", "plugged"]
Reason = Literal["login", "power-change", "display-change"]
SYSTEM_DEFAULT = "system-default"


class PolicyAdapters(Protocol):
    # Each returns something truthy on success; an adapters.Result also
    # carries a `message` saying why a change failed.
    def set_power(self, profile: str) -> object: ...
    def set_refresh(self, target: str | float) -> object: ...


@dataclass(frozen=True)
class ApplyReport:
    applied: tuple[str, ...] = ()
    errors: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, list[str]]:
        return {"applied": list(self.applied), "errors": list(self.errors)}


def automation_selection(persisted: str | None) -> str | None:
    """The selection an automatic apply evaluates with.

    A manual pick applies once and must not pin the profile, so automation
    always resolves through the mapping. Only System default, the off state,
    carries over.
    """
    return SYSTEM_DEFAULT if persisted == SYSTEM_DEFAULT else None


def automatic_reason(last_source: str | None, source: str, display_changed: bool) -> Reason | None:
    """Why an automatic apply is due, or None when nothing changed.

    The runtime state resets each session, so no recorded source means this
    is the first sync since sign-in.
    """
    if last_source is None:
        return "login"
    if source != last_source:
        return "power-change"
    if display_changed:
        return "display-change"
    return None


def selected_profile(config: Config, source: str, selection: str | None) -> Profile | None:
    if selection == SYSTEM_DEFAULT:
        return None
    mapped = config.battery_profile_id if source == "battery" else config.plugged_profile_id
    return config.profile(selection or mapped)


def _failure(summary: str, result: object) -> str:
    reason = getattr(result, "message", "")
    return f"{summary}: {reason}" if reason else summary


def apply_profile(
    profile: Profile,
    adapters: PolicyAdapters,
    capabilities: dict[str, bool] | None = None,
    refresh_only: bool = False,
) -> ApplyReport:
    """Apply each setting the profile owns and this machine supports.

    A setting whose capability is missing is skipped, not reported: a desktop
    with no internal panel has nothing to fail. `capabilities` of None means
    "not probed", so everything is attempted.
    """

    def supported(name: str) -> bool:
        return capabilities is None or bool(capabilities.get(name))

    applied: list[str] = []
    errors: list[str] = []
    if not refresh_only and profile.power_profile is not None and supported("powerProfile"):
        result = adapters.set_power(profile.power_profile)
        if result:
            applied.append("power_profile")
        else:
            errors.append(_failure("Could not apply power profile", result))
    if profile.refresh_target is not None and supported("internalRefreshRate"):
        result = adapters.set_refresh(profile.refresh_target)
        if result:
            applied.append("refresh_rate")
        else:
            errors.append(_failure("Could not apply internal display refresh rate", result))
    return ApplyReport(tuple(applied), tuple(errors))
