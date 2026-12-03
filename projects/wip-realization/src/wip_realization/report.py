"""
report.py -- what the seller actually sees.

A number that is right in the model and unreadable in the output is
still a failure. These render the decision, the evidence for it, and
the warning that matters most.

Three things are rendered, in the order the seller needs them: the
invoice to send, the position on one project, and the summary across
every project.
"""

from __future__ import annotations

from decimal import Decimal

from .engine import WipPosition

#: The width of the description column.
DESCRIPTION_WIDTH = 32

#: The width of the reference column.
ROLE_WIDTH = 14


def _money(amount: Decimal) -> str:
    """A dollar amount, with the sign inside the symbol.

    `-$50` reads as negative money. `$-50` reads as a typo.
    """
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


def _percent(rate: Decimal) -> str:
    """A rate, as a percentage."""
    return f"{rate * 100:.1f}%"


def _hours(amount: Decimal) -> str:
    """A number of hours, without a trailing zero."""
    if amount == amount.to_integral_value():
        return f"{amount:.0f}"
    return f"{amount:.2f}".rstrip("0").rstrip(".")


def _cell(text: str, width: int) -> str:
    """Pad text to a width, left aligned, cutting it short if needed."""
    text = str(text)
    if len(text) > width:
        return text[: width - 1] + "…"
    return text.ljust(width)


def render_invoice(position: WipPosition) -> str:
    """The invoice, ready to send."""
    agreement = position.agreement

    lines = [
        f"INVOICE: {agreement.project}",
        f"client: {agreement.client}",
        "=" * 60,
        "",
    ]

    if not position.invoice_lines:
        lines.append("  nothing to invoice this period")
        lines.append("")
        lines.append(
            "  the work is done but nothing is billable yet, which is different"
        )
        lines.append("  from the work not being done")
        return "\n".join(line.rstrip() for line in lines)

    lines.append(
        f"{_cell('description', DESCRIPTION_WIDTH)} "
        f"{_cell('hours', 10)} {_cell('rate', 14)} {_cell('amount', 16)}"
    )
    lines.append("-" * 76)

    for line in position.invoice_lines:
        lines.append(
            f"{_cell(line.description, DESCRIPTION_WIDTH)} "
            f"{_cell(_hours(line.hours), 10)} "
            f"{_cell(_money(line.rate) if line.rate else '-', 14)} "
            f"{_cell(_money(line.amount), 16)}"
        )

    lines.append("-" * 76)
    lines.append(f"{_cell('total', DESCRIPTION_WIDTH + 12 + 15)}{_money(position.invoice_total)}")

    if position.unbilled_wip > 0:
        lines.append("")
        lines.append(
            f"  { _money(position.unbilled_wip) } of work-in-progress is not on this "
            "invoice"
        )
        lines.append(
            "  the client does not owe for it until it is invoiced, and it costs "
            "money to carry"
        )

    if position.unbilled_overrun > 0:
        lines.append("")
        lines.append(
            f"  { _money(position.unbilled_overrun) } of the work was past the "
            "estimate"
        )
        lines.append(
            "  that is the seller's own cost and is not billable to the client"
        )

    return "\n".join(line.rstrip() for line in lines)


def render_project(position: WipPosition) -> str:
    """The position on one project, with the numbers behind it."""
    agreement = position.agreement

    lines = [
        f"PROJECT: {agreement.project} ({agreement.client})",
        "=" * 60,
        "",
        f"  contract value     {_money(agreement.contract_value)}",
        f"  billing model      {agreement.pricing_model.value}",
        f"  invoice            {_money(position.invoice_total)}",
        f"  work in progress   {_money(position.unbilled_wip)}",
    ]

    if position.unbilled_overrun > 0:
        lines.append(f"  over estimate      {_money(position.unbilled_overrun)}")

    lines.append("")
    lines.append("MARGIN")
    lines.append(f"  planned            {_percent(position.planned_margin)}")
    lines.append(f"  realized so far    {_percent(position.realized_margin)}")
    lines.append(f"  forecast to finish {_percent(position.forecast_margin)}")
    lines.append(f"  floor              {_percent(position.policy.floor_margin)}")

    lines.append("")
    lines.append("WORK")
    lines.append(
        f"  estimated          {_hours(agreement.estimated_hours)} hours"
    )
    lines.append(
        f"  worked             {_hours(sum((t.project_hours for t in position.tasks), Decimal('0')))} hours"
    )
    lines.append(f"  remaining          {_hours(position.remaining_hours)} hours")

    lines.append("")
    lines.append("TASKS")
    for task in position.tasks:
        marker = " " if task.overrun_hours <= 0 else "!"
        lines.append(
            f"  {marker} {_cell(task.task, 26)} "
            f"{_cell(_hours(task.estimated_hours) + ' est', 12)} "
            f"{_cell(_hours(task.actual_hours) + ' worked', 14)} "
            f"{_cell(_hours(task.billable_hours) + ' billable', 16)}"
        )

    lines.append("")
    lines.append("WHY")
    for reason in position.reasons:
        lines.append(f"  - {reason}")

    return "\n".join(line.rstrip() for line in lines)


def render_summary(positions: list[WipPosition]) -> str:
    """The summary across every project on the book."""
    off_track = [p for p in positions if not p.on_track]

    invoiced = sum((p.invoice_total for p in positions), Decimal("0"))
    unbilled = sum((p.unbilled_wip for p in positions), Decimal("0"))
    overrun = sum((p.unbilled_overrun for p in positions), Decimal("0"))

    lines = [
        "SUMMARY",
        "=" * 60,
        "",
        f"  projects           {len(positions)}",
        f"  to invoice         {_money(invoiced)}",
        f"  work in progress   {_money(unbilled)}",
        f"  over estimate      {_money(overrun)}",
    ]

    if off_track:
        lines.append("")
        lines.append(f"  WARNING: {len(off_track)} project(s) need a decision:")
        for position in off_track:
            lines.append(
                f"    - {position.agreement.project}: forecast margin "
                f"{_percent(position.forecast_margin)} against a floor of "
                f"{_percent(position.policy.floor_margin)}"
            )

    return "\n".join(line.rstrip() for line in lines)
