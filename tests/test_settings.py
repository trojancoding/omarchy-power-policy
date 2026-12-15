"""Validating a settings update from the panel and applying it to the config."""

import json

import pytest

from omarchy_power_policy.config import seed_config
from omarchy_power_policy.models import Config, Profile
from omarchy_power_policy.settings import SettingsError, apply_update, parse_update

AVAILABLE = ["performance", "balanced", "power-saver"]


def config_with(battery_id, plugged_id, *profiles):
    return Config(1, True, battery_id, plugged_id, tuple(profiles))


def edit(config, update, available=AVAILABLE):
    return apply_update(config, parse_update(update, available))


def by_id(config):
    return {p.id: p for p in config.profiles}


# --- validation --------------------------------------------------------------


def test_partial_update_changes_only_given_fields():
    config, forks = edit(seed_config(), {"pluggedIn": {"refreshTarget": 120}})
    profiles = by_id(config)

    assert profiles["plugged-in"].refresh_target == 120
    assert profiles["plugged-in"].power_profile == "performance"
    assert profiles["on-battery"] == by_id(seed_config())["on-battery"]
    assert forks == {}


@pytest.mark.parametrize(
    "update",
    [
        [],
        {},
        {"x": 1},
        {"onBattery": {}},
        {"onBattery": "highest"},
        {"onBattery": {"name": "x"}},
        {"onBattery": {"refreshTarget": True}},
        {"onBattery": {"refreshTarget": 0}},
        {"onBattery": {"refreshTarget": 1001}},
        {"onBattery": {"refreshTarget": float("nan")}},
        {"onBattery": {"refreshTarget": float("inf")}},
        {"onBattery": {"refreshTarget": "max"}},
        {"onBattery": {"refreshTarget": [60]}},
        {"onBattery": {"powerProfile": "turbo"}},
        {"onBattery": {"powerProfile": 3}},
        {"automaticApply": "yes"},
    ],
)
def test_each_bad_value_is_refused(update):
    with pytest.raises(SettingsError):
        parse_update(update, AVAILABLE)


def test_nan_from_json_is_refused():
    """Python's json reads NaN, so the panel could send it."""
    with pytest.raises(SettingsError):
        parse_update(json.loads('{"onBattery": {"refreshTarget": NaN}}'), AVAILABLE)


def test_every_allowed_value_is_accepted():
    for target in (None, "highest", "prefer60", 1, 60, 59.94, 1000):
        parse_update({"onBattery": {"refreshTarget": target}}, AVAILABLE)
    for profile in (None, *AVAILABLE):
        parse_update({"pluggedIn": {"powerProfile": profile}}, AVAILABLE)
    parse_update({"automaticApply": False}, AVAILABLE)


def test_whole_floats_are_stored_as_ints():
    whole = parse_update({"onBattery": {"refreshTarget": 120.0}}, AVAILABLE)
    fractional = parse_update({"onBattery": {"refreshTarget": 59.94}}, AVAILABLE)

    assert whole["onBattery"]["refreshTarget"] == 120
    assert isinstance(whole["onBattery"]["refreshTarget"], int)
    assert fractional["onBattery"]["refreshTarget"] == 59.94


def test_no_daemon_allows_only_dont_change():
    with pytest.raises(SettingsError):
        parse_update({"onBattery": {"powerProfile": "balanced"}}, [])

    assert parse_update({"onBattery": {"powerProfile": None}}, []) == {
        "onBattery": {"powerProfile": None}
    }


# --- applying ----------------------------------------------------------------


def test_automatic_apply_is_updated():
    config, _ = edit(seed_config(), {"automaticApply": False})

    assert config.automatic_apply is False


def test_a_shared_profile_is_copied_before_editing():
    shared = Profile("x", "Mine", "balanced", "highest")
    config, forks = edit(
        config_with("x", "x", shared), {"onBattery": {"powerProfile": "power-saver"}}
    )
    profiles = by_id(config)

    assert config.battery_profile_id == "on-battery"
    assert config.plugged_profile_id == "x"
    assert profiles["on-battery"] == Profile("on-battery", "On battery", "power-saver", "highest")
    assert profiles["x"] == shared
    assert forks == {"onBattery": "x"}


def test_a_copy_takes_the_next_free_id():
    shared = Profile("x", "Mine", "balanced", "highest")
    taken = Profile("on-battery", "Old", None, None)
    config, _ = edit(config_with("x", "x", shared, taken), {"onBattery": {"refreshTarget": 60}})

    assert config.battery_profile_id == "on-battery-2"
    assert by_id(config)["on-battery"] == taken


def test_a_missing_mapped_profile_is_created_from_defaults():
    plugged = Profile("plugged-in", "Plugged in", "performance", "highest")
    config, forks = edit(
        config_with("gone", "plugged-in", plugged), {"onBattery": {"refreshTarget": 90}}
    )

    assert config.battery_profile_id == "on-battery"
    assert by_id(config)["on-battery"] == Profile("on-battery", "On battery", "power-saver", 90)
    assert forks == {"onBattery": "gone"}


def test_unedited_fields_keep_hand_written_values():
    plugged = Profile("plugged-in", "Plugged in", "performance", "max")
    battery = Profile("on-battery", "On battery", "power-saver", "prefer60")
    config, _ = edit(
        config_with("on-battery", "plugged-in", battery, plugged),
        {"pluggedIn": {"powerProfile": "balanced"}},
    )

    assert by_id(config)["plugged-in"].refresh_target == "max"
    assert by_id(config)["plugged-in"].power_profile == "balanced"


def test_unmapped_profiles_and_their_order_are_kept():
    first = Profile("quiet", "Quiet", "power-saver", 60)
    battery = Profile("on-battery", "On battery", "power-saver", "prefer60")
    plugged = Profile("plugged-in", "Plugged in", "performance", "highest")
    config, _ = edit(
        config_with("on-battery", "plugged-in", first, battery, plugged),
        {"onBattery": {"refreshTarget": "highest"}},
    )

    assert [p.id for p in config.profiles] == ["quiet", "on-battery", "plugged-in"]
    assert by_id(config)["quiet"] == first
