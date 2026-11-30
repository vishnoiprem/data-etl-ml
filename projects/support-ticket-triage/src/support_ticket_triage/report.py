"""
report.py -- render the triage results as text.
"""

from __future__ import annotations

from .model import Category, Priority
from .sla import breach_summary
from .triage import TriageResult


def render_summary(result: TriageResult) -> str:
    """The shape of the queue."""
    lines = []
    lines.append("=" * 70)
    lines.append("  SUPPORT QUEUE SUMMARY")
    lines.append("=" * 70)
    lines.append("")

    open_count = len(result.desk.open_tickets())
    lines.append(f"  Tickets on the desk      {open_count:>10}")
    lines.append(f"  Tickets still open       {open_count:>10}")
    lines.append(f"  Daily capacity           {result.desk.daily_capacity():>10.1f}")
    lines.append(f"  Predicted breaches       {len(result.forecasts):>10}")

    summary = breach_summary(result.forecasts)
    lines.append(f"  Revenue at risk          ${summary['revenue_at_risk']:>9,.0f}")
    lines.append("")

    lines.append("  " + "-" * 66)
    lines.append(f"  {'priority':<14}{'tickets':>10}{'breaching':>12}{'revenue at risk':>18}")
    lines.append("  " + "-" * 66)
    for p in Priority:
        total = result.by_priority().get(p, 0)
        breach = summary["by_priority"].get(p.value, {})
        count = breach.get("count", 0)
        revenue = breach.get("revenue_at_risk", 0.0)
        lines.append(
            f"  {p.value:<14}{total:>10}{count:>12}{'$' + format(revenue, ',.0f'):>18}"
        )
    lines.append("  " + "-" * 66)
    lines.append("")

    lines.append("  " + "-" * 66)
    lines.append(f"  {'category':<18}{'tickets':>10}")
    lines.append("  " + "-" * 66)
    for c in Category:
        count = result.by_category().get(c, 0)
        if count:
            lines.append(f"  {c.value:<18}{count:>10}")
    lines.append("  " + "-" * 66)
    return "\n".join(lines)


def render_assignments(result: TriageResult) -> str:
    """Every triage decision, grouped by queue."""
    lines = []
    lines.append("=" * 70)
    lines.append("  TRIAGE DECISIONS")
    lines.append("=" * 70)

    for queue, assignments in sorted(result.by_queue().items()):
        lines.append("")
        lines.append(f"  --- {queue} ({len(assignments)})")
        for a in sorted(assignments, key=lambda a: list(Priority).index(a.priority)):
            tags = f"  [{', '.join(a.tags)}]" if a.tags else ""
            lines.append(
                f"    {a.ticket_id:<12}{a.priority.value:<6}{a.category.value:<18}{tags}"
            )
            lines.append(f"        {a.rationale}")

    return "\n".join(lines)


def render_breaches(result: TriageResult) -> str:
    """The tickets that will breach if nothing changes."""
    if not result.forecasts:
        return "No tickets are predicted to breach their SLA."

    lines = []
    lines.append("=" * 70)
    lines.append("  PREDICTED BREACHES")
    lines.append("=" * 70)
    lines.append("")
    for f in result.forecasts:
        lines.append(
            f"  {f.ticket_id:<12}{f.priority.value:<6}"
            f"{f.customer:<24}{'$' + format(f.revenue_at_risk, ',.0f'):>12}"
        )
        lines.append(f"    queue: {f.queue}")
        lines.append(f"    margin: {f.hours_to_breach:.1f} hours")
        lines.append(f"    {f.reason}")
        lines.append("")
    return "\n".join(lines)


def render_full(result: TriageResult) -> str:
    """Everything: summary, decisions, breaches."""
    return "\n\n".join(
        [
            render_summary(result),
            render_assignments(result),
            render_breaches(result),
        ]
    )
