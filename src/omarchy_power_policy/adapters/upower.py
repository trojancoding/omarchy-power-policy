"""The power source, from UPower."""

from __future__ import annotations

from .command import Run


def read_power_source(run: Run) -> str:
    """ "battery" or "plugged". Without UPower there is no battery to save."""
    response = run(
        [
            "busctl",
            "get-property",
            "org.freedesktop.UPower",
            "/org/freedesktop/UPower",
            "org.freedesktop.UPower",
            "OnBattery",
        ]
    )
    on_battery = response.returncode == 0 and response.stdout.strip().endswith("true")
    return "battery" if on_battery else "plugged"
