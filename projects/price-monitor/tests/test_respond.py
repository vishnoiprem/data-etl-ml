"""Tests for the recommendations."""

from __future__ import annotations

import pytest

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
    revenue_at_risk,
)
from price_monitor.model import Severity

# What we earn in the mid_market segment, per month.
#
# The revenue is per segment and not a total for the book, because
# the book cannot be split without guessing, and the guess is wrong
# by up to 279%.
MID_MARKET_REVENUE = {Segment.MID_MARKET: 100_000.0}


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
    plan = recommend(changes, position, {}, revenue_by_segment=MID_MARKET_REVENUE, win_rate=0.3)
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
        changes,
        position,
        {},
        revenue_by_segment=MID_MARKET_REVENUE,
        win_rate=0.3,
        our_share_of_market=1.0,
    )
    threat = plan.threats[0]
    # Their cut moved the cheapest price from 199 to 149, so the gap
    # is now 249 - 149 = 100. The risk uses the gap that exists
    # *after* their cut, because that is the position we are actually
    # in -- and the size of the cut is not applied on top of it.
    #
    # The gap enters as a **flip probability**: 100 of our $249 price,
    # so 100/249. It is not a share of revenue, and it is not measured
    # against their price -- "we are 67% dearer" is a statement about
    # the price, not about how much business we stand to lose.
    #
    # The revenue is the mid-market segment's own revenue, all
    # $100,000 of it. The old code divided the book's revenue evenly
    # between the segments and gave this one half of it, which is the
    # guessing the fix removed.
    expected = 100_000 * 0.3 * (100 / 249)
    assert threat.revenue_at_risk == expected


def test_a_gap_against_their_price_is_not_the_risk(our_plans, market):
    """The gap is a price ratio, and it is not a share of revenue.

    A cohort that is 67% dearer is not a cohort that loses 67% of its
    revenue. This test pins the two apart: the risk is the segment
    revenue times the share of deals that could flip times how likely
    the gap is to flip them.
    """
    current = [p if p.plan_name != "Team" else _plan(149, "Dataflow") for p in market]
    changes = detect_changes(market, current)
    position = analyse(our_plans, current)
    plan = recommend(
        changes,
        position,
        {},
        revenue_by_segment=MID_MARKET_REVENUE,
        win_rate=0.3,
        our_share_of_market=1.0,
    )
    threat = plan.threats[0]
    entry = next(p for p in position.positions if p.segment == Segment.MID_MARKET)

    # 67% dearer is the price ratio.
    assert entry.pct_above_cheapest == pytest.approx(100 / 149)
    # The risk is not 67% of the revenue.
    assert threat.revenue_at_risk != pytest.approx(
        100_000 * 0.3 * entry.pct_above_cheapest
    )
    # It is the flip probability: the gap as a fraction of our price.
    assert threat.revenue_at_risk == pytest.approx(
        100_000 * 0.3 * (entry.price_gap / entry.our_price)
    )


def test_the_risk_never_exceeds_the_revenue(our_plans, market):
    """A risk larger than the revenue would be a different claim.

    Every input is a share, so the result is a share of the revenue
    and cannot exceed it. A win rate above one is refused rather than
    clamped, because clamping it would produce a plausible figure
    that came from nowhere.
    """
    position = analyse(our_plans, market)
    for win_rate in (0.0, 0.1, 0.5, 1.0):
        risk = revenue_at_risk(position, MID_MARKET_REVENUE, win_rate)
        assert 0.0 <= risk <= 100_000
    with pytest.raises(ValueError):
        revenue_at_risk(position, MID_MARKET_REVENUE, 5.0)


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
    """The most urgent recommendation comes first.

    The fixture has to put the changes in an order that is *not*
    already sorted, or the test cannot tell a sorted list from an
    unsorted one. A plan that has been *removed* is detected first,
    because the detection loop goes over the previous snapshot
    before the current one, and a removal is low severity. A price
    cut that we are exposed to is critical, and is detected after.
    Unsorted that is [low, critical]; sorted it is [critical, low].
    """
    previous = [
        PricePoint(
            competitor="Metrik",
            plan_name="Business",
            segment=Segment.MID_MARKET,
            price=299,
            features=frozenset({"sso", "api_access"}),
        ),
        market[0],
        market[2],
    ]
    current = [
        PricePoint(
            competitor="Dataflow",
            plan_name="Team",
            segment=Segment.MID_MARKET,
            price=99,
            features=frozenset({"sso", "api_access", "email_support"}),
        ),
        market[2],
    ]
    changes = detect_changes(previous, current)
    # The removal is seen first, so before sorting the list starts
    # with the low-severity one.
    assert changes[0].change_type == ChangeType.REMOVED

    position = analyse(our_plans, current)
    plan = recommend(changes, position, {})
    severities = [r.severity for r in plan.recommendations]
    order = [Severity.CRITICAL, Severity.HIGH, Severity.MEDIUM, Severity.LOW, Severity.INFO]
    assert severities == sorted(severities, key=order.index)
    # And the critical one really did come to the front.
    assert severities[0] is Severity.CRITICAL


def test_the_threats_at_the_same_severity_are_ordered_by_the_money(our_plans, market):
    """Two critical threats: the bigger one comes first."""
    current = [
        _plan(149, "Dataflow"),
        _plan(199, "Metrik", plan_name="Business"),
        market[2],
    ]
    changes = detect_changes(market, current)
    position = analyse(our_plans, current)
    plan = recommend(
        changes,
        position,
        {},
        revenue_by_segment=MID_MARKET_REVENUE,
        win_rate=0.3,
        our_share_of_market=1.0,
    )
    risks = [r.revenue_at_risk for r in plan.threats]
    assert risks == sorted(risks, reverse=True)


def test_the_total_revenue_at_risk_is_the_sum_of_the_threats(our_plans, market):
    """The headline number has to be the threats added up. A total
    that is not the sum of its parts is a number from nowhere."""
    current = [p if p.plan_name != "Team" else _plan(149, "Dataflow") for p in market]
    changes = detect_changes(market, current)
    position = analyse(our_plans, current)
    plan = recommend(
        changes,
        position,
        {},
        revenue_by_segment=MID_MARKET_REVENUE,
        win_rate=0.3,
        our_share_of_market=1.0,
    )
    assert plan.total_revenue_at_risk == pytest.approx(
        sum(r.revenue_at_risk for r in plan.threats)
    )
    assert plan.total_revenue_at_risk > 0


def test_the_opportunities_are_not_counted_as_threats(our_plans, market):
    """A competitor raising their price is good news and must not
    add to the revenue at risk."""
    raised = [
        p if p.plan_name != "Team" else _plan(399, "Dataflow") for p in market
    ]
    changes = detect_changes(market, raised)
    position = analyse(our_plans, raised)
    plan = recommend(
        changes,
        position,
        {},
        revenue_by_segment=MID_MARKET_REVENUE,
        win_rate=0.3,
        our_share_of_market=1.0,
    )
    assert plan.total_revenue_at_risk == 0.0
    assert plan.opportunities


def test_a_share_of_the_market_above_one_is_refused(our_plans, market):
    """Our share of the market is a share. A share of 120% is a
    mistake in the numbers, and clamping it would produce a plausible
    figure that came from nowhere."""
    changes = detect_changes(market, market)
    position = analyse(our_plans, market)
    with pytest.raises(ValueError):
        recommend(changes, position, {}, our_share_of_market=1.2)


def test_a_negative_share_of_the_market_is_refused(our_plans, market):
    changes = detect_changes(market, market)
    position = analyse(our_plans, market)
    with pytest.raises(ValueError):
        recommend(changes, position, {}, our_share_of_market=-0.2)


def test_a_win_rate_above_one_is_refused_by_the_recommendations(our_plans, market):
    changes = detect_changes(market, market)
    position = analyse(our_plans, market)
    with pytest.raises(ValueError):
        recommend(changes, position, {}, win_rate=1.5)


class TestTheRevenueEachSegmentBrings:
    """The recommendations use each segment's own revenue.

    The old code divided the book's revenue evenly between the
    segments. That assumes every segment is worth the same, and it
    is off by 279% in the case where the segment carrying the book
    has a small price gap and the segment with the large gap carries
    almost none.
    """

    def test_the_threat_uses_its_own_segments_revenue(self, our_plans, market):
        current = [p if p.plan_name != "Team" else _plan(149, "Dataflow") for p in market]
        changes = detect_changes(market, current)
        position = analyse(our_plans, current)
        plan = recommend(
            changes,
            position,
            {},
            revenue_by_segment={Segment.MID_MARKET: 100_000.0},
            win_rate=0.3,
            our_share_of_market=1.0,
        )
        threat = plan.threats[0]
        entry = next(p for p in position.positions if p.segment == Segment.MID_MARKET)
        assert threat.revenue_at_risk == pytest.approx(
            100_000 * 0.3 * (entry.price_gap / entry.our_price)
        )

    def test_a_segment_with_no_revenue_has_no_risk(self, our_plans, market):
        """We do not sell into it, so a price gap there cannot cost us
        anything."""
        current = [p if p.plan_name != "Team" else _plan(149, "Dataflow") for p in market]
        changes = detect_changes(market, current)
        position = analyse(our_plans, current)
        plan = recommend(
            changes,
            position,
            {},
            revenue_by_segment={Segment.SMB: 100_000.0},
            win_rate=0.3,
            our_share_of_market=1.0,
        )
        threat = plan.threats[0]
        assert threat.revenue_at_risk == 0.0
        assert plan.total_revenue_at_risk == 0.0

    def test_the_revenue_is_not_divided_evenly_between_the_segments(
        self, our_plans, market
    ):
        """Two segments, two different gaps, and revenue that does not
        divide evenly.

        The old code took $100,000 and gave $50,000 to each segment.
        The segments earn $180,000 and $20,000, and the big gap is in
        the small one, so the even split says a different number from
        the truth.

        Both segments have to have a cut in them, or there is only one
        threat and only one segment's revenue in the total.
        """
        our = [
            OurPlan(plan_name="Growth", segment=Segment.MID_MARKET, price=249),
            OurPlan(plan_name="Starter", segment=Segment.SMB, price=49),
        ]
        current = [
            PricePoint(
                competitor="Dataflow",
                plan_name="Team",
                segment=Segment.MID_MARKET,
                price=149,
                features=frozenset({"sso", "api_access", "email_support"}),
            ),
            PricePoint(
                competitor="Metrik",
                plan_name="Business",
                segment=Segment.MID_MARKET,
                price=299,
            ),
            PricePoint(
                competitor="Dataflow",
                plan_name="Lite",
                segment=Segment.SMB,
                price=29,
            ),
        ]
        previous = [
            PricePoint(
                competitor="Dataflow",
                plan_name="Team",
                segment=Segment.MID_MARKET,
                price=199,
                features=frozenset({"sso", "api_access", "email_support"}),
            ),
            current[1],
            PricePoint(
                competitor="Dataflow",
                plan_name="Lite",
                segment=Segment.SMB,
                price=39,
            ),
        ]
        changes = detect_changes(previous, current)
        position = analyse(our, current)
        plan = recommend(
            changes,
            position,
            {},
            revenue_by_segment={Segment.MID_MARKET: 180_000.0, Segment.SMB: 20_000.0},
            win_rate=0.3,
            our_share_of_market=1.0,
        )
        mid = next(p for p in position.positions if p.segment == Segment.MID_MARKET)
        smb = next(p for p in position.positions if p.segment == Segment.SMB)

        expected = (
            180_000 * 0.3 * (mid.price_gap / mid.our_price)
            + 20_000 * 0.3 * (smb.price_gap / smb.our_price)
        )
        assert plan.total_revenue_at_risk == pytest.approx(expected)

        # What the even split gave: $50,000 a segment.
        even = (
            50_000 * 0.3 * (mid.price_gap / mid.our_price)
            + 50_000 * 0.3 * (smb.price_gap / smb.our_price)
        )
        assert plan.total_revenue_at_risk != pytest.approx(even)
