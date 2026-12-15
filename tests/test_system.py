from fakes import LAPTOP, ScriptedRun, monitors
from omarchy_power_policy.adapters.command import CommandResult, Result
from omarchy_power_policy.adapters.system import SystemAdapters


def machine(*panels):
    run = ScriptedRun(
        {
            "hyprctl monitors": CommandResult(0, monitors(*panels), ""),
            "powerprofilesctl get": CommandResult(0, "balanced\n", ""),
        }
    )
    return SystemAdapters(run, sleep=lambda _seconds: None), run


def test_a_snapshot_reads_each_source_once():
    """The panel refreshes every few seconds while open; status used to run
    hyprctl three times and powerprofilesctl twice per refresh."""
    system, run = machine(LAPTOP)

    snapshot = system.snapshot()

    assert run.count("hyprctl monitors") == 1
    assert run.count("powerprofilesctl get") == 1
    assert snapshot.power_profile == "balanced"
    assert snapshot.refresh_hz == 60.001
    assert snapshot.internal_modes == [60.0, 165.0]


def test_capabilities_follow_what_the_snapshot_found():
    system, _ = machine()  # no internal panel

    assert system.snapshot().capabilities == {"powerProfile": True, "internalRefreshRate": False}


def test_a_refresh_target_without_an_internal_panel_fails_plainly():
    system, _ = machine()

    assert system.set_refresh("prefer60") == Result(False, "Internal display is unavailable")


def test_a_refresh_target_resolves_to_an_advertised_rate():
    system, run = machine(LAPTOP)

    system.set_refresh("highest")

    assert any("2560x1600@165.00" in " ".join(argv) for argv in run.calls)


def test_a_target_that_cannot_be_resolved_fails_plainly():
    """A hand-written "max" used to raise out of the command, which then
    replied with a traceback instead of JSON."""
    system, run = machine(LAPTOP)

    result = system.set_refresh("max")

    assert result == Result(False, "Refresh target is not valid: max")
    assert run.count("hyprctl eval") == 0
