"""What the reader sees.

The page has to say what the tool found, and it must not say two
contradictory things at once. A report that contradicts itself cannot
be checked against a customs file.
"""

from __future__ import annotations

from edg import engine
from edg.model import (
    GapKind,
    Policy,
    Severity,
    ShipmentAssessment,
)


def _money(amount: float) -> str:
    """A figure, the way a customs bill writes it."""
    return f"{amount:,.2f}"


def _percent(fraction: float) -> str:
    """A share, as a percentage."""
    return f"{fraction * 100.0:.1f}%"


def render_book(assessments: tuple[ShipmentAssessment, ...]) -> str:
    """The book at the top of the page.

    The headline is the money that can still be drawn back. The money
    that is blocked is a separate line, because a report that merges
    the two cannot be checked against a customs bill.
    """
    lines: list[str] = []
    lines.append("EXPORT DOCUMENT GAPS")
    lines.append("")

    total = len(assessments)
    worth = sum(1 for assessment in assessments if assessment.worth_acting)
    lines.append(f"  {total} shipments in the book")
    lines.append(f"  {worth} of them worth acting on")

    severity = engine.worst_severity(assessments)
    lines.append(f"  the worst of them is {severity.value}")

    recoverable = engine.total_recoverable(assessments)
    lines.append(f"  {_money(recoverable)} of duty can still be drawn back")

    awaiting = engine.total_awaiting_work(assessments)
    if awaiting > 0.0:
        lines.append(
            f"  {_money(awaiting)} of duty is behind paperwork that has to be "
            "put right first"
        )

    blocked = engine.total_blocked(assessments)
    if blocked > 0.0:
        lines.append(
            f"  {_money(blocked)} of duty can no longer be claimed at all"
        )

    counts = engine.gap_counts(assessments)
    if counts:
        lines.append("")
        lines.append("WHAT NEEDS ATTENTION")
        for assessment in _by_severity(assessments):
            if not assessment.gaps:
                continue
            kinds = ", ".join(gap.kind.value for gap in assessment.gaps)
            duty = _money(assessment.duty_at_stake)
            severity = assessment.gaps[0].severity.value
            shipment_id = assessment.shipment.shipment_id
            lines.append(f"  {shipment_id}  {duty}  {severity}  {kinds}")

    lines.append("")
    lines.append("WHAT TO DO")
    for assessment in _by_severity(assessments):
        if not assessment.gaps:
            continue
        for gap in assessment.gaps:
            lines.append(
                f"  {assessment.shipment.shipment_id}  {gap.action_text}"
            )

    lines.append("")
    lines.append("WHAT THE GAPS MEAN")
    for kind in GapKind:
        lines.append(f"  {kind.value:<28} {_GAP_MEANINGS[kind]}")

    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.append("  critical     a lot of duty is behind this file")
    lines.append("  high         a meaningful amount is behind this file")
    lines.append("  medium       worth working towards")
    lines.append("  low          worth knowing, not worth the work")
    lines.append("  none         nothing here is wrong")

    return "\n".join(lines)


def _by_severity(
    assessments: tuple[ShipmentAssessment, ...],
) -> list[ShipmentAssessment]:
    """The shipments, worst first, and within each the worst gap first.

    The order is the whole point of the page: the reader works down
    it, so the files that matter most have to be at the top.
    """
    return sorted(
        assessments,
        key=lambda assessment: (
            _severity_rank(assessment),
            -assessment.duty_at_stake,
        ),
    )


def _severity_rank(assessment: ShipmentAssessment) -> int:
    """Where a shipment sits in the severity order."""
    order = (
        Severity.CRITICAL,
        Severity.HIGH,
        Severity.MEDIUM,
        Severity.LOW,
        Severity.NONE,
    )
    for rank, severity in enumerate(order):
        if any(gap.severity is severity for gap in assessment.gaps):
            return rank
    return len(order)


def render_shipment(assessment: ShipmentAssessment, policy: Policy) -> list[str]:
    """The block for one shipment."""
    shipment = assessment.shipment
    lines: list[str] = []

    lines.append(f"  {shipment.shipment_id}  {shipment.description}")
    lines.append(f"    destination         {shipment.destination}")
    lines.append(f"    exported on         {shipment.exported_on.isoformat()}")
    lines.append(f"    quantity            {_money(shipment.quantity)}")
    if shipment.source_import is not None:
        lines.append(f"    import              {shipment.source_import.description}")
        lines.append(
            f"    import entry        {shipment.source_import.entry_number}"
        )
        lines.append(
            f"    imported on         {shipment.source_import.imported_on.isoformat()}"
        )
    if shipment.export_entry_number:
        lines.append(f"    export entry        {shipment.export_entry_number}")
    else:
        lines.append("    export entry        none")

    if assessment.claim_deadline is not None:
        lines.append(
            f"    claim window closes {assessment.claim_deadline.isoformat()}"
        )

    lines.append(f"    duty at stake       {_money(assessment.duty_at_stake)}")
    if assessment.net_recovery > 0.0:
        lines.append(f"    net recovery        {_money(assessment.net_recovery)}")

    if assessment.gaps:
        if assessment.file_complete:
            lines.append("    file                COMPLETE, TOO LATE TO CLAIM")
        else:
            lines.append("    file                NOT COMPLETE")
        for gap in assessment.gaps:
            lines.append(f"    gap                 {gap.kind.value}")
            lines.append(f"      {gap.reason_text}")
            lines.append(f"      WHAT TO DO        {gap.action_text}")
    else:
        lines.append("    file                COMPLETE")

    return lines


def render_shipments(
    assessments: tuple[ShipmentAssessment, ...],
    policy: Policy,
) -> str:
    """Every shipment's block."""
    lines: list[str] = ["THE SHIPMENTS"]
    for assessment in _by_severity(assessments):
        lines.append("")
        lines.extend(render_shipment(assessment, policy))
    return "\n".join(lines)


def render_report(
    assessments: tuple[ShipmentAssessment, ...],
    policy: Policy,
) -> str:
    """The whole page."""
    parts = [render_book(assessments), render_shipments(assessments, policy)]
    return "\n\n".join(parts)


#: What each kind of gap means.
_GAP_MEANINGS = {
    GapKind.NO_EXPORT_ENTRY: "the export was never declared",
    GapKind.NO_EXPORT_ENTRY_NUMBER: "the export entry cannot be referred to",
    GapKind.NO_EXIT_CONFIRMATION: "there is no evidence the goods left",
    GapKind.NO_TRANSPORT_DOCUMENT: "there is no evidence of carriage",
    GapKind.NO_IMPORT_LINKAGE: "the export entry does not name the import",
    GapKind.WRONG_IMPORT_LINKAGE: "the export entry names a different import",
    GapKind.DESCRIPTION_MISMATCH: "the two entries do not describe the same goods",
    GapKind.QUANTITY_EXCEEDS_IMPORT: "more left than came in",
    GapKind.EXPORT_BEFORE_IMPORT: "the goods left before they arrived",
    GapKind.OUTSIDE_CLAIM_WINDOW: "the window for claiming has closed",
    GapKind.MISSING_CERTIFICATE_OF_ORIGIN: "the scheme needs one and it is not held",
    GapKind.DESTINATION_MISMATCH: "the two documents disagree on the destination",
}
