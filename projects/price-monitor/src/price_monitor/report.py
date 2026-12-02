"""
report.py -- render the monitoring run.
"""

from __future__ import annotations

from .model import ChangeType, PriceChange, Severity
from .position import MarketPosition
from .respond import ResponsePlan


def _rule(char: str = "=", width: int = 78) -> str:
    return char * width


def _covered_segments(plan: ResponsePlan) -> str:
    """Which segments the revenue at risk figure covers.

    The figure is a sum over the segments, and a reader who is shown
    "$1,457 per month at risk" has to be able to check what it covers.
    Without this, a figure that comes from one segment looks the same
    as a figure that comes from the whole book, and the two mean very
    different things.

    Only the segments that actually carry money are listed. A threat
    with no revenue behind it -- we do not sell into that segment, so
    a price gap there cannot cost us anything -- is a threat worth
    reading about and is not part of the figure.
    """
    segments: list[str] = []
    for rec in plan.threats:
        if not rec.revenue_at_risk:
            continue
        for segment in rec.affected_segments:
            if segment not in segments:
                segments.append(segment)
    if not segments:
        return ""
    if len(segments) == 1:
        return f" ({segments[0]} only)"
    return " (" + ", ".join(segments) + ")"


def render_report(
    changes: list[PriceChange],
    position: MarketPosition,
    plan: ResponsePlan,
    snapshot_date=None,
    our_plans=None,
) -> str:
    """Render the whole run."""
    lines: list[str] = []

    lines.append(_rule())
    lines.append("COMPETITOR PRICE MONITOR")
    lines.append(_rule())
    if snapshot_date:
        lines.append(f"Snapshot     : {snapshot_date.isoformat()}")
    lines.append(f"Changes seen : {len(changes)}")
    lines.append(f"Our price index: {position.our_price_index:.2f}x the market average")
    lines.append(
        f"Revenue at risk: ${plan.total_revenue_at_risk:,.0f} per month"
        f"{_covered_segments(plan)}"
    )
    lines.append("")

    if position.positions:
        lines.append(_rule("-"))
        lines.append("WHERE WE SIT")
        lines.append(_rule("-"))
        lines.append(
            f"  {'segment':<14}{'our price':>12}{'cheapest':>12}{'gap':>8}"
            f"{'market mid':>13}{'competitors':>13}"
        )
        for entry in position.positions:
            gap = f"{entry.pct_above_cheapest:+.0%}"
            lines.append(
                f"  {entry.segment.value:<14}"
                f"{entry.our_price:>11,.0f}$"
                f"{entry.cheapest_price:>11,.0f}$"
                f"{gap:>8}"
                f"{entry.median_competitor_price:>12,.0f}$"
                f"{entry.competitor_count:>13}"
            )
            lines.append(
                f"    cheapest: {entry.cheapest_competitor}   our plan: {entry.our_plan}"
            )
        lines.append("")

    if plan.threats:
        lines.append(_rule("-"))
        lines.append("THREATS")
        lines.append(_rule("-"))
        for rec in plan.threats:
            lines.append(f"  [{rec.severity.value.upper()}] {rec.competitor} -- {rec.plan_name}")
            lines.append(f"      {rec.reason}")
            lines.append(f"      action: {rec.action}")
            if rec.revenue_at_risk:
                lines.append(f"      revenue at risk: ${rec.revenue_at_risk:,.0f} per month")
            lines.append("")

    if plan.opportunities:
        lines.append(_rule("-"))
        lines.append("OPPORTUNITIES")
        lines.append(_rule("-"))
        for rec in plan.opportunities:
            lines.append(f"  {rec.competitor} -- {rec.plan_name}")
            lines.append(f"      {rec.reason}")
        lines.append("")

    ignored = [r for r in plan.recommendations if r.action == "ignore"]
    if ignored:
        lines.append(_rule("-"))
        lines.append("NOTED, NO ACTION")
        lines.append(_rule("-"))
        for rec in ignored:
            lines.append(f"  {rec.competitor} -- {rec.plan_name}")
            lines.append(f"      {rec.reason}")
        lines.append("")

    lines.append(_rule("-"))
    lines.append("EVERY CHANGE")
    lines.append(_rule("-"))
    for change in changes:
        # Compared against the enum, not the string. The enum happens
        # to be a string as well, so the loose comparison works today
        # -- and would keep working right up until the day it stopped
        # being one, at which point every unchanged change would be
        # printed and nobody would notice why.
        if change.change_type == ChangeType.UNCHANGED:
            continue
        old = f"${change.old_price:,.0f}" if change.old_price is not None else "--"
        new = f"${change.new_price:,.0f}" if change.new_price is not None else "--"
        lines.append(
            f"  {change.competitor:<16}{change.plan_name:<20}"
            f"{change.change_type.value:<10}{old:>10} -> {new:<10}"
            f"{change.pct_change:+.0%}"
        )
    lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def render_summary(position: MarketPosition, plan: ResponsePlan) -> str:
    """One line, for a log."""
    return (
        f"price index {position.our_price_index:.2f}x, "
        f"{len(plan.threats)} threat(s), "
        f"{len(plan.opportunities)} opportunity(ies), "
        f"${plan.total_revenue_at_risk:,.0f}/mo at risk"
        f"{_covered_segments(plan)}"
    )
