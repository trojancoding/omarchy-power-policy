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


def hold_lock(path):
    lock = open(path.with_name(path.name + ".lock"), "a")  # noqa: SIM115
    fcntl.flock(lock, fcntl.LOCK_EX)
    return lock


def test_waiting_for_the_state_gives_up_at_a_deadline(tmp_path):
    """A frozen process holding the lock used to block every later command
    for good."""
    import time

    from omarchy_power_policy.state import StateBusy

    path = tmp_path / "state.json"
    holder = hold_lock(path)
    started = time.monotonic()

    with pytest.raises(StateBusy), locked_runtime(path, timeout=0.2):
        pass

    assert time.monotonic() - started < 2
    holder.close()


def test_a_lock_released_before_the_deadline_is_taken(tmp_path):
    import threading

    path = tmp_path / "state.json"
    holder = hold_lock(path)
    threading.Timer(0.1, holder.close).start()

    with locked_runtime(path, timeout=5) as runtime:
        runtime["activeSelection"] = "on-battery"

    assert read_runtime(path)["activeSelection"] == "on-battery"


# --- the config lock ---------------------------------------------------------


def test_the_config_lock_lives_beside_the_config(tmp_path):
    from omarchy_power_policy.state import config_lock_path

    assert config_lock_path(tmp_path / "power-policy.json") == tmp_path / "power-policy.json.lock"


def test_the_config_lock_gives_up_at_a_deadline(tmp_path):
    """Saving settings must not wait forever behind a stuck save."""
    import time

    from omarchy_power_policy.state import StateBusy, config_lock_path, exclusive_lock

    lock_path = config_lock_path(tmp_path / "power-policy.json")
    holder = open(lock_path, "a")  # noqa: SIM115
    fcntl.flock(holder, fcntl.LOCK_EX)
    started = time.monotonic()

    with pytest.raises(StateBusy), exclusive_lock(lock_path, timeout=0.2):
        pass

    assert time.monotonic() - started < 2
    holder.close()
