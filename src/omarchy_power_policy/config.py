from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from .models import Config, Profile

CONFIG_VERSION = 1


def default_config_path() -> Path:
    config_home = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return config_home / "omarchy" / "power-policy.json"


def _pick(available: list[str] | None, preferred: tuple[str, ...]) -> str | None:
    """First preferred profile the machine actually offers.

    `available` of None means "not probed", which keeps the standard names.
    An empty list means there is no power-profile daemon, so the profiles are
    seeded without a power-profile target rather than one that cannot apply.
    """
    if available is None:
        return preferred[0]
    for name in preferred:
        if name in available:
            return name
    return None


def seed_config(available: list[str] | None = None) -> Config:
    battery = Profile(
        "on-battery", "On battery", _pick(available, ("power-saver", "balanced")), "prefer60"
    )
    plugged = Profile(
        "plugged-in", "Plugged in", _pick(available, ("performance", "balanced")), "highest"
    )
    return Config(
        version=CONFIG_VERSION,
        automatic_apply=True,
        battery_profile_id=battery.id,
        plugged_profile_id=plugged.id,
        profiles=(battery, plugged),
    )


def load_config(path: Path | None = None, available: list[str] | None = None) -> Config:
    path = path or default_config_path()
    if not path.exists():
        return seed_config(available)
    with path.open(encoding="utf-8") as file:
        return Config.from_dict(json.load(file))


def save_config(path: Path | None, config: Config) -> None:
    path = path or default_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    # A staging file of its own, so concurrent saves cannot write into each
    # other's; the rename then swaps in a complete file.
    descriptor, staging = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            json.dump(config.to_dict(), file, indent=2)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())
        os.replace(staging, path)
    except BaseException:
        Path(staging).unlink(missing_ok=True)
        raise
