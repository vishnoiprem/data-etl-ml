"""What the reader sees.

The report answers three questions in order: how much money is there,
which claims need attention, and what to do about each one.

The money is carried as separate figures because they are separate
figures: the duty paid on the import, the duty being claimed on the
share that went into the export, the duty that comes back after the
scheme's own rate, and what the business can bank after the cost of
claiming it. Merging them would produce a number that cannot be
checked against a customs bill.
"""

from __future__ import annotations

from ddr.engine import (
    IN_FLIGHT_STATUSES,
    total_claimed,
    total_in_flight,
    total_over_claimed,
    total_recoverable,
    worst_severity,
)
from ddr.model import Recovery


def _money(value: float) -> str:
    """A figure of money, in the house style."""
    return f"{value:,.2f}"


def _status_meanings() -> list[str]:
    """What each status means, for the reader."""
    return [
        "  recovered             the drawback was claimed and allowed -- the money is back",
        "  recoverable           the goods were exported and the duty can be claimed back",
        "  recoverable_claimed   the drawback can be claimed and a claim has been filed",
        "  appealable            the claim was filed and refused -- it can be appealed",
        "  appealable_appealed   the refusal has been appealed and the appeal is in flight",
        "  no_source_import      there is no import to draw back against",
        "  no_duty_paid          the import was dutiable but no duty was paid on it",
        "  expired               the claim was filed too late to be entertained",
        "  unknown               not enough is known to say",
    ]


def _severity_meanings() -> list[str]:
    """What each severity means, for the reader."""
    return [
        "  critical     a lot of money can be drawn back",
        "  high         a meaningful amount can be drawn back",
        "  medium       worth working towards",
        "  low          worth knowing, not worth the work",
        "  none         nothing here is wrong",
    ]


def render_recovery(recovery: Recovery) -> list[str]:
    """The block for one export."""
    export = recovery.export
    source = export.source_import

    lines: list[str] = []
    lines.append(f"  {export.export_id}  {export.description}")
    lines.append(f"    status              {recovery.status.value}")
    lines.append(f"    severity            {recovery.severity.value}")
    lines.append(f"    basis               {export.basis.value}")
    lines.append(f"    destination         {export.destination}")
    lines.append(f"    export value        {_money(export.value)}")
    if source is not None:
        lines.append(f"    import              {source.description}")
        lines.append(f"    tariff code         {source.tariff_code}")
        lines.append(f"    origin              {source.origin}")
        lines.append(f"    import value        {_money(source.value)}")
    lines.append(f"    share used          {export.share_used:.1%}")
    lines.append(f"    refund rate         {recovery.refund_rate:.1%}")
    lines.append(f"    duty paid on import {_money(recovery.duty_paid)}")
    lines.append(f"    duty claimed        {_money(recovery.duty_claimed)}")
    if recovery.over_claimed > 0.0:
        lines.append(f"    over-claimed        {_money(recovery.over_claimed)}")
    lines.append(f"    duty allowed        {_money(recovery.duty_allowed)}")
    lines.append(f"    duty recoverable    {_money(recovery.duty_recoverable)}")
    if recovery.net_recovery > 0.0:
        lines.append(f"    net recovery        {_money(recovery.net_recovery)}")
    lines.append(f"    {recovery.reason_text}")
    lines.append(f"    WHAT TO DO          {recovery.action_text}")
    return lines


def render_exposures(recoveries: tuple[Recovery, ...]) -> str:
    """Every export, in full."""
    blocks: list[str] = []
    for recovery in recoveries:
        blocks.append("\n".join(render_recovery(recovery)))
    return "\n\n".join(blocks)


def render_book(recoveries: tuple[Recovery, ...]) -> str:
    """The book: how much money, and which claims need attention."""
    still_to_claim = [
        recovery
        for recovery in recoveries
        if recovery.worth_acting and recovery.status not in IN_FLIGHT_STATUSES
    ]
    total = total_recoverable(recoveries)
    in_flight_total = total_in_flight(recoveries)
    claimed_total = total_claimed(recoveries)
    over_claimed_total = total_over_claimed(recoveries)
    worst = worst_severity(recoveries)

    lines: list[str] = []
    lines.append("DUTY DRAWBACK RECOVERY")
    lines.append("")
    lines.append(f"  {len(recoveries)} exports in the book")
    lines.append(f"  {len(still_to_claim)} of them worth acting on")
    lines.append(f"  the worst of them is {worst.value}")
    lines.append(f"  {_money(total)} of duty can still be drawn back")
    if in_flight_total > 0.0:
        lines.append(f"  {_money(in_flight_total)} has been claimed and is in flight")
    if claimed_total > 0.0:
        lines.append(f"  {_money(claimed_total)} of duty has been claimed in total")
    if over_claimed_total > 0.0:
        lines.append(
            f"  {_money(over_claimed_total)} of duty has been claimed more than "
            "once"
        )
    lines.append("")
    lines.append("WHAT NEEDS ATTENTION")
    if still_to_claim:
        for recovery in still_to_claim:
            lines.append(
                f"  {recovery.export.export_id}  "
                f"{_money(recovery.net_recovery)}  "
                f"{recovery.status.value}  "
                f"{recovery.severity.value}"
            )
    else:
        lines.append("  Nothing.")
    lines.append("")
    lines.append("WHAT TO DO")
    if still_to_claim:
        for recovery in still_to_claim:
            lines.append(f"  {recovery.export.export_id}  {recovery.action_text}")
    else:
        lines.append("  Nothing.")
    lines.append("")
    lines.append("WHAT THE STATUSES MEAN")
    lines.extend(_status_meanings())
    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.extend(_severity_meanings())
    return "\n".join(lines)


def render_report(recoveries: tuple[Recovery, ...]) -> str:
    """The whole report: the book, then every export in full."""
    return (
        render_book(recoveries)
        + "\n\nTHE EXPORTS\n\n"
        + render_exposures(recoveries)
    )
