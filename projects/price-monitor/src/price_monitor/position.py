"""
position.py -- where do our prices sit against the market?

Three questions, and they need different numbers:

1. **Are we more expensive?** The gap to the cheapest competitor in
   each segment.
2. **Is the gap justified?** Price per included feature, so a plan
   that includes three times the seats is not compared on price
   alone.
3. **What does the gap cost us?** If we lost every deal where we
   were more expensive than the cheapest option, how much revenue
   would be at risk? This needs a win rate and a share of the market
   that is worth stating out loud.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .model import OurPlan, PricePoint, Segment


@dataclass
class SegmentPosition:
    """How we sit in one segment.

    Attributes:
        segment: Which segment.
        our_price: What we charge.
        our_plan: Which of our plans.
        cheapest_competitor: Who is cheapest.
        cheapest_price: What they charge.
        median_competitor_price: The middle of the market.
        price_gap: How much more we charge than the cheapest.
        pct_above_cheapest: The gap as a fraction.
        competitor_count: How many competitors are in this segment.
        price_per_feature: What we charge per included feature.
        cheapest_price_per_feature: What the cheapest charges per
            feature.
    """

    segment: Segment
    our_price: float = 0.0
    our_plan: str = ""
    cheapest_competitor: str = ""
    cheapest_price: float = 0.0
    median_competitor_price: float = 0.0
    price_gap: float = 0.0
    pct_above_cheapest: float = 0.0
    competitor_count: int = 0
    price_per_feature: float = 0.0
    cheapest_price_per_feature: float = 0.0


@dataclass
class MarketPosition:
    """The whole picture.

    Attributes:
        positions: One entry per segment we sell into.
        our_price_index: Our average price as a fraction of the
            market's average. Above 1 means we are dearer.
        segments_we_lead: Segments where we are the cheapest.
        segments_we_lose: Segments where we are the dearest.
    """

    positions: list[SegmentPosition] = field(default_factory=list)
    our_price_index: float = 1.0
    segments_we_lead: list[Segment] = field(default_factory=list)
    segments_we_lose: list[Segment] = field(default_factory=list)


def _median(values: list[float]) -> float:
    """The middle value of a list."""
    if not values:
        return 0.0
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def _price_per_feature(price: float, point: PricePoint | OurPlan) -> float:
    """Price per included feature.

    A plan with no features listed cannot be divided. It is treated
    as not comparable and gets a value of zero, so it is excluded
    from the comparison rather than distorting it -- a plan with no
    feature list would otherwise look infinitely expensive per
    feature, which is the wrong direction to be wrong in.
    """
    if not point.features:
        return 0.0
    return price / len(point.features)


def analyse(
    our_plans: list[OurPlan],
    competitor_points: list[PricePoint],
) -> MarketPosition:
    """Compare our prices with the market."""
    position = MarketPosition()

    segments = {p.segment for p in our_plans} | {p.segment for p in competitor_points}

    for segment in sorted(segments, key=lambda s: s.value):
        ours = [p for p in our_plans if p.segment == segment]
        theirs = [p for p in competitor_points if p.segment == segment]
        if not ours or not theirs:
            continue

        our_plan = min(ours, key=lambda p: p.price)
        their_prices = [p.price for p in theirs]
        cheapest = min(theirs, key=lambda p: p.price)

        entry = SegmentPosition(
            segment=segment,
            our_price=our_plan.price,
            our_plan=our_plan.plan_name,
            cheapest_competitor=cheapest.competitor,
            cheapest_price=cheapest.price,
            median_competitor_price=_median(their_prices),
            competitor_count=len(theirs),
            price_gap=our_plan.price - cheapest.price,
            pct_above_cheapest=(
                (our_plan.price - cheapest.price) / cheapest.price if cheapest.price else 0.0
            ),
            price_per_feature=_price_per_feature(our_plan.price, our_plan),
            cheapest_price_per_feature=_price_per_feature(cheapest.price, cheapest),
        )
        position.positions.append(entry)

        if our_plan.price < cheapest.price:
            position.segments_we_lead.append(segment)
        elif our_plan.price > cheapest.price:
            position.segments_we_lose.append(segment)

    # The price index: our price against the market's average price,
    # per segment. Averaging the ratios rather than pooling the
    # prices keeps a tiny segment from swinging the number.
    ratios: list[float] = []
    for entry in position.positions:
        segment_prices = [p.price for p in competitor_points if p.segment == entry.segment]
        if not segment_prices:
            continue
        market_average = sum(segment_prices) / len(segment_prices)
        if market_average > 0:
            ratios.append(entry.our_price / market_average)
    if ratios:
        position.our_price_index = sum(ratios) / len(ratios)

    return position


def segment_revenue_at_risk(
    entry: SegmentPosition,
    segment_revenue: float,
    win_rate: float,
    share_lost_to_cheaper: float = 1.0,
) -> float:
    """How much revenue one segment is at risk from the price gap.

    This is the per-segment version of :func:`revenue_at_risk`, and
    it is the one a recommendation should use. A competitor who cut
    their price in one segment only threatens that segment; running
    the whole-book figure diluted the threat by averaging it with
    segments where nothing happened.
    """
    if entry.price_gap <= 0 or segment_revenue <= 0:
        return 0.0
    lost_share = win_rate * share_lost_to_cheaper * entry.pct_above_cheapest
    return segment_revenue * min(lost_share, 1.0)


def revenue_at_risk(
    position: MarketPosition,
    monthly_revenue: float,
    win_rate: float,
    share_lost_to_cheaper: float = 1.0,
) -> float:
    """How much revenue is at risk from the price gap.

    The assumptions are explicit because the number is only as good
    as they are:

    - ``monthly_revenue`` -- what we earn from this segment now.
    - ``win_rate`` -- what share of the deals we enter we win.
    - ``share_lost_to_cheaper`` -- what share of the deals we lose
      we lose to a cheaper competitor rather than for another
      reason. A lot of deals are lost to a competitor that is not
      the cheapest, so this is rarely 1.0 in reality.

    Only the revenue in segments where we are *more expensive* than
    the cheapest competitor is at risk. Being cheaper than everyone
    costs nothing.
    """
    at_risk = [p for p in position.positions if p.price_gap > 0]
    if not at_risk:
        return 0.0

    total = sum(p.our_price for p in at_risk)
    if total <= 0:
        return 0.0

    # The average gap across the at-risk segments, weighted by how
    # much of our book each one accounts for.
    weighted_gap = sum(
        (p.our_price / total) * p.pct_above_cheapest for p in at_risk
    ) / len(at_risk)

    lost_share = win_rate * share_lost_to_cheaper * weighted_gap
    return monthly_revenue * min(lost_share, 1.0)
