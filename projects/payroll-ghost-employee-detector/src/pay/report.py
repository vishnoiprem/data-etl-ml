"""What the reader sees.

A payroll reader wants two things: who is on the run who should not
be, and how much that is costing. The report gives them both, and it
keeps the two kinds of money apart, because a recovery and a query
about pay policy are not the same thing and adding them together would
produce a number nobody could act on.
"""

from __future__ import annotations

from pay.engine import (
    clean_count,
    finding_counts,
    query_count,
    recoverable_count,
    total_query,
    total_recoverable,
    worst_severity,
)
from pay.model import (
    Action,
    EmployeeAssessment,
    FindingKind,
    MoneyTreatment,
    Policy,
    Severity,
)


def _money(value: float) -> str:
    """A figure, to the cent."""
    return f"{value:,.2f}"


def _plural(count: int, singular: str, plural: str | None = None) -> str:
    """A count and the word that goes with it.

    "1 employees" reads like a bug in the report, and the report is
    the thing the reader is looking at when they decide whether to
    trust the number.
    """
    if count == 1:
        return f"{count} {singular}"
    return f"{count} {plural or singular + 's'}"


def _by_severity(
    assessments: tuple[EmployeeAssessment, ...],
) -> list[EmployeeAssessment]:
    """The employees, worst first.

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
            assessment.employee.employee_id,
        ),
    )


def _action_text(assessment: EmployeeAssessment) -> str:
    """What the business should do, in a few words."""
    if not assessment.findings:
        return "nothing to do"
    actions = {finding.action for finding in assessment.findings}
    if Action.RECOVER in actions:
        return "recover the money"
    if Action.CONFIRM_ACCOUNT in actions:
        return "confirm the account"
    if Action.QUERY_HOURS in actions:
        return "query the hours"
    if Action.ADJUST_BAND in actions:
        return "adjust the band"
    return "nothing to do"


def _treatment_word(assessment: EmployeeAssessment) -> str:
    """What the money in this row is.

    A recovery and a query are different things, and the reader has to
    be able to tell them apart from the list alone. A row that does
    not say which it is leaves the reader to work it out from the
    finding names, and a reader who adds up the rows and gets a
    figure that is neither the recovery nor the query has been given a
    report they cannot rely on.
    """
    if assessment.recoverable_amount > 0.0:
        return "recoverable"
    return "query only"


def render_book(assessments: tuple[EmployeeAssessment, ...]) -> str:
    """The book at the top of the page."""
    lines: list[str] = ["PAYROLL GHOST EMPLOYEE EXPOSURE"]

    employee_count = len(assessments)
    ghosts = sum(
        1
        for assessment in assessments
        if any(
            finding.kind is FindingKind.TERMINATED_STILL_PAID
            for finding in assessment.findings
        )
    )
    clean = clean_count(assessments)
    recoverable = recoverable_count(assessments)
    queries = query_count(assessments)

    lines.append("")
    lines.append(f"  {_plural(employee_count, 'employee')} on the payroll run")
    lines.append(
        f"  {_plural(ghosts, 'of them is', 'of them are')} paid after "
        f"they left"
    )
    lines.append(f"  {queries} of them are worth a query")
    lines.append(f"  {clean} of them are clean")
    lines.append(f"  the worst of them is {worst_severity(assessments).value}")
    lines.append(
        f"  {_money(total_recoverable(assessments))} is what it costs to "
        f"sort out the {_plural(recoverable, 'employee')} whose pay "
        f"should not have gone out"
    )
    lines.append(
        f"  {_money(total_query(assessments))} is what the other "
        f"payments on the {_plural(queries, 'employee')} come to, and "
        f"none of that money comes back"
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
        kinds = ", ".join(
            sorted({finding.kind.value for finding in assessment.findings})
        )
        lines.append(
            f"  {assessment.employee.employee_id}  "
            f"{_money(assessment.amount_at_stake)}  "
            f"{assessment.severity.value}  "
            f"{_action_text(assessment)}  "
            f"{_treatment_word(assessment)}  {kinds}"
        )

    lines.append("")
    lines.append("WHAT TO DO")
    for assessment in _by_severity(assessments):
        if not assessment.findings:
            continue
        lines.append(f"  {assessment.employee.employee_id}")
        lines.append(f"    {_action_text(assessment).capitalize()}.")
        for finding in assessment.findings:
            lines.append(f"      {finding.reason_text}")
            lines.append(f"      WHAT TO DO        {finding.action_text}")

    lines.append("")
    lines.append("WHAT THE FINDINGS MEAN")
    for kind in FindingKind:
        lines.append(f"  {kind.value:<28} {_FINDING_MEANINGS[kind]}")

    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.append("  critical     a lot of money is going to the wrong people")
    lines.append("  high         a meaningful amount is going to the wrong people")
    lines.append("  medium       worth working towards")
    lines.append("  low          worth knowing, not worth the work")
    lines.append("  none         nothing here is wrong")

    return "\n".join(lines)


def render_employee(
    assessment: EmployeeAssessment,
    policy: Policy,
) -> list[str]:
    """One employee's block."""
    employee = assessment.employee
    lines: list[str] = [f"  {employee.employee_id}"]
    lines.append(f"    name            {employee.name}")
    lines.append(f"    role            {employee.role} ({employee.band})")
    lines.append(f"    department      {employee.department}")
    lines.append(f"    status          {employee.status.value}")
    if employee.terminated_on is not None:
        lines.append(f"    left on         {employee.terminated_on.isoformat()}")
    lines.append(f"    findings        {len(assessment.findings)}")
    if assessment.recoverable_amount > 0.0:
        lines.append(f"    recoverable      {_money(assessment.recoverable_amount)}")
    else:
        # Nothing can be recovered from this employee, so there is no
        # recovery figure to print. Printing 0.00 would put a figure
        # on a row where nothing is owed back.
        lines.append("    recoverable      nothing to recover")
    if assessment.query_amount > 0.0:
        lines.append(f"    worth querying   {_money(assessment.query_amount)}")
    else:
        lines.append("    worth querying   nothing to query")
    lines.append(f"    verdict          {_action_text(assessment)}")

    if assessment.findings:
        for finding in assessment.findings:
            lines.append(f"    finding            {finding.kind.value}")
            lines.append(f"      money        {_money(finding.amount)}")
            lines.append(
                f"      treatment    {_treatment_text(finding.treatment)}"
            )
            lines.append(f"      {finding.reason_text}")
            lines.append(f"      WHAT TO DO        {finding.action_text}")
    else:
        lines.append("    finding            none")

    return lines


def _treatment_text(treatment: MoneyTreatment) -> str:
    """What the money on a finding means."""
    if treatment is MoneyTreatment.RECOVERABLE:
        return "recoverable, this money can come back"
    return "a query only, this money does not come back"


def render_employees(
    assessments: tuple[EmployeeAssessment, ...],
    policy: Policy,
) -> str:
    """Every employee's block."""
    lines: list[str] = ["THE EMPLOYEES"]
    for assessment in _by_severity(assessments):
        lines.append("")
        lines.extend(render_employee(assessment, policy))
    return "\n".join(lines)


def render_report(
    assessments: tuple[EmployeeAssessment, ...],
    policy: Policy,
) -> str:
    """The whole page."""
    parts = [render_book(assessments), render_employees(assessments, policy)]
    return "\n\n".join(parts)


#: What each kind of finding means.
_FINDING_MEANINGS = {
    FindingKind.TERMINATED_STILL_PAID: "someone who has left the business is still on the payroll run",
    FindingKind.DUPLICATE_ACCOUNT: "two employee records are paid into the same account in one period",
    FindingKind.WRONG_ACCOUNT: "the money went to an account that is not the employee's",
    FindingKind.NO_TIMESHEET: "hours were paid for and there is no timesheet behind them",
    FindingKind.ABOVE_BAND: "the pay is above the band the business pays for the role",
    FindingKind.HOURS_JUMP: "the hours jumped sharply and nobody asked why",
}
