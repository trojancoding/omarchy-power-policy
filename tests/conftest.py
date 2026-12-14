import json

import pytest

from fakes import FakeMachine
from omarchy_power_policy.cli import run_cli


class Session:
    """A config path, a fake machine, and a power source a test can flip."""

    def __init__(self, tmp_path) -> None:
        self.config_path = tmp_path / "power-policy.json"
        self.machine = FakeMachine()
        self.source = "plugged"

    def run(self, *argv: str) -> tuple[int, dict]:
        result = run_cli(
            list(argv),
            config_path=self.config_path,
            machine=self.machine,
            power_source=lambda: self.source,
        )
        return result.exit_code, json.loads(result.stdout)


@pytest.fixture
def session(tmp_path) -> Session:
    return Session(tmp_path)
