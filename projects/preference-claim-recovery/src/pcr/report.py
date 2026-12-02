"""What the reader sees.

A report is where a set of numbers becomes advice. The rules it follows
here are the ones the reader needs in order to trust it:

- every figure says **which duty it is** -- duty paid, duty at the
  preferential rate, duty at the standard rate;
- the money the business can bank is distinguished from the gross
  amount overpaid, because they are different numbers and only one of
  them is money;
- money **already asked for** is distinguished from money still to be
  won, because the business would otherwise count it twice;
- money **owed** -- duty paid above the standard rate -- is shown as
  money owed, never folded into a recovery figure;
- every shipment the engine judged is shown somewhere, so a shipment
  that is not a problem is still visible;
- and nothing on the page contradicts anything else on the page.
"""

from __future__ import annotations

from pcr.engine import (
    IN_FLIGHT_STATUSES,
    assess,
    total_in_flight,
    total_over_declared,
    total_recoverable,
    total_under_declared,
    worst_severity,
)
from pcr.model import ClaimKind, Policy, Recovery, Severity, Shipment, Status


def _money(amount: float) -> str:
    """Money the way a business writes it."""
    return f"{amount:,.2f}"


def render_recovery(recovery: Recovery) -> list[str]:
    """One shipment, as the reader sees it."""
    shipment = recovery.shipment
    lines: list[str] = []
    lines.append(f"  {shipment.shipment_id}  {shipment.description}")
    lines.append(f"    status              {recovery.status.value}")
    lines.append(f"    severity            {recovery.severity.value}")
    lines.append(f"    origin              {shipment.origin}")
    lines.append(f"    tariff code         {shipment.tariff_code}")
    lines.append(f"    value               {_money(shipment.value)}")
    lines.append(f"    what was claimed    {shipment.claim_kind.value}")
    if shipment.agreement is not None:
        # The rate rows are shown whenever there is an agreement, even
        # when the duty on them is zero. A reader looking at a nil
        # shipment is entitled to know which rates were in play.
        lines.append(
            f"    duty at {recovery.preferential_rate:.1%} preferential"
            f"      {_money(recovery.duty_at_preferential)}"
        )
        lines.append(
            f"    duty at {recovery.standard_rate:.1%} standard"
            f"           {_money(recovery.duty_at_standard)}"
        )
    else:
        # No agreement, so no preference: only the standard rate is
        # known, and it comes from the policy's default.
        lines.append(
            f"    duty at {recovery.standard_rate:.1%} standard"
            f"           {_money(recovery.duty_at_standard)}"
        )
    lines.append(f"    duty already paid   {_money(recovery.duty_paid)}")
    if recovery.overpaid > 0.0:
        lines.append(f"    overpaid            {_money(recovery.overpaid)}")
        lines.append(f"    recoverable         {_money(recovery.net_recovery)}")
    if recovery.over_declared > 0.0:
        lines.append(f"    duty over-declared  {_money(recovery.over_declared)}")
    if recovery.under_declared > 0.0:
        lines.append(f"    duty under-declared {_money(recovery.under_declared)}")
    if shipment.note:
        lines.append(f"    note                {shipment.note}")
    lines.append(f"    {recovery.reason_text}")
    lines.append(f"    WHAT TO DO          {recovery.action_text}")
    return lines


def render_exposures(recoveries: tuple[Recovery, ...]) -> str:
    """Every shipment, one under the next."""
    if not recoveries:
        return "  there are no shipments to look at"
    blocks: list[str] = []
    for recovery in recoveries:
        blocks.append("\n".join(render_recovery(recovery)))
    return "\n\n".join(blocks)


def _status_meanings() -> list[str]:
    return [
        "  recovered             the preference was claimed and allowed -- the money was saved",
        "  recoverable           the preference could have been claimed and was not",
        "  recoverable_claimed   the preference was not claimed, and a recovery has been"
        " asked for",
        "  appealable            the preference was claimed and refused -- the claim can be"
        " appealed",
        "  appealable_appealed   the refusal has been appealed and the claim is in flight",
        "  qualifies_not         the goods do not qualify -- the duty paid was the duty owed",
        "  unknown               not enough is known to say",
    ]


def _severity_meanings() -> list[str]:
    return [
        "  critical     a lot of money can be recovered",
        "  high         a meaningful amount can be recovered",
        "  medium       worth working towards",
        "  low          worth knowing, not worth the work",
        "  none         nothing here is wrong",
    ]


def _claim_meanings() -> list[str]:
    return [
        "  claimed_allowed  the preference was claimed and allowed",
        "  claimed_refused  the preference was claimed and refused",
        "  not_claimed      the preference was not claimed at all",
    ]


def render_book(recoveries: tuple[Recovery, ...]) -> str:
    """The whole book, as the reader sees it."""
    if not recoveries:
        return (
            "PREFERENCE CLAIM RECOVERY\n"
            "\n"
            "  there are no shipments to look at\n"
        )

    total = total_recoverable(recoveries)
    in_flight = total_in_flight(recoveries)
    over_declared = total_over_declared(recoveries)
    under_declared = total_under_declared(recoveries)
    worst = worst_severity(recoveries)
    worth_acting = [recovery for recovery in recoveries if recovery.worth_acting]
    still_to_claim = [
        recovery
        for recovery in worth_acting
        if recovery.status not in IN_FLIGHT_STATUSES
    ]

    lines: list[str] = []
    lines.append("PREFERENCE CLAIM RECOVERY")
    lines.append("")
    lines.append(f"  {len(recoveries)} shipments in the book")
    lines.append(f"  {len(still_to_claim)} of them worth acting on")
    lines.append(f"  the worst of them is {worst.value}")
    lines.append(f"  {_money(total)} of duty can still be recovered")
    if in_flight > 0.0:
        lines.append(f"  {_money(in_flight)} has been asked for and is in flight")
    if over_declared > 0.0:
        lines.append(
            f"  {_money(over_declared)} of duty was paid above the standard rate"
        )
    if under_declared > 0.0:
        lines.append(f"  {_money(under_declared)} of duty was never paid")
    lines.append("")
    lines.append("WHAT NEEDS ATTENTION")
    if still_to_claim:
        for recovery in still_to_claim:
            lines.append(
                f"  {recovery.shipment.shipment_id}  "
                f"{_money(recovery.net_recovery)}  "
                f"{recovery.status.value}  {recovery.severity.value}"
            )
    else:
        lines.append("  nothing here is worth acting on")
    lines.append("")
    lines.append("WHAT TO DO")
    if still_to_claim:
        for recovery in still_to_claim:
            lines.append(f"  {recovery.shipment.shipment_id}  {recovery.action_text}")
    else:
        lines.append("  nothing here is worth acting on")
    lines.append("")
    lines.append("WHAT THE STATUSES MEAN")
    lines.extend(_status_meanings())
    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.extend(_severity_meanings())
    lines.append("")
    lines.append("WHAT THE CLAIMS MEAN")
    lines.extend(_claim_meanings())
    return "\n".join(lines)


def render_report(recoveries: tuple[Recovery, ...]) -> str:
    """The whole book, and then every shipment."""
    parts = [render_book(recoveries), "", "THE SHIPMENTS", "", render_exposures(recoveries)]
    return "\n".join(parts)
