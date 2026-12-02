"""Tests for change detection."""

from __future__ import annotations

import pytest

from price_monitor import ChangeType, PricePoint, Segment, detect_changes, is_notable


def _point(name: str, price: float, competitor: str = "Dataflow", **kwargs) -> PricePoint:
    return PricePoint(
        competitor=competitor,
        plan_name=name,
        segment=kwargs.pop("segment", Segment.MID_MARKET),
        price=price,
        **kwargs,
    )


def test_an_unchanged_price_is_not_a_change(market):
    changes = detect_changes(market, list(market))
    assert all(c.change_type == ChangeType.UNCHANGED for c in changes)


def test_a_price_cut_is_detected(market):
    current = [p if p.plan_name != "Team" else _point("Team", 149) for p in market]
    changes = detect_changes(market, current)
    team = next(c for c in changes if c.plan_name == "Team")
    assert team.change_type == ChangeType.DECREASE
    assert team.delta == -50
    assert team.pct_change == pytest.approx(-50 / 199)


def test_a_price_increase_is_detected(market):
    current = [p if p.plan_name != "Team" else _point("Team", 249) for p in market]
    changes = detect_changes(market, current)
    team = next(c for c in changes if c.plan_name == "Team")
    assert team.change_type == ChangeType.INCREASE


def test_a_tiny_move_is_noise(market):
    """Billing systems round. Reporting a $0.50 move trains people to
    ignore the monitor."""
    current = [p if p.plan_name != "Team" else _point("Team", 199.5) for p in market]
    changes = detect_changes(market, current)
    team = next(c for c in changes if c.plan_name == "Team")
    assert team.change_type == ChangeType.UNCHANGED


def test_a_new_plan_is_detected(market):
    current = list(market) + [_point("Pro", 179, competitor="Loopware")]
    changes = detect_changes(market, current)
    pro = next(c for c in changes if c.plan_name == "Pro")
    assert pro.change_type == ChangeType.NEW


def test_a_removed_plan_is_detected(market):
    current = [p for p in market if p.plan_name != "Lite"]
    changes = detect_changes(market, current)
    lite = next(c for c in changes if c.plan_name == "Lite")
    assert lite.change_type == ChangeType.REMOVED


def test_a_renamed_plan_at_the_same_price_is_not_a_new_plan(market):
    """'Pro' becoming 'Pro (new)' at the same price is a rename."""
    previous = [_point("Pro", 179, competitor="Loopware")]
    current = [_point("Pro (new)", 179, competitor="Loopware")]
    changes = detect_changes(previous, current)
    assert not any(c.change_type == ChangeType.NEW for c in changes)
    assert not any(c.change_type == ChangeType.REMOVED for c in changes)


def test_a_cheaper_version_of_an_existing_plan_is_a_new_plan(market):
    """A competitor launching a cheaper tier is not a rename."""
    previous = [_point("Pro", 179, competitor="Loopware")]
    current = [
        _point("Pro", 179, competitor="Loopware"),
        _point("Pro Lite", 99, competitor="Loopware"),
    ]
    changes = detect_changes(previous, current)
    assert any(c.change_type == ChangeType.NEW and c.plan_name == "Pro Lite" for c in changes)


def test_feature_changes_are_recorded(market):
    current = [
        _point("Team", 199, features=frozenset({"sso", "api_access"})),
        market[1],
        market[2],
    ]
    changes = detect_changes(market, current)
    team = next(c for c in changes if c.plan_name == "Team")
    assert "email_support" in team.features_removed


def test_notable_requires_a_real_move(market):
    current = [p if p.plan_name != "Team" else _point("Team", 195) for p in market]
    changes = detect_changes(market, current)
    team = next(c for c in changes if c.plan_name == "Team")
    assert not is_notable(team)


def test_an_unchanged_price_is_never_notable(market):
    """A move inside the noise threshold is an UNCHANGED change, and
    an unchanged change is never worth waking anyone for.

    The fixture has to produce a change that is actually *unchanged*:
    $199 to $199.50 is inside the $1 noise threshold. The other test
    moves the price by $4, which is a real move of 2% -- it is not
    notable because 2% is small, not because the price did not move,
    so it does not exercise this rule at all.
    """
    current = [p if p.plan_name != "Team" else _point("Team", 199.50) for p in market]
    changes = detect_changes(market, current)
    team = next(c for c in changes if c.plan_name == "Team")
    assert team.change_type == ChangeType.UNCHANGED
    assert not is_notable(team)


def test_a_feature_removal_is_notable_even_at_the_same_price(market):
    """Losing a feature at the same price is a downgrade, and it
    matters even though the number did not move."""
    current = [
        _point("Team", 199, features=frozenset({"sso", "api_access"})),
        market[1],
        market[2],
    ]
    changes = detect_changes(market, current)
    team = next(c for c in changes if c.plan_name == "Team")
    assert is_notable(team)


def test_new_and_removed_plans_are_notable(market):
    current = list(market) + [_point("Pro", 179, competitor="Loopware")]
    changes = detect_changes(market, current)
    pro = next(c for c in changes if c.plan_name == "Pro")
    assert is_notable(pro)
