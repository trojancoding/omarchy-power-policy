from omarchy_power_policy.adapters.command import Result, run_command
from omarchy_power_policy.adapters.upower import read_power_source


def test_a_missing_command_is_a_result_not_an_exception():
    assert run_command(["definitely-not-a-command-xyz"]).returncode == 127


def test_a_result_is_truthy_only_when_it_succeeded():
    assert Result(True)
    assert not Result(False, "why")


def test_the_power_source_is_read_from_upower():
    from omarchy_power_policy.adapters.command import CommandResult

    assert read_power_source(lambda argv: CommandResult(0, "b true\n", "")) == "battery"
    assert read_power_source(lambda argv: CommandResult(0, "b false\n", "")) == "plugged"


def test_an_unreadable_power_source_counts_as_plugged_in():
    """A desktop without UPower has no battery to save."""
    from omarchy_power_policy.adapters.command import CommandResult

    assert read_power_source(lambda argv: CommandResult(1, "", "no upower")) == "plugged"
