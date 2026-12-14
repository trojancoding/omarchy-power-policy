from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Profile:
    id: str
    name: str
    power_profile: str | None
    refresh_target: str | float | None

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> Profile:
        return cls(
            id=str(value["id"]),
            name=str(value["name"]),
            power_profile=value.get("powerProfile"),
            refresh_target=value.get("refreshTarget"),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "powerProfile": self.power_profile,
            "refreshTarget": self.refresh_target,
        }


@dataclass(frozen=True)
class Config:
    version: int
    automatic_apply: bool
    battery_profile_id: str
    plugged_profile_id: str
    profiles: tuple[Profile, ...]

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> Config:
        # Unknown keys, such as a retired `keepManualChanges`, are ignored so
        # an older config keeps loading.
        mapping = value["mappings"]
        return cls(
            version=int(value["version"]),
            automatic_apply=bool(value["automaticApply"]),
            battery_profile_id=str(mapping["onBattery"]),
            plugged_profile_id=str(mapping["pluggedIn"]),
            profiles=tuple(Profile.from_dict(item) for item in value["profiles"]),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "automaticApply": self.automatic_apply,
            "mappings": {
                "onBattery": self.battery_profile_id,
                "pluggedIn": self.plugged_profile_id,
            },
            "profiles": [profile.to_dict() for profile in self.profiles],
        }

    def profile(self, profile_id: str | None) -> Profile | None:
        return next((p for p in self.profiles if p.id == profile_id), None)
