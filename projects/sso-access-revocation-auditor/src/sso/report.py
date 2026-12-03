"""What the reader sees.

A report that says who still has access they should not have, what it
is worth, and what to do about it. No jargon, and no figure on the
page that the tool cannot defend.
"""

from __future__ import annotations

from sso.engine import (
    finding_counts,
    flagged_row_count,
    incident_row_count,
    total_cost,
    total_exposure,
    total_incident_cost,
    total_personal_route_cost,
    worst_severity,
)
from sso.model import (
    Assessment,
    FindingKind,
    Policy,
    Severity,
    Verdict,
)


def _money(value: float) -> str:
    """A figure, to the cent."""
    return f"{value:,.2f}"


def _by_severity(
    assessments: tuple[Assessment, ...],
) -> list[Assessment]:
    """The rows, worst first.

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
            assessment.reference,
        ),
    )


def _verdict_text(assessment: Assessment) -> str:
    """What the business should do, in a few words."""
    if assessment.verdict is Verdict.CLEAN:
        return "nothing to do"
    if assessment.verdict is Verdict.DISABLE_ACCOUNT:
        return "disable the account"
    if assessment.verdict is Verdict.INVESTIGATE_LATE:
        return "look into it"
    if assessment.verdict is Verdict.CLEAR_PERSONAL_ROUTE:
        return "clear the personal route"
    return "give it an owner"


def render_book(assessments: tuple[Assessment, ...]) -> str:
    """The book at the top of the page."""
    lines: list[str] = ["SSO ACCESS REVOCATION AUDIT"]

    row_count = len(assessments)
    leaver_count = sum(1 for a in assessments if a.leaver is not None)
    flagged = flagged_row_count(assessments)
    clean = row_count - flagged
    incidents = incident_row_count(assessments)
    lines.append("")
    lines.append(f"  {row_count} rows on the book, {leaver_count} of them leavers")
    lines.append(f"  {flagged} of them still have access they should not have")
    lines.append(f"  {incidents} of them used that access after they left")
    lines.append(f"  {clean} of them are clean")
    lines.append(f"  the worst of them is {worst_severity(assessments).value}")
    lines.append(
        f"  {_money(total_exposure(assessments))} is what the still-open "
        f"accounts on the {flagged} flagged rows are expected to cost"
    )
    lines.append(
        f"  {_money(total_incident_cost(assessments))} is what it costs to "
        f"deal with the {incidents} incidents on the same rows"
    )
    lines.append(
        f"  {_money(total_personal_route_cost(assessments))} is what it "
        f"costs to clear the personal reset routes"
    )
    lines.append(
        f"  {_money(total_cost(assessments))} is what the whole book costs"
    )

    counts = finding_counts(assessments)
    found = ", ".join(
        f"{count} {kind.value}" for kind, count in counts.items() if count > 0
    )
    if found:
        lines.append(f"  the exceptions on the book are: {found}")
    lines.append("")
    lines.append("WHAT NEEDS ATTENTION")
    for assessment in _by_severity(assessments):
        if not assessment.findings and not assessment.had_incident:
            continue
        kinds = ", ".join(
            sorted({finding.kind.value for finding in assessment.findings})
        )
        if assessment.had_incident and "incident" not in kinds:
            kinds = ", ".join(filter(None, (kinds, "incident")))
        lines.append(
            f"  {assessment.reference}  "
            f"{_money(assessment.amount_at_stake)}  "
            f"{assessment.severity.value}  "
            f"{_verdict_text(assessment)}  {kinds}"
        )

    lines.append("")
    lines.append("WHAT TO DO")
    for assessment in _by_severity(assessments):
        if not assessment.findings and not assessment.had_incident:
            continue
        lines.append(f"  {assessment.reference}  {assessment.name}")
        lines.append(f"    {_verdict_text(assessment).capitalize()}.")
        for finding in assessment.findings:
            lines.append(f"      {finding.reason_text}")
            lines.append(f"      WHAT TO DO        {finding.action_text}")
        if assessment.had_incident:
            lines.append(
                "      The account was used after the last working day, so "
                "this is an incident and not only an exposure."
            )
            lines.append(
                "      WHAT TO DO        Look at what was done on the account "
                "after it should have been closed, and report it as an "
                "incident."
            )

    lines.append("")
    lines.append("WHAT THE EXCEPTIONS MEAN")
    for kind in FindingKind:
        lines.append(f"  {kind.value:<28} {_FINDING_MEANINGS[kind]}")

    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.append("  critical     a lot of money is behind this row")
    lines.append("  high         a meaningful amount is behind this row")
    lines.append("  medium       worth working towards")
    lines.append("  low          worth knowing, not worth the work")
    lines.append("  none         nothing here is wrong")

    return "\n".join(lines)


def render_row(assessment: Assessment, policy: Policy) -> list[str]:
    """One row's block."""
    lines: list[str] = [f"  {assessment.reference}  {assessment.name}"]
    if assessment.employee is not None:
        lines.append(f"    role            {assessment.employee.role}")
        lines.append(f"    department      {assessment.employee.department}")
        lines.append(f"    system role     {assessment.employee.system_role.value}")
    if assessment.leaver is not None:
        leaver = assessment.leaver
        lines.append(f"    last working day {leaver.last_working_day.isoformat()}")
        lines.append(f"    left as         {leaver.termination_type.value}")
    if assessment.account is not None:
        lines.append(f"    system          {assessment.account.system}")
        lines.append(f"    privilege       {assessment.account.privilege_level.value}")
    lines.append(f"    exceptions      {len(assessment.findings)}")
    lines.append(f"    used after left {'yes' if assessment.had_incident else 'no'}")
    lines.append(f"    open exposure   {_money(assessment.exposure_cost)}")
    lines.append(f"    incident cost   {_money(assessment.incident_cost)}")
    lines.append(f"    personal route  {_money(assessment.personal_route_cost)}")
    lines.append(f"    at stake        {_money(assessment.amount_at_stake)}")
    lines.append(f"    verdict         {_verdict_text(assessment)}")

    if assessment.findings:
        for finding in assessment.findings:
            lines.append(f"    exception         {finding.kind.value}")
            lines.append(f"      {finding.reason_text}")
            lines.append(f"      WHAT TO DO        {finding.action_text}")
    else:
        lines.append("    exception         none")

    return lines


def render_rows(
    assessments: tuple[Assessment, ...],
    policy: Policy,
) -> str:
    """Every row's block."""
    lines: list[str] = ["THE ROWS"]
    for assessment in _by_severity(assessments):
        lines.append("")
        lines.extend(render_row(assessment, policy))
    return "\n".join(lines)


def render_report(
    assessments: tuple[Assessment, ...],
    policy: Policy,
) -> str:
    """The whole page."""
    parts = [render_book(assessments), render_rows(assessments, policy)]
    return "\n\n".join(parts)


#: What each kind of exception means.
_FINDING_MEANINGS = {
    FindingKind.STILL_OPEN: "the account should have been closed and never was",
    FindingKind.LATE_REVOCATION: "the account was closed, but after the deadline",
    FindingKind.PAYROLL_CUTOFF_BREACH: "a finance leaver's account was live past the payroll run",
    FindingKind.PERSONAL_EMAIL_ON_FILE: "the account is closed but a personal reset route is left on it",
    FindingKind.ORPHAN_SHARED_ACCOUNT: "a shared account with nobody's name on it",
    FindingKind.CONTRACT_NOT_LAPSED: "a contractor's account should have lapsed and did not",
}
