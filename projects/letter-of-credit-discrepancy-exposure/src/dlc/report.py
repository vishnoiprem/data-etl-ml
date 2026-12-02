"""What the reader sees.

A report that says what the tool found and does not say two
contradictory things at once.
"""

from __future__ import annotations

from dlc.engine import (
    discrepancy_counts,
    open_credit_count,
    total_exposure,
    total_waiver_cost,
    worst_severity,
)
from dlc.model import (
    CreditAssessment,
    DiscrepancyKind,
    Policy,
    Resolution,
    Severity,
)


def _money(value: float) -> str:
    """A figure, to the cent."""
    return f"{value:,.2f}"


def _by_severity(
    assessments: tuple[CreditAssessment, ...],
) -> list[CreditAssessment]:
    """The credits, worst first.

    Within one severity the biggest amount at stake comes first,
    because that is the one the reader should open.
    """
    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    return sorted(
        assessments,
        key=lambda assessment: (
            order[assessment.severity],
            -assessment.amount_at_stake,
            assessment.presentation.credit.credit_number,
        ),
    )


def _resolution_text(assessment: CreditAssessment) -> str:
    """What the business should do, in a few words."""
    if assessment.resolution is Resolution.DO_NOT_PRESENT:
        return "do not present it"
    if assessment.resolution is Resolution.PROCEED:
        return "present it as it is"
    if assessment.resolution is Resolution.WAIVE:
        return "get it waived"
    return "pay now"


def render_book(assessments: tuple[CreditAssessment, ...]) -> str:
    """The book at the top of the page."""
    lines: list[str] = ["LETTER OF CREDIT DISCREPANCY EXPOSURE"]

    credit_count = len(assessments)
    dead = sum(
        1 for assessment in assessments if not assessment.presentable
    )
    waive = sum(
        1 for assessment in assessments if assessment.resolution is Resolution.WAIVE
    )
    pay_now = sum(
        1 for assessment in assessments if assessment.resolution is Resolution.PAY_NOW
    )
    clean = sum(
        1 for assessment in assessments if assessment.resolution is Resolution.PROCEED
    )
    lines.append("")
    lines.append(f"  {credit_count} credits presented")
    lines.append(f"  {dead} of them cannot be presented at all")
    lines.append(f"  {waive} of them are worth getting waived")
    lines.append(f"  {pay_now} of them are cheaper to pay now")
    lines.append(f"  {clean} of them are clean")
    lines.append(f"  the worst of them is {worst_severity(assessments).value}")
    open_count = open_credit_count(assessments)
    lines.append(
        f"  {_money(total_exposure(assessments))} is what it costs to pay "
        f"the {open_count} discrepant credits straight away"
    )
    lines.append(
        f"  {_money(total_waiver_cost(assessments))} is what it costs to get "
        f"the same {open_count} credits' discrepancies waived instead"
    )

    counts = discrepancy_counts(assessments)
    found = ", ".join(
        f"{count} {kind.value}" for kind, count in counts.items() if count > 0
    )
    if found:
        lines.append(f"  the discrepancies on the book are: {found}")
    lines.append("")
    lines.append("WHAT NEEDS ATTENTION")
    for assessment in _by_severity(assessments):
        if not assessment.discrepancies:
            continue
        kinds = ", ".join(
            sorted({d.kind.value for d in assessment.discrepancies})
        )
        lines.append(
            f"  {assessment.presentation.credit.credit_number}  "
            f"{_money(assessment.amount_at_stake)}  "
            f"{assessment.severity.value}  "
            f"{_resolution_text(assessment)}  {kinds}"
        )

    lines.append("")
    lines.append("WHAT TO DO")
    for assessment in _by_severity(assessments):
        if not assessment.discrepancies:
            continue
        credit = assessment.presentation.credit
        lines.append(f"  {credit.credit_number}")
        lines.append(
            f"    {_resolution_text(assessment).capitalize()}."
        )
        for discrepancy in assessment.discrepancies:
            lines.append(f"      {discrepancy.reason_text}")
            lines.append(f"      WHAT TO DO        {discrepancy.action_text}")

    lines.append("")
    lines.append("WHAT THE DISCREPANCIES MEAN")
    for kind in DiscrepancyKind:
        lines.append(f"  {kind.value:<28} {_DISCREPANCY_MEANINGS[kind]}")

    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.append("  critical     a lot of money is behind this credit")
    lines.append("  high         a meaningful amount is behind this credit")
    lines.append("  medium       worth working towards")
    lines.append("  low          worth knowing, not worth the work")
    lines.append("  none         nothing here is wrong")

    return "\n".join(lines)


def render_credit(assessment: CreditAssessment, policy: Policy) -> list[str]:
    """One credit's block."""
    credit = assessment.presentation.credit
    lines: list[str] = [f"  {credit.credit_number}"]
    lines.append(f"    amount           {_money(credit.amount)}")
    if credit.goods_description:
        lines.append(f"    goods            {credit.goods_description}")
    lines.append(f"    expires          {credit.expiry.isoformat()}")
    lines.append(f"    latest shipment  {credit.latest_shipment.isoformat()}")
    lines.append(f"    presented on     {assessment.presentation.presented_on.isoformat()}")
    if assessment.presentation.shipped_on is not None:
        lines.append(
            f"    shipped on       "
            f"{assessment.presentation.shipped_on.isoformat()}"
        )
    lines.append(f"    discrepancies    {len(assessment.discrepancies)}")
    if assessment.presentable:
        lines.append(f"    pay now          {_money(assessment.pay_now_cost)}")
        lines.append(f"    get it waived    {_money(assessment.waiver_cost)}")
    else:
        # The credit cannot be presented, so there is no payment to
        # pull forward and no waiver to ask for. Printing the two
        # costs anyway would put two figures on a credit where neither
        # of the two things they price is available.
        lines.append("    pay now          not available, the credit cannot be presented")
        lines.append("    get it waived    not available, there is nothing to waive")
    lines.append(f"    verdict          {_resolution_text(assessment)}")

    if assessment.discrepancies:
        for discrepancy in assessment.discrepancies:
            lines.append(f"    discrepancy         {discrepancy.kind.value}")
            lines.append(f"      {discrepancy.reason_text}")
            lines.append(f"      WHAT TO DO        {discrepancy.action_text}")
    else:
        lines.append("    discrepancy         none")

    return lines


def render_credits(
    assessments: tuple[CreditAssessment, ...],
    policy: Policy,
) -> str:
    """Every credit's block."""
    lines: list[str] = ["THE CREDITS"]
    for assessment in _by_severity(assessments):
        lines.append("")
        lines.extend(render_credit(assessment, policy))
    return "\n".join(lines)


def render_report(
    assessments: tuple[CreditAssessment, ...],
    policy: Policy,
) -> str:
    """The whole page."""
    parts = [render_book(assessments), render_credits(assessments, policy)]
    return "\n\n".join(parts)


#: What each kind of discrepancy means.
_DISCREPANCY_MEANINGS = {
    DiscrepancyKind.MISSING_DOCUMENT: "a document the credit calls for was not presented",
    DiscrepancyKind.MISMATCH: "a document says something other than what the credit says",
    DiscrepancyKind.EXPIRED: "the documents were presented after the credit expired",
    DiscrepancyKind.LATE_SHIPMENT: "the goods shipped after the credit's last date",
}
