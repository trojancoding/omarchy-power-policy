from fakes import ScriptedRun
from omarchy_power_policy.adapters.command import CommandResult
from omarchy_power_policy.adapters.power_profiles import PowerProfilesAdapter

LISTING = (
    "* performance:\n"
    "    CpuDriver:\tamd_pstate\n"
    "    Degraded:   no\n"
    "\n"
    "  balanced:\n"
    "    CpuDriver:\tamd_pstate\n"
    "\n"
    "  power-saver:\n"
    "    CpuDriver:\tamd_pstate\n"
)


def test_available_profiles_are_read_in_the_daemons_order():
    run = ScriptedRun({"powerprofilesctl list": CommandResult(0, LISTING, "")})

    assert PowerProfilesAdapter(run).available() == ["performance", "balanced", "power-saver"]


def test_no_daemon_means_no_profiles_and_no_current_one():
    adapter = PowerProfilesAdapter(lambda argv: CommandResult(127, "", "not found"))

    assert adapter.available() == []
    assert adapter.current() is None


def test_the_current_profile_is_read():
    run = ScriptedRun({"powerprofilesctl get": CommandResult(0, "power-saver\n", "")})

    assert PowerProfilesAdapter(run).current() == "power-saver"


def test_a_successful_change_carries_no_message():
    result = PowerProfilesAdapter(ScriptedRun()).set("balanced")

    assert result.ok
    assert result.message == ""


def test_a_failed_change_carries_the_daemons_reason():
    run = ScriptedRun({"powerprofilesctl set": CommandResult(1, "", "Unknown profile")})

    assert PowerProfilesAdapter(run).set("turbo").message == "Unknown profile"
