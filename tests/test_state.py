import fcntl
import json

import pytest

from omarchy_power_policy.config import default_config_path
from omarchy_power_policy.state import locked_runtime, read_runtime, runtime_path


def test_the_state_is_held_exclusively_while_it_is_updated(tmp_path):
    """The panel's `use` and the service's `sync` both read-modify-write it;
    unlocked, a slow apply in one silently discarded the other's write."""
    path = tmp_path / "state.json"

    with locked_runtime(path) as runtime:
        runtime["activeSelection"] = "on-battery"
        with (
            open(path.with_name(path.name + ".lock"), "a") as other,
            pytest.raises(BlockingIOError),
        ):
            fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)

    assert read_runtime(path)["activeSelection"] == "on-battery"


def test_nothing_is_written_when_the_update_fails(tmp_path):
    path = tmp_path / "state.json"

    def fail_midway():
        with locked_runtime(path) as runtime:
            runtime["activeSelection"] = "on-battery"
            raise RuntimeError

    with pytest.raises(RuntimeError):
        fail_midway()

    assert read_runtime(path)["activeSelection"] is None


def test_retired_keys_are_dropped(tmp_path):
    path = tmp_path / "state.json"
    path.write_text(json.dumps({"activeSelection": "on-battery", "overrides": {}}))

    assert "overrides" not in read_runtime(path)


def test_a_corrupt_state_file_reads_as_empty(tmp_path):
    path = tmp_path / "state.json"
    path.write_text("{not json")

    assert read_runtime(path)["lastSource"] is None


def test_the_state_lives_in_the_session_runtime_directory(tmp_path, monkeypatch):
    """It must reset at sign-in, which is what makes the first sync a login."""
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))

    assert runtime_path(default_config_path()) == tmp_path / "omarchy-power-policy-state.json"
