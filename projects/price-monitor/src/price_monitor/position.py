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
        pct_above_cheapest: The gap as a fraction of *their* price --
            how much dearer we are. This is a **price ratio**, not a
            share of revenue and not a probability of losing a deal.
            It says how much more we charge; it does not say how much
            business we stand to lose. Multiplying revenue by it is
            the mistake this number is easiest to make.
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


def _check_share(name: str, value: float) -> float:
    """A share of the book, which has to be a share.

    These come in from outside, and a share above 1 or below 0 is
    not a share of anything -- it is a mistake in the caller's
    numbers. Clamping it would hide the mistake and produce a
    plausible-looking figure that came from nowhere, so it is
    refused instead.
    """
    if value < 0.0 or value > 1.0:
        raise ValueError(f"{name} must be between 0 and 1, got {value}")
    return value


def _flip_probability(entry: SegmentPosition) -> float:
    """How likely the price gap is to flip a deal, from 0 to 1.

    This is the one place the size of the gap belongs, and it is a
    **probability**, not a share of revenue.

    The gap is expressed as a fraction of *our* price, because that
    is the number that says how much of the deal we would give up. A
    gap equal to our whole price -- we charge $249 and the cheapest
    is free -- is a certain loss, so the probability is 1. A gap of a
    few dollars is a rounding error against a $249 price, so the
    probability is nearly zero.

    The tempting mistake is to use `pct_above_cheapest` here, which
    is the gap as a fraction of *their* price. That number says how
    much dearer we are; it does not say how much of a deal we lose.
    A competitor who cuts from $199 to $149 changes the gap by 25%
    and changes the risk by nothing at all if we were already $100
    above them either way.

    It needs no cap. The gap is `our_price - cheapest_price`, and a
    price cannot be negative, so the gap is never larger than our
    price and the fraction is never above 1. A cap here would be a
    second line of defence against a case that cannot happen, and a
    line of defence that silently repairs bad input is worse than no
    line of defence at all.
    """
    if entry.our_price <= 0 or entry.price_gap <= 0:
        return 0.0
    return entry.price_gap / entry.our_price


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

    Three things multiply together, and they are three different
    kinds of quantity:

    - ``segment_revenue`` -- what we earn in this segment now.
    - ``win_rate * share_lost_to_cheaper`` -- the share of the book
      whose deals we lose to a cheaper competitor. These are the
      deals that could flip.
    - the **flip probability** -- how likely the gap is to flip one
      of them, from :func:`_flip_probability`.

    The revenue that flips is the whole of it. If we lose the
    customer we do not earn their $249 a month; we earn nothing.
    The price gap says how *likely* that is. It is not a share of
    revenue that disappears.

    The result cannot exceed ``segment_revenue``: the win rate and
    the share lost are both shares, and the flip probability is a
    probability, so their product is a share of the book and the
    revenue at risk is that share of the revenue.
    """
    if entry.price_gap <= 0 or segment_revenue <= 0:
        return 0.0
    _check_share("win_rate", win_rate)
    _check_share("share_lost_to_cheaper", share_lost_to_cheaper)
    lost_share = win_rate * share_lost_to_cheaper * _flip_probability(entry)
    return segment_revenue * lost_share


def revenue_at_risk(
    position: MarketPosition,
    revenue_by_segment: dict[Segment, float],
    win_rate: float,
    share_lost_to_cheaper: float = 1.0,
) -> float:
    """How much revenue is at risk from the price gap, across the book.

    The assumptions are explicit because the number is only as good
    as they are:

    - ``revenue_by_segment`` -- what we earn in each segment now.
    - ``win_rate`` -- what share of the deals we enter we win.
    - ``share_lost_to_cheaper`` -- what share of the deals we lose
      we lose to a cheaper competitor rather than for another
      reason. A lot of deals are lost to a competitor that is not
      the cheapest, so this is rarely 1.0 in reality.

    Only the revenue in segments where we are *more expensive* than
    the cheapest competitor is at risk. Being cheaper than everyone
    costs nothing.

    **Why the revenue is given per segment and not as a total.**

    This function used to take the whole book's revenue and split it
    across the segments itself. It split it in proportion to our
    *unit prices*, which is a number that says nothing about how much
    revenue a segment brings: a plan that costs $1,000 a month was
    given ten times the weight of one that costs $100.

    The error that produced was not small. Two segments with equal
    revenue at $1,000 and $100 a month came out at $27,272 where the
    truth was $60,000 -- 55% under. A segment we are cheaper in,
    sitting next to one we are dearer in, came out at $100,000 where
    the truth was $50,000, because the whole of the second segment's
    revenue was carried on the first segment's gap.

    No substitute weight fixes it, because the problem is not the
    weight. Without knowing how the book's revenue divides across
    the segments, there is no way to know which segment's gap
    matters. Splitting the total evenly was measured as well, and it
    is off by 279% in the case that matters most: the segment that
    carries the book has a small gap, and the segment with the large
    gap carries almost none. The truth is $14,500 and every
    total-only method says $55,000, which would send the pricing team
    to fix the wrong thing.

    So the revenue is asked for, per segment, and each segment's
    exposure is worked out on its own revenue. The segments are then
    added together. Averaging the gaps first and applying the result
    to the whole book would let a segment with a large gap and a
    small book be diluted by a segment with a small gap and a large
    one.

    A segment that is not in the map contributes nothing. We do not
    sell into it, so a price gap in it cannot cost us anything.
    """
    _check_share("win_rate", win_rate)
    _check_share("share_lost_to_cheaper", share_lost_to_cheaper)

    return sum(
        segment_revenue_at_risk(
            entry,
            revenue_by_segment.get(entry.segment, 0.0),
            win_rate,
            share_lost_to_cheaper=share_lost_to_cheaper,
        )
        for entry in position.positions
    )
