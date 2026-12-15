import json

from fakes import EXTERNAL, LAPTOP, ScriptedRun, monitors
from omarchy_power_policy.adapters.command import CommandResult
from omarchy_power_policy.adapters.hyprland import HyprlandAdapter


def adapter(*items, apply=CommandResult(0, "ok", "")):  # noqa: B008 - immutable reply
    run = ScriptedRun(
        {"hyprctl monitors": CommandResult(0, monitors(*items), ""), "hyprctl": apply}
    )
    return HyprlandAdapter(run, sleep=lambda _seconds: None), run


# --- finding the internal panel ----------------------------------------------


def test_the_internal_panel_is_found_beside_an_external_monitor():
    panel = adapter(EXTERNAL, LAPTOP)[0].internal_panel()

    assert panel.name == "eDP-1"
    assert panel.modes == (60.0, 165.0)


def test_an_external_only_layout_has_no_internal_panel():
    assert adapter(EXTERNAL)[0].internal_panel() is None


def test_a_disabled_internal_panel_is_ignored():
    assert adapter({**LAPTOP, "disabled": True})[0].internal_panel() is None


def test_a_dsi_panel_counts_as_internal():
    """ARM laptops and tablets bring the built-in panel up as DSI-*."""
    assert adapter({**LAPTOP, "name": "DSI-1"})[0].internal_panel() is not None


def test_two_internal_panels_are_too_ambiguous_to_touch():
    assert adapter(LAPTOP, {**LAPTOP, "name": "eDP-2"})[0].internal_panel() is None


def test_only_rates_at_the_current_resolution_are_offered():
    """At 1920x1200, a 60 Hz that exists only at 2560x1600 cannot be applied."""
    panel = adapter(
        {
            **LAPTOP,
            "width": 1920,
            "height": 1200,
            "availableModes": ["2560x1600@165.00Hz", "2560x1600@60.00Hz", "1920x1200@165.00Hz"],
        }
    )[0].internal_panel()

    assert panel.modes == (165.0,)


def test_unreadable_hyprctl_output_means_no_panel():
    run = ScriptedRun({"hyprctl monitors": CommandResult(0, "not json", "")})

    assert HyprlandAdapter(run).internal_panel() is None


# --- setting a rate ----------------------------------------------------------


def test_a_rate_change_keeps_the_panel_position_and_scale():
    """`auto` position would move the panel off the spot its config pins."""
    hypr, run = adapter(LAPTOP)

    hypr.set_refresh(165.0)
    applied = " ".join(next(a for a in run.calls if a[:2] == ["hyprctl", "eval"]))

    assert 'position = "1920x0"' in applied
    assert "scale = 2.00" in applied


def test_a_rate_already_in_effect_is_not_set_again():
    """Every Hyprland reload re-runs the display sync; re-sending the mode in
    effect would flicker the panel through a needless modeset."""
    hypr, run = adapter(LAPTOP)

    assert hypr.set_refresh(60.0).ok
    assert run.count("hyprctl monitors") == len(run.calls)


def test_a_change_is_verified_by_re_reading_the_monitor():
    """hyprctl can say ok and leave the rate where it was."""
    hypr, _ = adapter(LAPTOP)  # still 60 Hz after every apply

    result = hypr.set_refresh(165.0)

    assert not result.ok
    assert "stayed at 60.00 Hz" in result.message


def test_a_verified_change_succeeds():
    state = {"hz": 60.001}

    def run(argv):
        if argv[:2] == ["hyprctl", "monitors"]:
            return CommandResult(0, monitors({**LAPTOP, "refreshRate": state["hz"]}), "")
        state["hz"] = 165.001
        return CommandResult(0, "ok", "")

    assert HyprlandAdapter(run).set_refresh(165.0).ok


def test_a_keyword_refusal_that_exits_zero_is_a_failure():
    """`hyprctl keyword` prints its refusal to stdout and still exits 0."""
    refusal = CommandResult(0, "keyword can't work with non-legacy parsers. Use eval.", "")
    hypr, _ = adapter(LAPTOP, apply=refusal)

    assert hypr.set_refresh(165.0).message == "Hyprland refused the refresh-rate change"


def test_an_unadvertised_rate_is_refused_without_a_command():
    hypr, run = adapter(LAPTOP)

    assert not hypr.set_refresh(144.0).ok
    assert run.count("hyprctl eval") == 0


def test_a_monitor_name_that_could_inject_lua_is_refused():
    evil = {**LAPTOP, "name": 'eDP-1", evil = os.execute("x")--'}
    hypr, run = adapter(evil)

    assert hypr.internal_panel() is None or not hypr.set_refresh(165.0).ok
    assert run.count("hyprctl eval") == 0


def test_the_lua_call_is_the_first_attempt():
    """A Lua-configured Hyprland refuses `keyword`; a legacy one has no `hl`."""
    hypr, run = adapter(LAPTOP)

    hypr.set_refresh(165.0)
    first_apply = next(a for a in run.calls if a[:2] != ["hyprctl", "monitors"])

    assert first_apply[:2] == ["hyprctl", "eval"]
    assert json.dumps(first_apply).count("hl.monitor") == 1


# --- a panel that is switched off (DPMS) -------------------------------------


def test_a_change_to_a_dark_panel_is_accepted_without_the_rate_moving():
    """With DPMS off, Hyprland answers ok, keeps reporting the old rate, and
    commits the new mode when the panel wakes: resuming with the lid closed
    and the charger just plugged in must not read that as a failure."""
    hypr, run = adapter({**LAPTOP, "dpmsStatus": False})  # still 60 Hz

    assert hypr.set_refresh(165.0).ok
    assert run.count("hyprctl eval") == 1


def test_a_dark_panel_is_sent_the_mode_even_when_it_reports_that_rate():
    """Its reported rate can be stale beside a mode still waiting for wake,
    and a modeset cannot flicker a panel that is off."""
    hypr, run = adapter({**LAPTOP, "dpmsStatus": False})

    assert hypr.set_refresh(60.0).ok
    assert run.count("hyprctl eval") == 1


def test_a_lit_panel_still_verifies_its_rate():
    hypr, _ = adapter({**LAPTOP, "dpmsStatus": True})

    assert "stayed at 60.00 Hz" in hypr.set_refresh(165.0).message


# --- a mode Hyprland commits a moment later ----------------------------------


def changing_run(reads_before_change):
    """hyprctl that reports 60 Hz for a few reads after the apply, then 165."""
    state = {"applied": False, "reads": 0}

    def run(argv):
        if argv[:2] == ["hyprctl", "monitors"]:
            if state["applied"]:
                state["reads"] += 1
            late = state["applied"] and state["reads"] > reads_before_change
            return CommandResult(
                0, monitors({**LAPTOP, "refreshRate": 165.001 if late else 60.001}), ""
            )
        state["applied"] = True
        return CommandResult(0, "ok", "")

    return run


def test_a_change_committed_a_moment_later_is_verified():
    """Right after a modeset Hyprland can report the old rate for a moment;
    that was shown as "stayed at 60.00 Hz" while the screen went to 165."""
    naps = []

    result = HyprlandAdapter(changing_run(3), sleep=naps.append).set_refresh(165.0)

    assert result.ok
    assert len(naps) == 3


def test_a_change_that_never_lands_fails_after_the_deadline():
    naps = []

    result = HyprlandAdapter(changing_run(10**6), sleep=naps.append).set_refresh(165.0)

    assert "stayed at 60.00 Hz" in result.message
    assert sum(naps) <= 2.0
    assert sum(naps) >= 1.0
