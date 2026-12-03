"""What the reader sees.

A report that says what the tool found and does not say two
contradictory things at once.
"""

from __future__ import annotations

from crw.engine import (
    risk_counts,
    total_exposure,
    total_reconstruction,
    worst_severity,
)
from crw.model import EntryAssessment, Policy, RiskKind, Severity


def _money(value: float) -> str:
    """A figure, to the cent."""
    return f"{value:,.2f}"


def _by_severity(
    assessments: tuple[EntryAssessment, ...],
) -> list[EntryAssessment]:
    """The entries, worst first.

    Within one severity the biggest exposure comes first, because that
    is the one the reader should open.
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
            -assessment.exposure,
            assessment.entry.entry_number,
        ),
    )


def render_book(assessments: tuple[EntryAssessment, ...]) -> str:
    """The book at the top of the page."""
    lines: list[str] = ["RECORD RETENTION EXPOSURE"]

    entry_count = len(assessments)
    exposed = sum(
        1 for assessment in assessments if not assessment.defensible
    )
    lines.append("")
    lines.append(f"  {entry_count} entries in the book")
    lines.append(f"  {exposed} of them cannot be defended as they stand")
    lines.append(f"  the worst of them is {worst_severity(assessments).value}")
    lines.append(
        f"  {_money(total_exposure(assessments))} is at risk if the authority "
        f"asks for the records and they are not there"
    )
    lines.append(
        f"  {_money(total_reconstruction(assessments))} is what it would cost to "
        f"put the missing records back"
    )

    counts = risk_counts(assessments)
    lines.append("")
    lines.append("WHAT NEEDS ATTENTION")
    for assessment in _by_severity(assessments):
        if not assessment.risks:
            continue
        kinds = ", ".join(risk.kind.value for risk in assessment.risks)
        # The figure on this row is the money at stake, because that is
        # what the severity follows. The duty on the entry is on the
        # entry's own block, where it belongs.
        at_stake = _money(assessment.exposure)
        lines.append(
            f"  {assessment.entry.entry_number}  {at_stake}  "
            f"{assessment.severity.value}  {kinds}"
        )

    lines.append("")
    lines.append("WHAT TO DO")
    for assessment in _by_severity(assessments):
        if not assessment.risks:
            continue
        lines.append(f"  {assessment.entry.entry_number}")
        for risk in assessment.risks:
            lines.append(f"    {risk.action_text}")

    lines.append("")
    lines.append("WHAT THE RISKS MEAN")
    for kind in RiskKind:
        lines.append(f"  {kind.value:<28} {_RISK_MEANINGS[kind]}")

    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.append("  critical     a lot of duty is behind this entry")
    lines.append("  high         a meaningful amount is behind this entry")
    lines.append("  medium       worth working towards")
    lines.append("  low          worth knowing, not worth the work")
    lines.append("  none         nothing here is wrong")

    return "\n".join(lines)


def render_entry(assessment: EntryAssessment, policy: Policy) -> list[str]:
    """One entry's block."""
    entry = assessment.entry
    lines: list[str] = [f"  {entry.entry_number}"]
    lines.append(f"    entered on         {entry.entered_on.isoformat()}")
    lines.append(f"    duty paid          {_money(assessment.duty_paid)}")
    lines.append(f"    days remaining     {assessment.days_remaining}")
    lines.append(f"    at risk            {_money(assessment.exposure)}")
    if assessment.reconstruction_cost > 0.0:
        lines.append(
            f"    to put it right    {_money(assessment.reconstruction_cost)}"
        )

    if assessment.risks:
        for risk in assessment.risks:
            lines.append(f"    risk                {risk.kind.value}")
            lines.append(f"      {risk.reason_text}")
            lines.append(f"      WHAT TO DO        {risk.action_text}")
    else:
        lines.append("    risk                none")

    return lines


def render_entries(
    assessments: tuple[EntryAssessment, ...],
    policy: Policy,
) -> str:
    """Every entry's block."""
    lines: list[str] = ["THE ENTRIES"]
    for assessment in _by_severity(assessments):
        lines.append("")
        lines.extend(render_entry(assessment, policy))
    return "\n".join(lines)


def render_report(
    assessments: tuple[EntryAssessment, ...],
    policy: Policy,
) -> str:
    """The whole page."""
    parts = [render_book(assessments), render_entries(assessments, policy)]
    return "\n\n".join(parts)


#: What each kind of risk means.
_RISK_MEANINGS = {
    RiskKind.RECORDS_MISSING: "the records for the entry are not on file",
    RiskKind.RULING_NOT_HELD: "the ruling the entry relied on is gone",
    RiskKind.NEAR_EXPIRY: "the records come out of time soon",
    RiskKind.EXPIRED: "the entry is out of time and cannot be challenged",
    RiskKind.ENTRY_OPEN: "the entry is still open",
}
