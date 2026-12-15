"""What the settings view's refresh dropdown shows for a stored target
(qml/RefreshChoice.js, run here under Node)."""

from pathlib import Path

from fakes import run_js
from omarchy_power_policy.refresh import resolve_refresh

SOURCE = Path(__file__).parents[1] / "qml" / "RefreshChoice.js"
MODES = [60.0, 165.0]


def choices(*cases):
    """Each case is (stored, modes) or (stored, modes, customMode)."""
    return run_js(
        SOURCE, "return input.map((args) => context.choice(...args));", [list(c) for c in cases]
    )


def resolved(*cases):
    return run_js(SOURCE, "return input.map((args) => context.resolve(...args));", cases)


def test_refresh_choice_maps_stored_values():
    assert choices(
        (None, MODES),
        ("highest", MODES),
        ("prefer60", MODES),
        (60.4, MODES),
        (120, MODES),
        ("prefer60", [120.0, 165.0]),
    ) == [
        {"kind": "none", "hz": None},
        {"kind": "highest", "hz": None},
        {"kind": "rate", "hz": 60},
        {"kind": "rate", "hz": 60},
        {"kind": "custom", "hz": 120},
        {"kind": "custom", "hz": 60},
    ]


def test_an_unknown_stored_target_shows_as_custom():
    """A hand-edited file can hold anything; the view must still render."""
    assert choices(("max", MODES), (59.94, MODES), ({"a": 1}, MODES)) == [
        {"kind": "custom", "hz": None},
        {"kind": "rate", "hz": 60},
        {"kind": "custom", "hz": None},
    ]


def test_custom_mode_holds_an_offered_rate():
    """Typing 165 must not snap the dropdown back to the 165 Hz entry."""
    assert choices((165, MODES, True), ("highest", MODES, True)) == [
        {"kind": "custom", "hz": 165},
        {"kind": "custom", "hz": None},
    ]


def test_without_an_internal_panel_a_number_is_custom():
    assert choices((60, None), ("prefer60", None)) == [
        {"kind": "custom", "hz": 60},
        {"kind": "custom", "hz": 60},
    ]


def test_resolve_matches_python():
    cases = [(120, MODES), (112.5, MODES), (59.94, MODES), (1, MODES), (1000, MODES)]

    assert resolved(*cases) == [resolve_refresh(hz, modes) for hz, modes in cases]
    assert resolved((120, None), (120, [])) == [None, None]
