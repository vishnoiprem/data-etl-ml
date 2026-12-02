"""What the reader sees.

A report that says what the tool found and does not say two
contradictory things at once.
"""

from __future__ import annotations

from pac.engine import (
    risk_counts,
    total_exposure,
    total_self_audit_cost,
    worst_severity,
)
from pac.model import EntryAssessment, Policy, RiskKind, Severity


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
    lines: list[str] = ["POST-CLEARANCE AUDIT EXPOSURE"]

    entry_count = len(assessments)
    exposed = sum(
        1
        for assessment in assessments
        if assessment.exposure > 0.0
    )
    worth = sum(
        1 for assessment in assessments if assessment.worth_self_auditing
    )
    lines.append("")
    lines.append(f"  {entry_count} entries in the book")
    lines.append(f"  {exposed} of them are exposed to an audit")
    lines.append(
        f"  {worth} of them are worth auditing before the authority does"
    )
    lines.append(f"  the worst of them is {worst_severity(assessments).value}")
    lines.append(
        f"  {_money(total_exposure(assessments))} is at risk if the authority "
        f"audits the exposed entries and finds the errors"
    )
    lines.append(
        f"  {_money(total_self_audit_cost(assessments))} is what it would cost "
        f"to audit those entries first"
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
        verdict = "audit it yourself" if assessment.worth_self_auditing else "wait"
        lines.append(
            f"  {assessment.entry.entry_number}  {at_stake}  "
            f"{assessment.severity.value}  {verdict}  {kinds}"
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
    lines.append(f"    released on       {entry.released_on.isoformat()}")
    lines.append(f"    duty paid         {_money(assessment.duty_paid)}")
    lines.append(f"    days remaining    {assessment.days_remaining}")
    lines.append(f"    at risk           {_money(assessment.exposure)}")
    if assessment.shortfall > 0.0:
        lines.append(f"    duty owed         {_money(assessment.shortfall)}")
    if assessment.excess > 0.0:
        lines.append(f"    duty recoverable  {_money(assessment.excess)}")
    if assessment.risks:
        # The cost of looking is only worth printing on an entry where
        # there is something to look for and looking is a choice.
        if assessment.exposure > 0.0:
            lines.append(
                f"    to look yourself  {_money(assessment.self_audit_cost)}"
            )
            lines.append(
                f"    penalty avoided   {_money(assessment.penalty_avoided)}"
            )
            if assessment.worth_self_auditing:
                lines.append("    verdict           audit it yourself")
            else:
                lines.append("    verdict           wait")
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
    RiskKind.VALUE_UNDERSTATED: "the value declared was too low, so duty is owed",
    RiskKind.VALUE_OVERSTATED: "the value declared was too high, so duty is owed back",
    RiskKind.PREFERENCE_NOT_ENTITLED: "the entry claimed a preference it did not have",
    RiskKind.SPLIT_SHIPMENT: "the entry was split to get under a threshold",
    RiskKind.ALREADY_AUDITED: "the authority has already audited this entry",
    RiskKind.OUT_OF_WINDOW: "the entry is out of time and cannot be re-assessed",
}
