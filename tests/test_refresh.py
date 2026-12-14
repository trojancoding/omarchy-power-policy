from omarchy_power_policy.refresh import resolve_refresh


def test_prefer60_accepts_a_fractional_equivalent():
    assert resolve_refresh("prefer60", [59.94, 120.0]) == 59.94


def test_prefer60_chooses_the_nearest_then_the_lower_on_a_tie():
    assert resolve_refresh("prefer60", [48.0, 72.0]) == 48.0


def test_a_missing_exact_rate_uses_the_nearest_advertised_one():
    assert resolve_refresh(120.0, [60.0, 165.0]) == 165.0


def test_highest_uses_the_largest_advertised_rate():
    assert resolve_refresh("highest", [60.0, 144.0, 120.0]) == 144.0
