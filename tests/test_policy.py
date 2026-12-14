from omarchy_power_policy.adapters.command import Result
from omarchy_power_policy.config import seed_config
from omarchy_power_policy.policy import (
    apply_profile,
    automatic_reason,
    automation_selection,
    selected_profile,
)

OK = Result(True)


class Adapters:
    def __init__(self, refresh=OK):
        self.calls = []
        self.refresh = refresh

    def set_power(self, profile):
        self.calls.append(("power", profile))
        return Result(True)

    def set_refresh(self, target):
        self.calls.append(("refresh", target))
        return self.refresh


CONFIG = seed_config(["performance", "balanced", "power-saver"])


# --- Which profile applies ---------------------------------------------------


def test_the_mapping_picks_the_profile_for_the_power_source():
    assert selected_profile(CONFIG, "battery", None).id == "on-battery"
    assert selected_profile(CONFIG, "plugged", None).id == "plugged-in"


def test_an_explicit_selection_wins_over_the_mapping():
    assert selected_profile(CONFIG, "battery", "plugged-in").id == "plugged-in"


def test_system_default_selects_nothing():
    assert selected_profile(CONFIG, "battery", "system-default") is None


def test_a_manual_pick_does_not_survive_into_an_automatic_apply():
    """A manual pick applies once; feeding it back into automation pinned the
    profile, so plugging and unplugging kept re-applying the last click."""
    assert automation_selection("on-battery") is None
    assert automation_selection(None) is None


def test_system_default_stays_off_across_automatic_applies():
    assert automation_selection("system-default") == "system-default"


# --- When automation acts ----------------------------------------------------


def test_the_first_sync_of_a_session_is_a_login():
    assert automatic_reason(None, "plugged", display_changed=False) == "login"


def test_a_changed_source_is_a_power_change():
    assert automatic_reason("plugged", "battery", display_changed=False) == "power-change"


def test_a_steady_source_needs_nothing():
    """A shell reload re-runs the sync; it must not re-apply."""
    assert automatic_reason("battery", "battery", display_changed=False) is None


def test_a_display_event_on_a_steady_source_is_a_display_change():
    assert automatic_reason("battery", "battery", display_changed=True) == "display-change"


# --- Applying ----------------------------------------------------------------


def test_both_settings_are_applied():
    adapters = Adapters()

    report = apply_profile(selected_profile(CONFIG, "battery", None), adapters)

    assert adapters.calls == [("power", "power-saver"), ("refresh", "prefer60")]
    assert report.applied == ("power_profile", "refresh_rate")
    assert report.errors == ()


def test_refresh_only_leaves_the_power_profile_alone():
    """A display change only brought the panel back at the config's rate."""
    adapters = Adapters()

    apply_profile(selected_profile(CONFIG, "battery", None), adapters, refresh_only=True)

    assert adapters.calls == [("refresh", "prefer60")]


def test_an_unavailable_capability_is_skipped_without_an_error():
    """A desktop with no internal panel is not a failure to report."""
    adapters = Adapters()

    report = apply_profile(
        selected_profile(CONFIG, "plugged", None),
        adapters,
        capabilities={"powerProfile": True, "internalRefreshRate": False},
    )

    assert report.errors == ()
    assert ("refresh", "highest") not in adapters.calls


def test_an_adapter_failure_reason_reaches_the_report():
    adapters = Adapters(refresh=Result(False, "Refresh rate stayed at 165.00 Hz"))

    report = apply_profile(selected_profile(CONFIG, "battery", None), adapters)

    assert report.applied == ("power_profile",)
    assert report.errors == (
        "Could not apply internal display refresh rate: Refresh rate stayed at 165.00 Hz",
    )
