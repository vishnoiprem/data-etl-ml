"""
report.py -- render the receivables analysis as text.

Plain text on purpose: it pastes into an email, a standup note, or a
terminal without needing a renderer.
"""

from __future__ import annotations

from .forecast import ReceivablesReport
from .model import ReminderStage

STAGE_LABEL = {
    ReminderStage.NONE: "none",
    ReminderStage.COURTESY: "courtesy",
    ReminderStage.SECOND: "second",
    ReminderStage.FINAL: "final",
    ReminderStage.ESCALATION: "escalation",
}


def _money(amount: float) -> str:
    """Format an amount."""
    return f"${amount:,.2f}"


def render_summary(report: ReceivablesReport) -> str:
    """The cash position at a glance."""
    cash = report.cash
    lines = []
    lines.append("=" * 68)
    lines.append("  RECEIVABLES SUMMARY")
    lines.append("=" * 68)
    lines.append("")
    lines.append(f"  As of                 {cash.as_of.strftime('%d %B %Y')}")
    lines.append(f"  Outstanding           {_money(cash.outstanding):>20}")
    lines.append(f"  Overdue               {_money(cash.overdue):>20}")
    lines.append(f"  Expected in 30 days   {_money(cash.expected_next_30_days):>20}")
    lines.append(f"  At risk               {_money(cash.at_risk):>20}")
    lines.append(f"  Weighted days out     {cash.weighted_days_outstanding:>20.1f}")
    lines.append("")
    lines.append(f"  Collection rate       {report.collection_rate:>20.1%}")
    if report.on_time_rate is not None:
        lines.append(f"  On-time payment rate  {report.on_time_rate:>20.1%}")
    if report.weighted_average_days_to_pay is not None:
        lines.append(
            f"  Avg days to pay       {report.weighted_average_days_to_pay:>20.1f}"
        )
    lines.append("")
    lines.append("  " + "-" * 64)
    lines.append(f"  {'age bucket':<22}{'invoices':>10}{'value':>18}")
    lines.append("  " + "-" * 64)
    for bucket, value in report.overdue_by_bucket.items():
        count = len(report.portfolio.aging_buckets().get(bucket, []))
        lines.append(f"  {bucket:<22}{count:>10}{_money(value):>18}")
    lines.append("  " + "-" * 64)
    return "\n".join(lines)


def render_priorities(report: ReceivablesReport, limit: int = 10) -> str:
    """The invoices worth chasing, ranked by recovery per hour of effort."""
    if not report.recoveries:
        return "Nothing outstanding."

    lines = []
    lines.append("=" * 68)
    lines.append("  CHASE THESE FIRST")
    lines.append("=" * 68)
    lines.append("")
    lines.append(
        f"  {'invoice':<14}{'customer':<18}{'value':>12}{'exp. recovery':>15}"
        f"{'hours':>8}{'$/hr':>10}"
    )
    lines.append("  " + "-" * 66)
    for r in report.recoveries[:limit]:
        lines.append(
            f"  {r.invoice_id:<14}{r.customer[:17]:<18}{_money(r.amount):>12}"
            f"{_money(r.expected_recovery):>15}{r.effort_hours:>8.2f}"
            f"{r.value_per_hour:>10.2f}"
        )
    lines.append("  " + "-" * 66)
    lines.append("")
    lines.append("  Why:")
    for r in report.recoveries[:limit]:
        lines.append(f"    {r.invoice_id}: {r.reason}")
    return "\n".join(lines)


def render_reminders(report: ReceivablesReport, bodies: bool = True) -> str:
    """The messages that would be sent, and the ones needing a person."""
    if not report.reminders:
        return "No reminders needed - every open invoice is current or on hold."

    auto = [r for r in report.reminders if r.is_sendable]
    manual = [r for r in report.reminders if not r.is_sendable]

    lines = []
    lines.append("=" * 68)
    lines.append(f"  REMINDERS TO SEND ({len(auto)})")
    lines.append("=" * 68)
    for r in auto:
        note = "  [READ BEFORE SENDING]" if r.requires_human else ""
        lines.append("")
        lines.append(f"  --- {r.invoice_id} | {r.customer} | {r.stage.value} | "
                     f"{r.days_overdue} days late{note}")
        lines.append(f"  to: {r.to_email or '(no email on file)'}")
        lines.append(f"  subject: {r.subject}")
        if bodies:
            lines.append("")
            for line in r.body.splitlines():
                lines.append(f"    {line}")
    lines.append("")

    if manual:
        lines.append("=" * 68)
        lines.append(f"  HAND TO A PERSON ({len(manual)})")
        lines.append("=" * 68)
        for r in manual:
            lines.append("")
            lines.append(
                f"  --- {r.invoice_id} | {r.customer} | {r.stage.value} | "
                f"{r.days_overdue} days late"
            )
            lines.append(f"  amount: {_money(r.amount_due)}")
            lines.append(f"  contact: {r.to_email or '(no email on file)'}")
            if bodies:
                lines.append("")
                for line in r.body.splitlines():
                    lines.append(f"    {line}")
        lines.append("")

    return "\n".join(lines)


def render_full(report: ReceivablesReport, bodies: bool = True) -> str:
    """Everything: summary, priorities, reminders."""
    return "\n\n".join(
        [
            render_summary(report),
            render_priorities(report),
            render_reminders(report, bodies=bodies),
        ]
    )
