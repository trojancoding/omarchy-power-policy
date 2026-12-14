"""power-profiles-daemon, through powerprofilesctl."""

from __future__ import annotations

import re

from .command import Result, Run

# "* performance:" / "  balanced:" -- the active one carries a star.
_PROFILE_NAME = re.compile(r"^\s*\*?\s*([a-z][a-z0-9-]*):\s*$")


class PowerProfilesAdapter:
    def __init__(self, run: Run) -> None:
        self._run = run

    def available(self) -> list[str]:
        """Profile names this machine offers, in the daemon's own order.

        Not every machine has `performance`; seeding a profile that names one
        it lacks makes the first apply fail.
        """
        response = self._run(["powerprofilesctl", "list"])
        if response.returncode != 0:
            return []
        return [
            m.group(1) for line in response.stdout.splitlines() if (m := _PROFILE_NAME.match(line))
        ]

    def current(self) -> str | None:
        response = self._run(["powerprofilesctl", "get"])
        return (response.stdout.strip() or None) if response.returncode == 0 else None

    def set(self, profile: str) -> Result:
        response = self._run(["powerprofilesctl", "set", profile])
        if response.returncode == 0:
            return Result(True)
        return Result(False, response.stderr.strip() or "Unable to set power profile")
