"""Tests for the market position analysis."""

from __future__ import annotations

import pytest

from price_monitor import (
    OurPlan,
    PricePoint,
    Segment,
    analyse,
    revenue_at_risk,
    segment_revenue_at_risk,
)

# What we earn in each segment, per month.
#
# The revenue is per segment and not a total for the book, because
# the book cannot be split without guessing, and the guess is wrong
# by up to 279%.
REVENUE = {
    Segment.MID_MARKET: 80_000.0,
    Segment.SMB: 20_000.0,
}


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
    revenue = {Segment.MID_MARKET: 100_000.0}
    assert revenue_at_risk(position, revenue, 0.3) == 0.0


def test_revenue_at_risk_scales_with_the_gap(our_plans, market):
    position = analyse(our_plans, market)
    risk = revenue_at_risk(position, REVENUE, 0.3)
    assert risk > 0
    assert risk < sum(REVENUE.values())


def test_revenue_at_risk_scales_with_the_revenue(our_plans, market):
    """Twice the revenue is twice the risk. If it is not, something
    else is going on."""
    position = analyse(our_plans, market)
    one = revenue_at_risk(position, REVENUE, 0.3)
    doubled = {segment: amount * 2 for segment, amount in REVENUE.items()}
    two = revenue_at_risk(position, doubled, 0.3)
    assert two == pytest.approx(2 * one)


def test_revenue_at_risk_scales_with_the_win_rate(our_plans, market):
    """A higher win rate means more of the book is exposed."""
    position = analyse(our_plans, market)
    low = revenue_at_risk(position, REVENUE, 0.2)
    high = revenue_at_risk(position, REVENUE, 0.4)
    assert high == pytest.approx(2 * low)


def test_revenue_at_risk_is_zero_without_a_win_rate(our_plans, market):
    position = analyse(our_plans, market)
    assert revenue_at_risk(position, REVENUE, 0.0) == 0.0


def test_the_gap_is_a_flip_probability_and_not_a_share_of_revenue(our_plans, market):
    """The gap is how much dearer we are. It is not how much of our
    revenue disappears.

    We are $50 above the cheapest in mid_market on a $249 price, so
    the gap is 50/249 of what we charge -- about 20% of the price of
    the deal. The revenue that could flip is the whole deal, and the
    gap says how likely it is to flip. Multiplying the revenue by the
    gap instead would answer a question nobody asked.
    """
    position = analyse(our_plans, market)
    entry = next(p for p in position.positions if p.segment == Segment.MID_MARKET)
    assert entry.price_gap == 50
    assert entry.our_price == 249

    risk = revenue_at_risk(position, REVENUE, 1.0)
    # Not the price ratio (50/199), and not the gap over our price
    # either -- the gap enters as a probability, the revenue is
    # multiplied by the share of the book that could flip.
    assert risk != pytest.approx(100_000 * (50 / 199))
    assert risk != pytest.approx(100_000 * (50 / 249))


def test_a_gap_equal_to_our_price_is_a_certain_loss(our_plans, market):
    """A competitor who is free where we charge $249 flips every deal
    they can. The gap is $249 on a $249 price, so the probability is
    1 with no cap needed -- a price cannot be negative, so the gap
    can never be larger than our own price."""
    our = [OurPlan(plan_name="Growth", segment=Segment.MID_MARKET, price=249)]
    free_market = [
        PricePoint(competitor="Free", plan_name="Zero", segment=Segment.MID_MARKET, price=0)
    ]
    position = analyse(our, free_market)
    risk = revenue_at_risk(position, {Segment.MID_MARKET: 100_000.0}, 1.0)
    assert risk == pytest.approx(100_000)


def test_a_win_rate_above_one_is_refused(our_plans, market):
    """A win rate of 2.0 is not a win rate. It is a mistake in the
    numbers, and clamping it would produce a plausible figure that
    came from nowhere."""
    position = analyse(our_plans, market)
    with pytest.raises(ValueError):
        revenue_at_risk(position, REVENUE, 2.0)


def test_a_negative_win_rate_is_refused(our_plans, market):
    position = analyse(our_plans, market)
    with pytest.raises(ValueError):
        revenue_at_risk(position, REVENUE, -0.1)


def test_a_share_lost_above_one_is_refused(our_plans, market):
    position = analyse(our_plans, market)
    with pytest.raises(ValueError):
        revenue_at_risk(position, REVENUE, 0.3, share_lost_to_cheaper=1.5)


def test_the_share_lost_to_a_cheaper_competitor_scales_the_risk(our_plans, market):
    """The share of the deals we lose that go to a cheaper competitor
    is one of the three things the risk is made of. A competitor who
    takes every deal we lose is the worst case; one who takes none of
    them costs us nothing."""
    position = analyse(our_plans, market)
    all_of_them = revenue_at_risk(position, REVENUE, 0.3, share_lost_to_cheaper=1.0)
    half_of_them = revenue_at_risk(position, REVENUE, 0.3, share_lost_to_cheaper=0.5)
    none_of_them = revenue_at_risk(position, REVENUE, 0.3, share_lost_to_cheaper=0.0)
    assert half_of_them == pytest.approx(all_of_them / 2)
    assert none_of_them == 0.0


def test_the_segment_risk_also_scales_with_the_share_lost(our_plans, market):
    """The per-segment version is a different function from the
    whole-book one, and it has to carry the same three factors. A
    revert that drops the share lost only from this one would leave
    the whole-book figure right and the segment figure wrong, and the
    recommendations use the segment figure.
    """
    position = analyse(our_plans, market)
    entry = next(p for p in position.positions if p.segment == Segment.MID_MARKET)

    all_of_them = segment_revenue_at_risk(entry, 50_000, 0.3, share_lost_to_cheaper=1.0)
    half_of_them = segment_revenue_at_risk(entry, 50_000, 0.3, share_lost_to_cheaper=0.5)
    none_of_them = segment_revenue_at_risk(entry, 50_000, 0.3, share_lost_to_cheaper=0.0)

    assert half_of_them == pytest.approx(all_of_them / 2)
    assert none_of_them == 0.0
    # And the share is one of the three factors: dropping it leaves
    # the win rate and the flip probability untouched.
    assert all_of_them == pytest.approx(
        50_000 * 0.3 * 1.0 * (entry.price_gap / entry.our_price)
    )


def test_the_segments_where_we_are_cheapest_cost_nothing():
    """Being the cheapest in a segment is not a risk.

    The fixture has to have a segment where we are dearest *and* one
    where we are cheapest, or the test cannot tell a risk that
    ignores the cheap segments from one that does not. Without the
    filter, the segment where we are cheapest would contribute a
    negative gap and pull the risk down.
    """
    our = [
        OurPlan(plan_name="Growth", segment=Segment.MID_MARKET, price=249),
        OurPlan(plan_name="Cheap", segment=Segment.SMB, price=19),
    ]
    market = [
        PricePoint(competitor="A", plan_name="T", segment=Segment.MID_MARKET, price=149),
        PricePoint(competitor="B", plan_name="S", segment=Segment.SMB, price=39),
    ]
    position = analyse(our, market)
    revenue = {Segment.MID_MARKET: 100_000.0, Segment.SMB: 100_000.0}

    risk = revenue_at_risk(position, revenue, 1.0)

    # Only mid_market counts: a $100 gap on a $249 price.
    assert risk == pytest.approx(100_000 * (100 / 249))
    # The smb segment, where we are $20 *cheaper*, must not subtract.
    assert risk != pytest.approx(100_000 * ((100 / 249) + (-20 / 19)) / 2)


def test_the_risk_cannot_exceed_the_revenue_because_the_inputs_are_shares(
    our_plans, market
):
    """The cap is not needed, because every input is a share and a
    product of shares is a share."""
    position = analyse(our_plans, market)
    total = sum(REVENUE.values())
    for win_rate in (0.0, 0.1, 0.5, 1.0):
        risk = revenue_at_risk(position, REVENUE, win_rate)
        assert risk <= total


def test_the_risk_is_weighted_by_the_revenue_each_segment_brings():
    """A big gap in a small segment must not be averaged away by a
    small gap in a big one.

    Two segments: mid_market at $249 with a $149 cheapest (a $100
    gap, and most of the book) and smb at $49 with a $39 cheapest (a
    $10 gap, and a small part of it). Each segment's exposure is
    worked out on its own revenue, and the two are added together.
    """
    our = [
        OurPlan(plan_name="Growth", segment=Segment.MID_MARKET, price=249),
        OurPlan(plan_name="Starter", segment=Segment.SMB, price=49),
    ]
    market = [
        PricePoint(competitor="A", plan_name="T", segment=Segment.MID_MARKET, price=149),
        PricePoint(competitor="B", plan_name="S", segment=Segment.SMB, price=39),
    ]
    position = analyse(our, market)
    revenue = {Segment.MID_MARKET: 80_000.0, Segment.SMB: 20_000.0}

    risk = revenue_at_risk(position, revenue, 1.0)

    # Worked out by hand, on each segment's own revenue:
    #   mid_market: 80,000 of revenue, gap 100/249
    #   smb:        20,000 of revenue, gap 10/49
    expected = (
        80_000 * (100 / 249) + 20_000 * (10 / 49)
    )
    assert risk == pytest.approx(expected)

    # Averaging the gaps first gives a different, smaller number --
    # which is the mistake the weighting exists to avoid.
    averaged = (
        ((100 / 249) + (10 / 49)) / 2
    ) * 100_000
    assert risk != pytest.approx(averaged)


def test_the_whole_book_is_the_sum_of_the_segments():
    """The whole-book figure is the segments added up, each on its
    own revenue.

    This is the test that makes the misallocation unfixable without
    being noticed. Any weighting that is not the revenue weighting
    breaks the equality, whether it is weighted by unit price,
    divided evenly, or computed some other way.
    """
    our = [
        OurPlan(plan_name="Growth", segment=Segment.MID_MARKET, price=249),
        OurPlan(plan_name="Starter", segment=Segment.SMB, price=49),
    ]
    market = [
        PricePoint(competitor="A", plan_name="T", segment=Segment.MID_MARKET, price=149),
        PricePoint(competitor="B", plan_name="S", segment=Segment.SMB, price=39),
    ]
    position = analyse(our, market)
    revenue = {Segment.MID_MARKET: 80_000.0, Segment.SMB: 20_000.0}

    expected = sum(
        segment_revenue_at_risk(entry, revenue[entry.segment], 0.3)
        for entry in position.positions
    )
    assert revenue_at_risk(position, revenue, 0.3) == pytest.approx(expected)


def test_a_segment_is_weighted_by_its_revenue_and_not_its_price():
    """Two segments with the same revenue and different prices.

    The old code split the book's revenue in proportion to our unit
    prices, so the $1,000 plan got ten times the weight of the $100
    one. The two segments earn the same, so they carry the same
    exposure, and the figure comes out at $60,000 rather than the
    $27,272 the price weighting produced.
    """
    our = [
        OurPlan(plan_name="Big", segment=Segment.MID_MARKET, price=1_000),
        OurPlan(plan_name="Small", segment=Segment.SMB, price=100),
    ]
    market = [
        PricePoint(competitor="A", plan_name="T", segment=Segment.MID_MARKET, price=900),
        PricePoint(competitor="B", plan_name="S", segment=Segment.SMB, price=50),
    ]
    position = analyse(our, market)
    revenue = {Segment.MID_MARKET: 100_000.0, Segment.SMB: 100_000.0}

    risk = revenue_at_risk(position, revenue, 1.0)

    # mid_market: 100,000 of revenue, gap 100/1,000
    # smb:        100,000 of revenue, gap 50/100
    expected = 100_000 * (100 / 1_000) + 100_000 * (50 / 100)
    assert risk == pytest.approx(expected)
    assert risk == pytest.approx(60_000)

    # What the price weighting gave: the same book split ten to one
    # by unit price.
    assert risk != pytest.approx(27_272.727272727274)


def test_the_segment_that_carries_the_book_decides_the_figure():
    """The segment with the large gap and no revenue is not the threat.

    The book is almost all in the segment with the small gap, and the
    segment with the large gap carries almost none. The figure has to
    follow the revenue, or the pricing team is sent to fix the wrong
    thing.
    """
    our = [
        OurPlan(plan_name="Big", segment=Segment.MID_MARKET, price=100),
        OurPlan(plan_name="Small", segment=Segment.SMB, price=100),
    ]
    market = [
        PricePoint(competitor="A", plan_name="T", segment=Segment.MID_MARKET, price=95),
        PricePoint(competitor="B", plan_name="S", segment=Segment.SMB, price=20),
    ]
    position = analyse(our, market)
    revenue = {Segment.MID_MARKET: 190_000.0, Segment.SMB: 10_000.0}

    risk = revenue_at_risk(position, revenue, 1.0)

    # mid_market: 190,000 of revenue, gap 5/100
    # smb:        10,000 of revenue, gap 80/100
    expected = 190_000 * (5 / 100) + 10_000 * (80 / 100)
    assert risk == pytest.approx(expected)
    assert risk == pytest.approx(17_500)


def test_a_segment_with_no_revenue_is_not_at_risk():
    """We do not sell into it, so a price gap there cannot cost us
    anything."""
    our = [OurPlan(plan_name="Growth", segment=Segment.MID_MARKET, price=249)]
    market = [
        PricePoint(competitor="A", plan_name="T", segment=Segment.MID_MARKET, price=149)
    ]
    position = analyse(our, market)

    assert revenue_at_risk(position, {}, 1.0) == 0.0
    assert revenue_at_risk(position, {Segment.SMB: 500_000.0}, 1.0) == 0.0


def test_the_figure_covers_only_the_segments_it_carries():
    """The whole book is the segments added up, so a figure that comes
    from one segment is not the whole book. The report says which
    ones, so the reader can tell."""
    our = [
        OurPlan(plan_name="Growth", segment=Segment.MID_MARKET, price=249),
        OurPlan(plan_name="Starter", segment=Segment.SMB, price=49),
    ]
    market = [
        PricePoint(competitor="A", plan_name="T", segment=Segment.MID_MARKET, price=149),
        PricePoint(competitor="B", plan_name="S", segment=Segment.SMB, price=39),
    ]
    position = analyse(our, market)
    revenue = {Segment.MID_MARKET: 80_000.0}

    risk = revenue_at_risk(position, revenue, 1.0)
    assert risk == pytest.approx(80_000 * (100 / 249))
