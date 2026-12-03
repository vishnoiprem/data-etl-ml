"""What the reader sees.

A report that says what the tool found and does not say two
contradictory things at once.

The report has to be careful about one thing above all others: the
recoverable money and the money that must not be paid are two
different numbers, and they are never added together into one figure
that pretends to be either. The headline says both, and says how many
change orders each covers.
"""

from __future__ import annotations

from cho.engine import (
    clean_count,
    finding_counts,
    payable_count,
    total_at_stake,
    total_contested,
    total_not_payable,
    total_overpaid,
    total_recoverable,
    worst_severity,
)
from cho.model import (
    ChangeAssessment,
    FindingKind,
    Payability,
    Policy,
    Severity,
    Verdict,
)

#: The severities, worst first.
_SEVERITY_ORDER = {
    Severity.CRITICAL: 0,
    Severity.HIGH: 1,
    Severity.MEDIUM: 2,
    Severity.LOW: 3,
    Severity.NONE: 4,
}


def _money(value: float) -> str:
    """A figure, to the cent."""
    return f"{value:,.2f}"


def _by_severity(
    assessments: tuple[ChangeAssessment, ...],
) -> list[ChangeAssessment]:
    """The change orders, worst first.

    Within one severity the biggest amount at stake comes first,
    because that is the one the reader should open.
    """
    return sorted(
        assessments,
        key=lambda assessment: (
            _SEVERITY_ORDER[assessment.severity],
            -assessment.amount_at_stake,
            assessment.change_order.co_id,
        ),
    )


def _verdict_text(assessment: ChangeAssessment) -> str:
    """What the business should do, in a few words."""
    return assessment.verdict.value


def render_book(assessments: tuple[ChangeAssessment, ...]) -> str:
    """The book at the top of the page."""
    lines: list[str] = ["CONSTRUCTION CHANGE ORDER VALIDATOR"]

    co_count = len(assessments)
    payable = payable_count(assessments)
    unauthorised = sum(
        1
        for assessment in assessments
        if assessment.payability is Payability.NOT_PAYABLE
    )
    claims = sum(
        1
        for assessment in assessments
        if assessment.payability is Payability.A_CLAIM
    )
    paid = sum(
        1
        for assessment in assessments
        if assessment.payability is Payability.ALREADY_PAID
    )
    clean = clean_count(assessments)

    lines.append("")
    lines.append(f"  {co_count} change orders on the contract")
    lines.append(f"  {payable} of them are authorised and payable")
    lines.append(f"  {unauthorised} of them have no written authorisation")
    lines.append(f"  {claims} of them were raised after completion")
    lines.append(f"  {paid} of them have already been paid")
    lines.append(f"  {clean} of them are clean")
    lines.append(f"  the worst of them is {worst_severity(assessments).value}")

    recoverable = total_recoverable(assessments)
    not_payable = total_not_payable(assessments)
    contested = total_contested(assessments)
    at_stake = total_at_stake(assessments)
    overpaid = total_overpaid(assessments)

    lines.append(
        f"  {_money(recoverable)} is what the owner can recover from the "
        f"{co_count} change orders"
    )
    lines.append(
        f"  {_money(not_payable)} is what must not be paid on the "
        f"{co_count} change orders"
    )
    lines.append(
        f"  {_money(contested)} is what has to be settled as a claim on "
        f"the {co_count} change orders"
    )
    lines.append(
        f"  {_money(at_stake)} is what is at stake across the "
        f"{co_count} change orders"
    )
    if overpaid > 0.0:
        lines.append(
            f"  {_money(overpaid)} has already been over-charged and paid, "
            f"and cannot be recovered"
        )

    counts = finding_counts(assessments)
    found = ", ".join(
        f"{count} {kind.value}" for kind, count in counts.items() if count > 0
    )
    if found:
        lines.append(f"  the findings on the book are: {found}")
    lines.append("")
    lines.append("WHAT NEEDS ATTENTION")
    for assessment in _by_severity(assessments):
        if not assessment.findings:
            continue
        if assessment.payability is Payability.ALREADY_PAID:
            # The money has gone and there is no decision left to make
            # about it. It is not in the list because there is nothing
            # for the reader to do here; the overcharge is in the
            # totals above and in the change order's own block.
            continue
        kinds = ", ".join(
            sorted({finding.kind.value for finding in assessment.findings})
        )
        lines.append(
            f"  {assessment.change_order.co_id}  "
            f"{_money(assessment.amount_at_stake)}  "
            f"{assessment.severity.value}  "
            f"{_verdict_text(assessment)}  {kinds}"
        )

    lines.append("")
    lines.append("WHAT TO DO")
    for assessment in _by_severity(assessments):
        if not assessment.findings:
            continue
        if assessment.payability is Payability.ALREADY_PAID:
            # There is no action left on a change that has been paid.
            # The owner cannot strike a markup off money that has
            # already gone, so telling them to would be advice that
            # cannot be followed.
            continue
        lines.append(f"  {assessment.change_order.co_id}")
        lines.append(f"    {_verdict_text(assessment).capitalize()}.")
        for finding in assessment.findings:
            lines.append(f"      {finding.reason_text}")
            lines.append(f"      WHAT TO DO        {finding.action_text}")

    lines.append("")
    lines.append("WHAT THE FINDINGS MEAN")
    for kind in FindingKind:
        lines.append(f"  {kind.value:<28} {_FINDING_MEANINGS[kind]}")

    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.append("  critical     a lot of money is at stake on this change order")
    lines.append("  high         a meaningful amount is at stake")
    lines.append("  medium       worth working towards")
    lines.append("  low          worth knowing, not worth the work")
    lines.append("  none         nothing here is wrong")

    return "\n".join(lines)


def render_change_order(
    assessment: ChangeAssessment,
    policy: Policy,
) -> list[str]:
    """One change order's block."""
    change_order = assessment.change_order
    lines: list[str] = [f"  {change_order.co_id}"]
    lines.append(f"    description      {change_order.description}")
    lines.append(f"    category         {change_order.category.name}")
    lines.append(f"    status           {change_order.status.value}")
    lines.append(f"    submitted on     {change_order.submitted_on.isoformat()}")
    lines.append(
        f"    authorised by    {change_order.authorised_by or 'nobody'}"
    )
    lines.append(f"    priced as        {'lump sum' if change_order.is_lump_sum else 'rates'}")
    lines.append(f"    findings         {len(assessment.findings)}")
    lines.append(f"    can be paid      {assessment.payability.value.replace('_', ' ')}")
    lines.append(f"    recoverable      {_money(assessment.recoverable)}")
    lines.append(f"    must not be paid {_money(assessment.not_payable)}")
    lines.append(f"    settled as claim {_money(assessment.contested)}")
    if assessment.paid_amount > 0.0:
        lines.append(f"    already paid     {_money(assessment.paid_amount)}")
    if assessment.overpaid > 0.0:
        lines.append(f"    overpaid         {_money(assessment.overpaid)}")
    lines.append(f"    at stake         {_money(assessment.amount_at_stake)}")
    lines.append(f"    verdict          {_verdict_text(assessment)}")

    if assessment.findings:
        for finding in assessment.findings:
            lines.append(f"    finding            {finding.kind.value}")
            lines.append(f"      {finding.reason_text}")
            lines.append(f"      WHAT TO DO        {finding.action_text}")
    else:
        lines.append("    finding            none")

    return lines


def render_change_orders(
    assessments: tuple[ChangeAssessment, ...],
    policy: Policy,
) -> str:
    """Every change order's block."""
    lines: list[str] = ["THE CHANGE ORDERS"]
    for assessment in _by_severity(assessments):
        lines.append("")
        lines.extend(render_change_order(assessment, policy))
    return "\n".join(lines)


def render_report(
    assessments: tuple[ChangeAssessment, ...],
    policy: Policy,
) -> str:
    """The whole page."""
    parts = [render_book(assessments), render_change_orders(assessments, policy)]
    return "\n\n".join(parts)


#: What each kind of finding means.
_FINDING_MEANINGS = {
    FindingKind.EXCESS_MARKUP: "the markup on the change is above what the contract allows",
    FindingKind.DUPLICATE_SCOPE: "the change repeats scope the contract already pays for",
    FindingKind.NOT_AUTHORISED: "no owner has authorised the change in writing, so it is not payable",
    FindingKind.ABOVE_CONTRACT_RATE: "the change is priced above the contract's own unit rates",
    FindingKind.ABOVE_CEILING: "the negotiated rate is above the ceiling the contract allows",
    FindingKind.SAVING_NOT_SHARED: "a saving below the contract's rate was kept by the contractor",
    FindingKind.AFTER_COMPLETION: "the change was raised after the contract was complete",
    FindingKind.EXECUTED_UNAUTHORISED: "the work was done before the change was authorised",
    FindingKind.WRONG_CONTRACT: "the change order names a different contract",
}
