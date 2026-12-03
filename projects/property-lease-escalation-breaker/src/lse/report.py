"""What the reader sees.

A report that says what the tool found and does not say two
contradictory things at once. The two money totals are the case in
point: what the landlord has taken back and what the business owes are
different books, and they are never added into one figure.
"""

from __future__ import annotations

from lse.engine import (
    difference_counts,
    overcharged_count,
    total_overcharged,
    total_undercharged,
    undercharged_count,
    worst_severity,
)
from lse.model import (
    DifferenceKind,
    LeaseAssessment,
    Policy,
    Severity,
    Verdict,
)


def _money(value: float) -> str:
    """A figure, to the cent."""
    return f"{value:,.2f}"


def _plural(count: int, word: str) -> str:
    """A count and a word, with the word made plural where it should be."""
    if count == 1:
        return f"{count} {word}"
    return f"{count} {word}s"


def _by_severity(
    assessments: tuple[LeaseAssessment, ...],
) -> list[LeaseAssessment]:
    """The leases, worst first.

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
            assessment.lease.lease_id,
        ),
    )


def _verdict_text(assessment: LeaseAssessment) -> str:
    """What the business should do, in a few words."""
    if assessment.verdict is Verdict.CLOSED:
        return "the lease has ended"
    if assessment.verdict is Verdict.CORRECT_THE_SCHEDULE:
        return "correct the schedule"
    if assessment.verdict is Verdict.DISPUTE:
        return "claim it back"
    if assessment.verdict is Verdict.DISPUTE_THE_HEAD_TENANT:
        return "take it up with the head tenant"
    if assessment.verdict is Verdict.PLAN_FOR_SHORTFALL:
        return "plan for the shortfall"
    if assessment.verdict is Verdict.AGREE_THE_READING:
        return "agree the index reading"
    if assessment.verdict is Verdict.WAIT_FOR_REVIEW:
        return "wait for the review"
    return "accept it"


def render_book(assessments: tuple[LeaseAssessment, ...]) -> str:
    """The book at the top of the page."""
    lines: list[str] = ["PROPERTY LEASE ESCALATION BREAKER"]

    lease_count = len(assessments)
    dispute = sum(
        1
        for assessment in assessments
        if assessment.verdict
        in (Verdict.DISPUTE, Verdict.DISPUTE_THE_HEAD_TENANT)
    )
    shortfall = sum(
        1
        for assessment in assessments
        if assessment.verdict is Verdict.PLAN_FOR_SHORTFALL
    )
    schedule = sum(
        1
        for assessment in assessments
        if assessment.verdict is Verdict.CORRECT_THE_SCHEDULE
    )
    waiting = sum(
        1 for assessment in assessments if assessment.verdict is Verdict.WAIT_FOR_REVIEW
    )
    closed = sum(
        1 for assessment in assessments if assessment.verdict is Verdict.CLOSED
    )
    clean = sum(
        1 for assessment in assessments if assessment.verdict is Verdict.ACCEPT
    )
    lines.append("")
    lines.append(f"  {lease_count} leases reviewed")
    lines.append(f"  {dispute} of them are being over-charged")
    lines.append(f"  {shortfall} of them have a shortfall the business owes")
    lines.append(f"  {schedule} of them have a schedule that is wrong")
    lines.append(f"  {waiting} of them have not reached their review date")
    lines.append(f"  {closed} of them have ended")
    lines.append(f"  {clean} of them are clean")
    lines.append(f"  the worst of them is {worst_severity(assessments).value}")
    lines.append(
        f"  {_money(total_overcharged(assessments))} is what the landlords "
        f"have over-charged across the "
        f"{_plural(overcharged_count(assessments), 'lease')} where it "
        f"happened"
    )
    lines.append(
        f"  {_money(total_undercharged(assessments))} is what the business "
        f"owes across the "
        f"{_plural(undercharged_count(assessments), 'lease')} where the "
        f"landlord charged less than the lease allows or has not billed "
        f"the rent at all"
    )

    counts = difference_counts(assessments)
    found = ", ".join(
        f"{count} {kind.value}" for kind, count in counts.items() if count > 0
    )
    if found:
        lines.append(f"  the differences on the book are: {found}")
    lines.append("")
    lines.append("WHAT NEEDS ATTENTION")
    for assessment in _by_severity(assessments):
        if not assessment.findings:
            continue
        kinds = ", ".join(
            sorted({finding.kind.value for finding in assessment.findings})
        )
        lines.append(
            f"  {assessment.lease.lease_id}  "
            f"{_money(assessment.amount_at_stake)}  "
            f"{assessment.severity.value}  "
            f"{_verdict_text(assessment)}  {kinds}"
        )

    lines.append("")
    lines.append("WHAT TO DO")
    for assessment in _by_severity(assessments):
        if not assessment.findings:
            continue
        lines.append(f"  {assessment.lease.lease_id}")
        lines.append(f"    {_verdict_text(assessment).capitalize()}.")
        for finding in assessment.findings:
            lines.append(f"      {finding.reason_text}")
            if finding.alternative_amount is not None:
                lines.append(
                    f"      The tenant was entitled to argue for "
                    f"{_money(finding.alternative_amount)}."
                )
            lines.append(f"      WHAT TO DO        {finding.action_text}")

    lines.append("")
    lines.append("WHAT THE DIFFERENCES MEAN")
    for kind in DifferenceKind:
        lines.append(f"  {kind.value:<28} {_DIFFERENCE_MEANINGS[kind]}")

    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.append("  critical     a lot of money is behind this lease")
    lines.append("  high         a meaningful amount is behind this lease")
    lines.append("  medium       worth working towards")
    lines.append("  low          worth knowing, not worth the work")
    lines.append("  none         nothing here is wrong")

    return "\n".join(lines)


def render_lease(assessment: LeaseAssessment, policy: Policy) -> list[str]:
    """One lease's block."""
    lease = assessment.lease
    lines: list[str] = [f"  {lease.lease_id}"]
    lines.append(f"    landlord        {lease.landlord}")
    lines.append(f"    property        {lease.property}")
    lines.append(f"    term            {lease.start_date.isoformat()} to {lease.end_date.isoformat()}")
    lines.append(f"    base rent       {_money(lease.base_rent)} a year")
    lines.append(f"    service charge  {_money(lease.service_charge)} a year")
    lines.append(f"    rent free       {lease.rent_free_months} months")
    lines.append(f"    escalation      {lease.escalation_type.value}")
    lines.append(f"    differences     {len(assessment.findings)}")
    lines.append(f"    over-charged    {_money(assessment.overcharged)}")
    lines.append(f"    shortfall       {_money(assessment.undercharged)}")
    lines.append(f"    at stake        {_money(assessment.amount_at_stake)}")
    lines.append(f"    verdict         {_verdict_text(assessment)}")

    if assessment.findings:
        for finding in assessment.findings:
            lines.append(f"    difference         {finding.kind.value}")
            if finding.amount > 0.0:
                lines.append(
                    f"    amount             {_money(finding.amount)}"
                )
                lines.append(
                    f"    months             {finding.months_affected}"
                )
            lines.append(f"      {finding.reason_text}")
            if finding.alternative_amount is not None:
                lines.append(
                    f"      The tenant was entitled to argue for "
                    f"{_money(finding.alternative_amount)} a month."
                )
            lines.append(f"      WHAT TO DO        {finding.action_text}")
    else:
        lines.append("    difference         none")

    return lines


def render_leases(
    assessments: tuple[LeaseAssessment, ...],
    policy: Policy,
) -> str:
    """Every lease's block."""
    lines: list[str] = ["THE LEASES"]
    for assessment in _by_severity(assessments):
        lines.append("")
        lines.extend(render_lease(assessment, policy))
    return "\n".join(lines)


def render_report(
    assessments: tuple[LeaseAssessment, ...],
    policy: Policy,
) -> str:
    """The whole page."""
    parts = [render_book(assessments), render_leases(assessments, policy)]
    return "\n\n".join(parts)


#: What each kind of difference means.
_DIFFERENCE_MEANINGS = {
    DifferenceKind.OVER_CHARGED: "the landlord has charged more than the lease allows",
    DifferenceKind.UNDER_CHARGED: "the landlord has charged less than the lease allows",
    DifferenceKind.NOT_BILLED: "the landlord has not billed the base rent for that month",
    DifferenceKind.SCHEDULE_FAULT: "the schedule itself is built wrongly",
    DifferenceKind.GREATER_OF_CHOSEN: "the lease offered a choice and the landlord took the greater figure",
}
