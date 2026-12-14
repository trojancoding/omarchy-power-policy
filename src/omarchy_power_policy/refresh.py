"""Resolving a profile's refresh target to a rate the panel offers."""

from __future__ import annotations

PREFERRED_HZ = 60.0


def resolve_refresh(target: str | float, modes: list[float]) -> float:
    """`"highest"`, `"prefer60"` or a number, to the closest advertised rate.

    A tie goes to the lower rate, which saves more power. 59.94 Hz counts as
    60 Hz simply by being the closest.
    """
    if not modes:
        raise ValueError("no display modes are available")
    rates = sorted(set(modes))
    if target == "highest":
        return rates[-1]
    desired = PREFERRED_HZ if target == "prefer60" else float(target)
    return min(rates, key=lambda rate: (abs(rate - desired), rate))
