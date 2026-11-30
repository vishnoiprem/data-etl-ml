"""Tests for the market position analysis."""

from __future__ import annotations

import pytest

from price_monitor import OurPlan, PricePoint, Segment, analyse, revenue_at_risk


def test_we_are_compared_with_the_cheapest_competitor(our_plans, market):
    position = analyse(our_plans, market)
    mid = next(p for p in position.positions if p.segment == Segment.MID_MARKET)
    assert mid.cheapest_competitor == "Dataflow"
    assert mid.cheapest_price == 199


def test_the_price_gap_is_calculated(our_plans, market):
    position = analyse(our_plans, market)
    mid = next(p for p in position.positions if p.segment == Segment.MID_MARKET)
    assert mid.price_gap == 249 - 199
    assert mid.pct_above_cheapest == pytest.approx(50 / 199)


def test_the_median_competitor_price_is_the_middle(our_plans, market):
    position = analyse(our_plans, market)
    mid = next(p for p in position.positions if p.segment == Segment.MID_MARKET)
    assert mid.median_competitor_price == 249


def test_segments_where_we_are_dearer_are_listed(our_plans, market):
    position = analyse(our_plans, market)
    assert Segment.MID_MARKET in position.segments_we_lose


def test_a_segment_we_lead_is_listed(market):
    our = [
        OurPlan(
            plan_name="Cheap",
            segment=Segment.SMB,
            price=19,
            features=frozenset({"api_access"}),
        )
    ]
    position = analyse(our, market)
    assert Segment.SMB in position.segments_we_lead


def test_a_segment_with_no_competitors_is_skipped(our_plans):
    position = analyse(our_plans, [])
    assert position.positions == []


def test_the_price_index_is_one_when_we_match_the_market(our_plans, market):
    """A market with one competitor at our price should index at 1."""
    our = [OurPlan(plan_name="Match", segment=Segment.MID_MARKET, price=199)]
    market_two = [
        PricePoint(
            competitor="A",
            plan_name="One",
            segment=Segment.MID_MARKET,
            price=199,
        )
    ]
    position = analyse(our, market_two)
    assert position.our_price_index == pytest.approx(1.0)


def test_a_plan_with_no_features_is_excluded_from_the_feature_comparison(our_plans, market):
    """A plan with no feature list would look infinitely expensive per
    feature, which is the wrong direction to be wrong in."""
    our = [OurPlan(plan_name="NoFeatures", segment=Segment.MID_MARKET, price=100)]
    position = analyse(our, market)
    mid = next(p for p in position.positions if p.segment == Segment.MID_MARKET)
    assert mid.price_per_feature == 0.0


def test_revenue_at_risk_is_zero_when_we_are_cheapest(market):
    our = [OurPlan(plan_name="Cheap", segment=Segment.MID_MARKET, price=10)]
    position = analyse(our, market)
    assert revenue_at_risk(position, 100_000, 0.3) == 0.0


def test_revenue_at_risk_scales_with_the_gap(our_plans, market):
    position = analyse(our_plans, market)
    risk = revenue_at_risk(position, 100_000, 0.3)
    assert risk > 0
    assert risk < 100_000


def test_revenue_at_risk_is_zero_without_a_win_rate(our_plans, market):
    position = analyse(our_plans, market)
    assert revenue_at_risk(position, 100_000, 0.0) == 0.0
