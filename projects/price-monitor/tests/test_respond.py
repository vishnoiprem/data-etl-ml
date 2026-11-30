"""Tests for the recommendations."""

from __future__ import annotations

from price_monitor import (
    ACTION_IGNORE,
    ACTION_OPPORTUNITY,
    ChangeType,
    OurPlan,
    PricePoint,
    Segment,
    analyse,
    detect_changes,
    recommend,
)
from price_monitor.model import Severity


def _plan(price: float, competitor: str, **kwargs) -> PricePoint:
    return PricePoint(
        competitor=competitor,
        plan_name=kwargs.pop("plan_name", "Team"),
        segment=kwargs.pop("segment", Segment.MID_MARKET),
        price=price,
        **kwargs,
    )


def test_a_competitor_price_cut_is_a_threat(our_plans, market):
    current = [p if p.plan_name != "Team" else _plan(149, "Dataflow") for p in market]
    changes = detect_changes(market, current)
    position = analyse(our_plans, current)
    plan = recommend(changes, position, {}, monthly_revenue=100_000, win_rate=0.3)
    assert len(plan.threats) == 1
    assert plan.threats[0].severity in {Severity.HIGH, Severity.CRITICAL}


def test_a_competitor_price_rise_is_an_opportunity_not_a_threat(our_plans, market):
    current = [p if p.plan_name != "Team" else _plan(299, "Dataflow") for p in market]
    changes = detect_changes(market, current)
    position = analyse(our_plans, current)
    plan = recommend(changes, position, {})
    assert len(plan.opportunities) == 1
    assert not plan.threats


def test_a_cut_is_ignored_when_we_are_already_cheapest(market):
    """Their cut does not cost us anything on price if we are already
    at the bottom."""
    our = [OurPlan(plan_name="Cheap", segment=Segment.MID_MARKET, price=10)]
    current = [_plan(99, "Dataflow"), market[1], market[2]]
    previous = [_plan(149, "Dataflow"), market[1], market[2]]
    changes = detect_changes(previous, current)
    position = analyse(our, current)
    plan = recommend(changes, position, {})
    assert any(r.action == ACTION_IGNORE for r in plan.recommendations)
    assert not plan.threats


def test_a_downgrade_is_not_treated_as_a_price_cut(our_plans, market):
    """Removing a feature at the same price is a downgrade."""
    previous = [
        _plan(199, "Dataflow", features=frozenset({"sso", "api", "support"})),
        market[1],
        market[2],
    ]
    current = [
        _plan(149, "Dataflow", features=frozenset({"sso"})),
        market[1],
        market[2],
    ]
    changes = detect_changes(previous, current)
    position = analyse(our_plans, current)
    plan = recommend(changes, position, {})
    team = next(r for r in plan.recommendations if r.plan_name == "Team")
    assert "downgrade" in team.reason


def test_a_new_plan_is_a_threat(our_plans, market):
    current = list(market) + [_plan(179, "Loopware", plan_name="Pro")]
    changes = detect_changes(market, current)
    position = analyse(our_plans, current)
    plan = recommend(changes, position, {})
    assert any(r.plan_name == "Pro" for r in plan.threats)


def test_revenue_at_risk_is_not_double_counted(our_plans, market):
    """The size of the cut must not be applied on top of a gap that
    already reflects it."""
    current = [p if p.plan_name != "Team" else _plan(149, "Dataflow") for p in market]
    changes = detect_changes(market, current)
    position = analyse(our_plans, current)
    plan = recommend(
        changes, position, {}, monthly_revenue=100_000, win_rate=0.3, our_share_of_market=1.0
    )
    threat = plan.threats[0]
    # Their cut moved the cheapest price from 199 to 149, so the gap
    # is now 249 - 149 = 100. The risk uses the gap that exists
    # *after* their cut, because that is the position we are actually
    # in -- and the size of the cut is not applied on top of it.
    expected = (100_000 / 2) * 0.3 * (100 / 149)
    assert threat.revenue_at_risk == expected


def test_a_tiny_competitor_does_not_get_critical_severity(our_plans, market):
    current = [p if p.plan_name != "Team" else _plan(99, "Dataflow") for p in market]
    changes = detect_changes(market, current)
    position = analyse(our_plans, current)
    plan = recommend(changes, position, {}, our_share_of_market=0.05)
    assert plan.threats[0].severity != Severity.CRITICAL


def test_unchanged_prices_produce_no_recommendation(our_plans, market):
    changes = detect_changes(market, list(market))
    position = analyse(our_plans, market)
    plan = recommend(changes, position, {})
    assert not plan.threats
    assert not plan.opportunities


def test_recommendations_are_sorted_by_severity(our_plans, market):
    current = [
        _plan(99, "Dataflow"),
        _plan(299, "Metrik", plan_name="Business"),
        market[2],
    ]
    changes = detect_changes(market, current)
    position = analyse(our_plans, current)
    plan = recommend(changes, position, {})
    severities = [r.severity for r in plan.recommendations]
    order = [Severity.CRITICAL, Severity.HIGH, Severity.MEDIUM, Severity.LOW, Severity.INFO]
    assert severities == sorted(severities, key=order.index)
