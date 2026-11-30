"""The reports.

A chargeback analyst reads one of these per dispute, usually under time
pressure, usually with several open at once. So the report puts the
decision first, the deadline second, and the paperwork last.
"""

from __future__ import annotations

from .model import (
    Assessment,
    DefencePolicy,
    Dispute,
    Outcome,
)


#: The currencies the model knows about, and their minor units.
#:
#: Most currencies have two decimal places. The ones that do not --
#: the Japanese yen, for one -- are whole amounts and are printed as
#: one.
DECIMAL_PLACES: dict[str, int] = {
    "GBP": 2,
    "EUR": 2,
    "USD": 2,
    "JPY": 0,
}


def _money(amount: float, currency: str) -> str:
    """An amount with the currency's own minor unit."""
    decimals = DECIMAL_PLACES.get(currency, 2)
    return f"{amount:,.{decimals}f}"


#: How wide the report is.
WIDTH = 78


def _wrap(text: str, bullet: str = "- ", width: int = WIDTH) -> list[str]:
    """Wrap a sentence to the report's width.

    The explanations are sentences and have to be readable, so they are
    wrapped rather than truncated. A truncated explanation is worse than
    no explanation, because it looks like a complete one.

    The first line carries the bullet, and the lines under it are
    indented to the same place, so a wrapped bullet still reads as one
    item.
    """
    marker = f"  {bullet}"
    hanging = " " * len(marker)
    words = text.split()
    lines: list[str] = []
    current = marker
    for word in words:
        candidate = f"{current} {word}" if current != marker else f"{current}{word}"
        if len(candidate) > width and current != marker:
            lines.append(current)
            current = f"{hanging}{word}"
        else:
            current = candidate
    if current != marker:
        lines.append(current)
    return lines


def _deadline_line(dispute: Dispute) -> str:
    """The deadline, said the way an analyst needs it."""
    remaining = dispute.days_remaining
    if dispute.deadline_passed:
        return f"  Deadline                 {dispute.respond_by.isoformat()}  PASSED"
    if remaining == 0:
        return f"  Deadline                 {dispute.respond_by.isoformat()}  TODAY"
    if remaining == 1:
        return f"  Deadline                 {dispute.respond_by.isoformat()}  1 day left"
    return (
        f"  Deadline                 {dispute.respond_by.isoformat()}"
        f"  {remaining} days left"
    )


def render_assessment(assessment: Assessment) -> str:
    """The report for one dispute."""
    dispute = assessment.dispute
    lines: list[str] = []
    lines.append("=" * 78)
    lines.append("  CHARGEBACK DISPUTE")
    lines.append(
        f"  {dispute.dispute_id} -- {_money(dispute.amount, dispute.currency)} "
        f"from {dispute.cardholder_name}"
    )
    lines.append("=" * 78)
    lines.append("")
    lines.append("-" * 78)
    lines.append("  THE DECISION")
    lines.append("-" * 78)
    lines.append(f"  Action                   {assessment.outcome.label}")
    lines.append(f"  Reason code              {dispute.reason_code.label}")
    lines.append(f"  Order                    {dispute.order_id}")
    lines.append(f"  Merchant                 {dispute.merchant_name}")
    lines.append(f"  Raised on                {dispute.raised_on.isoformat()}")
    lines.append(_deadline_line(dispute))
    lines.append(
        f"  Evidence pack            {assessment.strength} of "
        f"{assessment.max_strength} points"
    )
    if assessment.evidence_complete:
        lines.append("  Pack status              Complete, ready to file")
    else:
        lines.append(
            f"  Pack status              Incomplete, {len(assessment.gaps)} gap(s)"
        )
    lines.append(
        f"  Expected gain            {_money(assessment.expected_gain, dispute.currency)}"
    )
    if assessment.outcome is Outcome.ACCEPT_LOSS:
        lines.append(
            f"  Evidence in the pack     {assessment.strength} of "
            f"{assessment.max_strength} points, and it will not be filed"
        )
    lines.append("")

    if assessment.outcome.needs_work or assessment.outcome is Outcome.FILE:
        lines.append("-" * 78)
        lines.append("  THE EVIDENCE IN THE PACK")
        lines.append("-" * 78)
        if assessment.accepted:
            for item in assessment.accepted:
                lines.append(
                    f"  {item.quality.label:<9} {item.evidence_type.label:<32}"
                    f"{item.collected_on.isoformat()}"
                )
                lines.append(f"            {item.description}")
        else:
            lines.append("  Nothing has been collected yet.")
        lines.append("")

    if assessment.gaps and assessment.is_worth_fighting:
        lines.append("-" * 78)
        lines.append("  WHAT IS MISSING")
        lines.append("-" * 78)
        for gap in assessment.gaps:
            lines.extend(_wrap(gap))
        lines.append("")

    if assessment.unusable:
        lines.append("-" * 78)
        lines.append("  EVIDENCE THAT DOES NOT COUNT")
        lines.append("-" * 78)
        for note in assessment.unusable:
            lines.extend(_wrap(note))
        lines.append("")

    lines.append("-" * 78)
    lines.append("  WHY")
    lines.append("-" * 78)
    for reason in assessment.reasons:
        lines.extend(_wrap(reason))
    lines.append("")
    lines.append("=" * 78)
    lines.append("")
    return "\n".join(lines)


def render_queue(
    assessments: tuple[Assessment, ...], policy: DefencePolicy | None = None
) -> str:
    """The whole book, ordered by what needs attention first.

    The policy is optional. When it is given, the disputes close to
    their deadline are marked, so the analyst can see at a glance which
    ones cannot wait.
    """
    lines: list[str] = []
    lines.append("=" * 78)
    lines.append("  CHARGEBACK BOOK")
    lines.append(f"  {len(assessments)} dispute(s)")
    lines.append("=" * 78)
    lines.append("")
    lines.append(
        f"  {'ID':<12}{'AMOUNT':>14}  {'DEADLINE':<12}{'DAYS':>5}  "
        f"{'PACK':>6}  ACTION"
    )
    lines.append("  " + "-" * 74)

    def sort_key(assessment: Assessment) -> tuple:
        # The ones being fought come first, and among those the ones
        # closest to their deadline. A dispute due in two days with a
        # ready pack has to be above one due in thirty days that is
        # missing evidence, whatever the outcome is.
        order = {
            Outcome.GATHER_EVIDENCE: 0,
            Outcome.FILE: 0,
            Outcome.ACCEPT_LOSS: 1,
            Outcome.EXPIRED: 2,
        }
        return (
            order[assessment.outcome],
            assessment.dispute.days_remaining,
            -assessment.dispute.amount,
        )

    for assessment in sorted(assessments, key=sort_key):
        dispute = assessment.dispute
        days = dispute.days_remaining
        if dispute.deadline_passed:
            days_text = "PASSED"
        elif days == 0:
            days_text = "TODAY"
        else:
            days_text = str(days)
            if policy is not None and assessment.is_urgent(policy):
                days_text += "!"
        pack = f"{assessment.strength}/{assessment.max_strength}"
        lines.append(
            f"  {dispute.dispute_id:<12}"
            f"{_money(dispute.amount, dispute.currency):>14}  "
            f"{dispute.respond_by.isoformat():<12}{days_text:>5}  "
            f"{pack:>6}  {assessment.outcome.label}"
        )

    lines.append("")
    total = sum(a.dispute.amount for a in assessments)
    defended = sum(a.dispute.amount for a in assessments if a.is_worth_fighting)
    at_risk = sum(
        a.dispute.amount
        for a in assessments
        if a.outcome is Outcome.GATHER_EVIDENCE
    )
    if policy is not None:
        lines.append(
            f"  A ! on the days left means the deadline is inside "
            f"{policy.urgent_within_days} business days."
        )
    lines.append(f"  Total disputed            {_money(total, 'GBP')}")
    lines.append(f"  Worth defending           {_money(defended, 'GBP')}")
    lines.append(f"  Still missing evidence    {_money(at_risk, 'GBP')}")
    lines.append("")
    lines.append("=" * 78)
    lines.append("")
    return "\n".join(lines)
