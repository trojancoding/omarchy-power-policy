"""What each command does, end to end against a fake machine."""

import json

from omarchy_power_policy.adapters.command import Result

# --- status ------------------------------------------------------------------


def test_status_exposes_the_panel_contract(session):
    _, status = session.run("status")

    assert {
        "activeSelection",
        "powerSource",
        "automaticApply",
        "capabilities",
        "lastReport",
        "profiles",
        "mappings",
        "actual",
    } <= status.keys()
    assert status["actual"] == {"powerProfile": "balanced", "refreshHz": 60.0}


def test_status_reads_the_machine_once(session):
    session.run("status")

    assert session.machine.snapshots == 1


def test_status_resolves_each_refresh_target_to_a_real_rate(session):
    """'highest' and 'prefer60' mean nothing to a user; the panel shows Hz."""
    _, status = session.run("status")
    by_id = {p["id"]: p for p in status["profiles"]}

    assert by_id["plugged-in"]["resolvedRefreshHz"] == 165.0
    assert by_id["on-battery"]["resolvedRefreshHz"] == 60.0


# --- use ---------------------------------------------------------------------


def test_use_applies_the_picked_profile_now(session):
    _, status = session.run("use", "on-battery")

    assert ("power", "power-saver") in session.machine.calls
    assert status["activeSelection"] == "on-battery"


def test_use_system_default_changes_nothing(session):
    _, status = session.run("use", "system-default")

    assert session.machine.calls == []
    assert status["lastReport"]["applied"] == []


def test_use_refuses_an_unknown_profile(session):
    code, reply = session.run("use", "turbo")

    assert code == 2
    assert reply["message"] == "Unknown profile: turbo"


# --- config ------------------------------------------------------------------


def test_config_update_persists_automatic_apply(session):
    _, status = session.run("config", "update", '{"automaticApply": false}')

    assert status["automaticApply"] is False
    assert json.loads(session.config_path.read_text())["automaticApply"] is False


def test_config_update_refuses_unknown_fields(session):
    code, _ = session.run("config", "update", '{"keepManualChanges": true}')

    assert code == 2


def test_config_update_refuses_malformed_json(session):
    code, reply = session.run("config", "update", "{nope")

    assert code == 2
    assert "JSON" in reply["message"]


def test_an_older_config_with_retired_fields_still_loads(session):
    session.config_path.write_text(
        json.dumps(
            {
                "version": 1,
                "automaticApply": True,
                "keepManualChanges": False,
                "mappings": {"onBattery": "on-battery", "pluggedIn": "plugged-in"},
                "profiles": [
                    {
                        "id": "on-battery",
                        "name": "On battery",
                        "powerProfile": "power-saver",
                        "refreshTarget": "prefer60",
                    },
                    {
                        "id": "plugged-in",
                        "name": "Plugged in",
                        "powerProfile": "performance",
                        "refreshTarget": "highest",
                    },
                ],
            }
        )
    )

    code, status = session.run("status")

    assert code == 0
    assert status["automaticApply"] is True


# --- sync: what the shell service calls on every event -----------------------


def test_the_first_sync_applies_the_mapped_profile_as_a_login(session):
    _, reply = session.run("sync")

    assert reply["sync"]["reason"] == "login"
    assert session.machine.calls == [("power", "performance"), ("refresh", "highest")]
    assert "plugged-in" in reply["sync"]["message"]


def test_a_repeated_sync_on_the_same_source_applies_nothing(session):
    """The shell re-runs sync whenever it reloads."""
    session.run("sync")
    session.machine.calls.clear()

    _, reply = session.run("sync")

    assert reply["sync"]["reason"] is None
    assert session.machine.calls == []


def test_unplugging_applies_the_battery_profile(session):
    session.run("sync")
    session.machine.calls.clear()
    session.source = "battery"

    _, reply = session.run("sync")

    assert reply["sync"]["reason"] == "power-change"
    assert session.machine.calls == [("power", "power-saver"), ("refresh", "prefer60")]
    assert reply["activeSelection"] == "on-battery"


def test_a_manual_pick_gives_way_to_the_mapping_at_the_next_power_change(session):
    session.run("sync")
    session.run("use", "on-battery")
    session.source = "battery"
    session.run("sync")
    session.machine.calls.clear()
    session.source = "plugged"

    _, reply = session.run("sync")

    assert ("power", "performance") in session.machine.calls
    assert reply["activeSelection"] == "plugged-in"


def test_a_display_event_reapplies_only_the_refresh_rate(session):
    """Omarchy's undock recovery reloads Hyprland, which brings the panel back
    at the rate pinned in the monitor config."""
    session.source = "battery"
    session.run("sync")
    session.machine.calls.clear()

    _, reply = session.run("sync", "display")

    assert reply["sync"]["reason"] == "display-change"
    assert session.machine.calls == [("refresh", "prefer60")]


def test_a_display_event_without_the_internal_panel_does_nothing(session):
    session.run("sync")
    session.machine.calls.clear()
    session.machine.modes = None

    _, reply = session.run("sync", "display")

    assert reply["sync"]["reason"] is None
    assert session.machine.calls == []


def test_system_default_suppresses_automatic_applies(session):
    session.run("use", "system-default")
    session.source = "battery"

    _, reply = session.run("sync")

    assert session.machine.calls == []
    assert "System default" in reply["sync"]["message"]


def test_disabled_automation_applies_nothing_and_keeps_the_selection(session):
    session.run("config", "update", '{"automaticApply": false}')
    session.run("use", "on-battery")
    session.machine.calls.clear()

    _, reply = session.run("sync")

    assert session.machine.calls == []
    assert reply["activeSelection"] == "on-battery"
    assert "off" in reply["sync"]["message"]


def test_a_mapping_to_a_missing_profile_is_reported(session):
    session.run("config", "update", '{"automaticApply": true}')  # writes the config file
    config = json.loads(session.config_path.read_text())
    config["mappings"]["pluggedIn"] = "gone"
    session.config_path.write_text(json.dumps(config))

    _, reply = session.run("sync")

    assert reply["sync"]["errors"] == ["The mapped profile for plugged does not exist"]


def test_a_failure_is_reported_with_its_reason(session):
    session.machine.refresh_result = Result(False, "Refresh rate stayed at 165.00 Hz")

    _, reply = session.run("sync")

    assert reply["sync"]["errors"] == [
        "Could not apply internal display refresh rate: Refresh rate stayed at 165.00 Hz"
    ]
    assert reply["lastReport"]["errors"] == reply["sync"]["errors"]


def test_a_command_that_cannot_get_the_state_reports_it_is_busy(session, monkeypatch):
    import fcntl

    from omarchy_power_policy import state

    monkeypatch.setattr(state, "LOCK_TIMEOUT_SECONDS", 0.1)
    state_path = state.runtime_path(session.config_path)
    lock_path = state_path.with_name(state_path.name + ".lock")
    with open(lock_path, "a") as holder:
        fcntl.flock(holder, fcntl.LOCK_EX)

        code, reply = session.run("sync")

    assert code == 1
    assert "busy" in reply["message"]
    assert session.machine.calls == []
