from omarchy_power_policy.config import load_config


def test_new_config_has_editable_conservative_templates(tmp_path):
    config = load_config(tmp_path / "config.json")

    assert [profile.name for profile in config.profiles] == ["On battery", "Plugged in"]
    assert config.profiles[0].power_profile == "power-saver"
    assert config.profiles[0].refresh_target == "prefer60"
    assert config.profiles[1].power_profile == "performance"
    assert config.profiles[1].refresh_target == "highest"
    assert config.automatic_apply is True


def test_system_default_is_not_a_saved_profile(tmp_path):
    config = load_config(tmp_path / "config.json")

    assert all(profile.id != "system-default" for profile in config.profiles)


def test_defaults_use_the_profiles_this_machine_actually_offers():
    """A machine with no `performance` profile would otherwise fail to apply
    its plugged-in profile out of the box."""
    from omarchy_power_policy.config import seed_config

    config = seed_config(["balanced", "power-saver"])
    by_id = {profile.id: profile for profile in config.profiles}

    assert by_id["on-battery"].power_profile == "power-saver"
    assert by_id["plugged-in"].power_profile == "balanced"


def test_defaults_prefer_performance_when_it_exists():
    from omarchy_power_policy.config import seed_config

    by_id = {p.id: p for p in seed_config(["performance", "balanced", "power-saver"]).profiles}

    assert by_id["plugged-in"].power_profile == "performance"
    assert by_id["on-battery"].power_profile == "power-saver"


def test_defaults_leave_the_power_profile_unset_when_no_daemon_is_present():
    from omarchy_power_policy.config import seed_config

    by_id = {p.id: p for p in seed_config([]).profiles}

    assert by_id["plugged-in"].power_profile is None
    assert by_id["on-battery"].power_profile is None


def test_saving_does_not_depend_on_a_shared_staging_file(tmp_path):
    """Two processes saving at once each need their own staging file; one fixed
    name let a second writer clobber the first one's half-written file."""
    from omarchy_power_policy.config import save_config, seed_config

    path = tmp_path / "power-policy.json"
    (tmp_path / "power-policy.json.tmp").mkdir()  # the old fixed name, taken

    save_config(path, seed_config())

    assert load_config(path) == seed_config()


def test_saving_leaves_no_staging_files_behind(tmp_path, monkeypatch):
    import pytest

    from omarchy_power_policy import config as config_module

    path = tmp_path / "power-policy.json"
    config_module.save_config(path, config_module.seed_config())

    def fail(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(config_module.json, "dump", fail)
    with pytest.raises(OSError, match="disk full"):
        config_module.save_config(path, config_module.seed_config())

    assert sorted(p.name for p in tmp_path.iterdir()) == ["power-policy.json"]
