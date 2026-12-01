"""
respond.py -- what to do about a competitor's price move.

A price monitor that only says "they cut their price" is a
notification service. The useful version says what to do, and says
how much it is worth doing.

The recommendations here are deliberately conservative. A price cut
by a competitor who is not in your segment is not a threat. A price
cut by a competitor who is much smaller than you is not a threat. A
price cut on a plan nobody buys is not a threat. And a price *rise*
by a competitor is an opportunity, not a threat, and the two should
never be reported in the same list of things to worry about.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .model import ChangeType, PriceChange, PricePoint, Severity
from .position import MarketPosition, _check_share

#: The actions a monitor can recommend.
ACTION_HOLD = "hold"
ACTION_REVIEW_PRICING = "review_pricing"
ACTION_MATCH = "match"
ACTION_ADD_FEATURE = "add_feature"
ACTION_OPPORTUNITY = "opportunity"
ACTION_IGNORE = "ignore"


@dataclass
class Recommendation:
    """What to do, and why it matters.

    Attributes:
        competitor: Which competitor.
        plan_name: Which plan.
        action: What to do.
        severity: How urgent.
        reason: Why.
        affected_segments: Which of our segments this touches.
        revenue_at_risk: What it could cost.
        confidence: How sure the monitor is.
    """

    competitor: str
    plan_name: str
    action: str
    severity: Severity
    reason: str
    affected_segments: tuple[str, ...] = ()
    revenue_at_risk: float = 0.0
    confidence: float = 1.0


@dataclass
class ResponsePlan:
    """Every recommendation, most urgent first.

    Attributes:
        recommendations: The list.
        total_revenue_at_risk: The sum across all of them.
        opportunities: The recommendations that are good news.
        threats: The recommendations that are bad news.
    """

    recommendations: list[Recommendation] = field(default_factory=list)
    total_revenue_at_risk: float = 0.0
    opportunities: list[Recommendation] = field(default_factory=list)
    threats: list[Recommendation] = field(default_factory=list)


def _severity_for(change: PriceChange) -> Severity:
    """How serious a change is on its own terms."""
    if change.change_type == ChangeType.REMOVED:
        return Severity.LOW
    if change.change_type == ChangeType.NEW:
        return Severity.MEDIUM
    if change.change_type == ChangeType.UNCHANGED:
        return Severity.INFO

    pct = abs(change.pct_change)
    if pct >= 0.25:
        return Severity.CRITICAL
    if pct >= 0.15:
        return Severity.HIGH
    if pct >= 0.05:
        return Severity.MEDIUM
    return Severity.LOW


def recommend(
    changes: list[PriceChange],
    position: MarketPosition,
    our_plans_by_segment: dict,
    revenue_by_segment: dict | None = None,
    win_rate: float = 0.0,
    our_share_of_market: float = 1.0,
) -> ResponsePlan:
    """Turn price changes into recommendations.

    ``our_share_of_market`` matters for the threat assessment. A
    competitor who is 2% of the market cutting their price is a
    footnote. One with 40% of the market is a strategic move.

    ``revenue_by_segment`` is what we earn in each segment, and it is
    how the money on each threat is worked out.

    It is per segment and not a total for the book, because the book
    cannot be split without guessing. This function used to divide the
    total revenue evenly between the segments, which assumes every
    segment is worth the same -- and that is off by 279% in the case
    where the segment carrying the book has a small price gap and the
    segment with the large gap carries almost none.

    A segment that is not in the map has no risk attached to it. We do
    not sell into it, so a price gap in it cannot cost us anything.
    Without the map there is no risk figure at all, which is better
    than a wrong one.

    The share and the win rate are shares, and a share outside zero
    to one is a mistake in the numbers rather than a number to work
    with. They are refused rather than clamped, because a clamped
    mistake produces a plausible figure that came from nowhere.
    """
    _check_share("our_share_of_market", our_share_of_market)
    _check_share("win_rate", win_rate)

    plan = ResponsePlan()
    revenue_by_segment = revenue_by_segment or {}

    for change in changes:
        if change.change_type == ChangeType.UNCHANGED:
            continue

        severity = _severity_for(change)

        if change.change_type == ChangeType.INCREASE:
            # A competitor raising their price is good news. It is
            # reported as an opportunity and never as a threat.
            rec = Recommendation(
                competitor=change.competitor,
                plan_name=change.plan_name,
                action=ACTION_OPPORTUNITY,
                severity=Severity.LOW,
                reason=(
                    f"raised their price by {change.pct_change:.0%} "
                    f"(${change.old_price:,.0f} -> ${change.new_price:,.0f})"
                ),
                affected_segments=(change.segment.value,),
                confidence=0.8,
            )
            plan.opportunities.append(rec)
            plan.recommendations.append(rec)
            continue

        if change.change_type == ChangeType.NEW:
            rec = Recommendation(
                competitor=change.competitor,
                plan_name=change.plan_name,
                action=ACTION_REVIEW_PRICING,
                severity=Severity.MEDIUM,
                reason=f"launched a new plan at ${change.new_price:,.0f} per month",
                affected_segments=(change.segment.value,),
                confidence=0.6,
            )
            plan.threats.append(rec)
            plan.recommendations.append(rec)
            continue

        if change.change_type == ChangeType.REMOVED:
            rec = Recommendation(
                competitor=change.competitor,
                plan_name=change.plan_name,
                action=ACTION_OPPORTUNITY,
                severity=Severity.LOW,
                reason=f"dropped their {change.plan_name} plan",
                affected_segments=(change.segment.value,),
                confidence=0.7,
            )
            plan.opportunities.append(rec)
            plan.recommendations.append(rec)
            continue

        # A price change. Whether it matters depends on where we sit
        # in that segment.
        entry = next(
            (p for p in position.positions if p.segment == change.segment), None
        )

        if entry is None or entry.price_gap <= 0:
            # We are not more expensive than the cheapest competitor
            # in this segment. Their move does not cost us anything
            # on price.
            rec = Recommendation(
                competitor=change.competitor,
                plan_name=change.plan_name,
                action=ACTION_IGNORE,
                severity=Severity.INFO,
                reason=(
                    f"cut their price by {abs(change.pct_change):.0%}, but we are "
                    f"already at or below the cheapest price in {change.segment.value}"
                ),
                affected_segments=(change.segment.value,),
                confidence=0.8,
            )
            plan.recommendations.append(rec)
            continue

        if change.features_removed:
            rec = Recommendation(
                competitor=change.competitor,
                plan_name=change.plan_name,
                action=ACTION_IGNORE,
                severity=Severity.LOW,
                reason=(
                    f"cut their price by {abs(change.pct_change):.0%} but removed "
                    f"{', '.join(sorted(change.features_removed))} -- a downgrade, not a real cut"
                ),
                affected_segments=(change.segment.value,),
                confidence=0.8,
            )
            plan.recommendations.append(rec)
            continue

        # They cut their price and we are already above the cheapest.
        # How much does it cost us?
        #
        # The risk is computed for this segment only, on this segment's
        # own revenue, and the size of their cut is *not* applied on
        # top. The gap used is the one that exists after their cut --
        # they have already moved, and the question is what that does
        # to us. Multiplying by the size of the cut again counted the
        # same thing twice and made the number a quarter of what it
        # should have been.
        risk = 0.0
        segment_revenue = revenue_by_segment.get(change.segment, 0.0)
        if segment_revenue and win_rate:
            from .position import segment_revenue_at_risk

            risk = segment_revenue_at_risk(
                entry,
                segment_revenue,
                win_rate,
                share_lost_to_cheaper=our_share_of_market,
            )

        severity = _severity_for(change)
        if severity == Severity.CRITICAL and our_share_of_market < 0.1:
            # A big cut from a tiny competitor is not a strategic
            # threat to us.
            severity = Severity.MEDIUM

        rec = Recommendation(
            competitor=change.competitor,
            plan_name=change.plan_name,
            action=ACTION_REVIEW_PRICING,
            severity=severity,
            reason=(
                f"cut their price by {abs(change.pct_change):.0%} "
                f"(${change.old_price:,.0f} -> ${change.new_price:,.0f}); we are "
                f"{entry.pct_above_cheapest:.0%} above the cheapest in "
                f"{change.segment.value}"
            ),
            affected_segments=(change.segment.value,),
            revenue_at_risk=risk,
            confidence=our_share_of_market,
        )
        plan.threats.append(rec)
        plan.recommendations.append(rec)

    plan.total_revenue_at_risk = sum(r.revenue_at_risk for r in plan.threats)

    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.INFO: 4,
    }
    plan.recommendations.sort(key=lambda r: (order[r.severity], -r.revenue_at_risk))
    return plan
