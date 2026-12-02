"""What the reader sees.

A page that says which obligations are overdue, what has been missed, what
it costs, and what has to be done about each one.
"""

from __future__ import annotations

from tco.engine import (
    due_soon_obligations,
    overdue_obligations,
    total_at_risk,
    total_cost_so_far,
    total_remedy_cost,
    total_scheduled,
    worst_severity,
)
from tco.model import (
    Consequence,
    ObligationAssessment,
    ObligationKind,
    Policy,
    Resolution,
    Severity,
    Status,
)


def _money(value: float) -> str:
    """A figure, to the cent."""
    return f"{value:,.2f}"


def _when(days: int) -> str:
    """How far off a date is, in words a reader can use.

    "0 days" is a number, not a time. An obligation that falls due
    today is due today, and that is the one the reader has to act on.
    """
    if days == 0:
        return "today"
    if days == 1:
        return "tomorrow"
    return f"in {days} days"


def _kind_text(kind: ObligationKind) -> str:
    """The kind of obligation, in words.

    The other lists in the report are in words. A list that says
    "drawback_claim" beside one that says "pay the duty" makes the
    reader stop and decode.
    """
    if kind is ObligationKind.DEFERRED_DUTY:
        return "deferred duty statement"
    if kind is ObligationKind.BONDED_RETURN:
        return "bonded return"
    if kind is ObligationKind.DRAWBACK_CLAIM:
        return "drawback claim"
    if kind is ObligationKind.QUOTA_RETURN:
        return "quota return"
    if kind is ObligationKind.ORIGIN_DECLARATION:
        return "origin declaration"
    if kind is ObligationKind.TEMPORARY_ADMISSION:
        return "temporary admission"
    if kind is ObligationKind.LICENCE_RENEWAL:
        return "licence renewal"
    return kind.value


def _by_severity(
    assessments: tuple[ObligationAssessment, ...],
) -> list[ObligationAssessment]:
    """The obligations, worst first.

    Within one severity the biggest amount at risk comes first, because
    that is the one the reader should open.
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
            -assessment.risk_amount,
            assessment.obligation.reference,
        ),
    )


def _resolution_text(assessment: ObligationAssessment) -> str:
    """What the business should do, in a few words."""
    if assessment.resolution is Resolution.NOTHING_TO_DO:
        return "nothing to do"
    if assessment.resolution is Resolution.COMPLETE_THE_OBLIGATION:
        return "complete the obligation"
    if assessment.resolution is Resolution.FILE_A_CLAIM:
        return "file the claim"
    if assessment.resolution is Resolution.RENEW_THE_ADMISSION:
        return "renew the admission"
    if assessment.resolution is Resolution.PAY_THE_DUTY:
        return "pay the duty"
    if assessment.resolution is Resolution.PROVIDE_SECURITY:
        return "provide security"
    return "nothing to do"


def _instruction(resolution: Resolution) -> str:
    """The instruction, as a sentence the reader can act on."""
    if resolution is Resolution.PAY_THE_DUTY:
        return "Pay the duty on the deferment account"
    if resolution is Resolution.PROVIDE_SECURITY:
        return "Provide the security"
    if resolution is Resolution.FILE_A_CLAIM:
        return "File the claim, before the window closes"
    if resolution is Resolution.RENEW_THE_ADMISSION:
        return "Renew the admission"
    if resolution is Resolution.COMPLETE_THE_OBLIGATION:
        return "Complete the obligation"
    return "There is nothing to do"


def _consequence_text(consequence: Consequence) -> str:
    """What the authority does about it, in words."""
    if consequence is Consequence.AUTOMATIC_DUTY:
        return "the duty is charged automatically"
    if consequence is Consequence.DEMAND_FOR_SECURITY:
        return "security is demanded"
    if consequence is Consequence.LOSS_OF_CLAIM:
        return "the claim is lost"
    if consequence is Consequence.PENALTY:
        return "a penalty is charged"
    if consequence is Consequence.LOSS_OF_ADMISSION:
        return "the admission is withdrawn"
    return "nothing happens"


def _action_text(assessment: ObligationAssessment, policy: Policy) -> str:
    """What the business has to do about this obligation, in words."""
    obligation = assessment.obligation

    if obligation.status is Status.NOT_APPLICABLE:
        return (
            f"The obligation {obligation.reference} does not apply to "
            f"this business, so there is nothing to do on it."
        )

    if obligation.status is Status.MET:
        if assessment.completed_late:
            return (
                f"The obligation {obligation.reference} was due on "
                f"{obligation.due_on.isoformat()} and was done on "
                f"{obligation.completed_on.isoformat()}, "
                f"{assessment.days_overdue} days late. It is done, so "
                f"there is nothing outstanding, but it was late and that "
                f"is worth knowing before the next one comes round."
            )
        return (
            f"The obligation {obligation.reference} was due on "
            f"{obligation.due_on.isoformat()} and was done on time. "
            f"There is nothing to do."
        )

    if not assessment.overdue:
        if assessment.days_until_due == 0:
            return (
                f"The obligation {obligation.reference} falls due today, "
                f"on {obligation.due_on.isoformat()}. "
                f"{_instruction(assessment.resolution)}."
            )
        if assessment.due_soon:
            return (
                f"The obligation {obligation.reference} falls due on "
                f"{obligation.due_on.isoformat()}, in "
                f"{assessment.days_until_due} days. "
                f"{_instruction(assessment.resolution)}: it is worth "
                f"starting it rather than leaving it to the week before."
            )
        return (
            f"The obligation {obligation.reference} falls due on "
            f"{obligation.due_on.isoformat()}, in "
            f"{assessment.days_until_due} days. There is time to do it."
        )

    what_happens = _consequence_text(obligation.consequence)
    return (
        f"The obligation {obligation.reference} was due on "
        f"{obligation.due_on.isoformat()} and has not been done, "
        f"{assessment.days_overdue} days after it was due. If it is not "
        f"done, {what_happens}. What is at stake is "
        f"{_money(assessment.risk_amount)}, which is "
        f"{_money(obligation.amount_at_risk)} of duty plus "
        f"{_money(assessment.cost_so_far)} of cost that has run up "
        f"while it sat there. {_instruction(assessment.resolution)}: "
        f"putting it right costs {_money(assessment.remedy_cost)}."
    )


def render_book(
    assessments: tuple[ObligationAssessment, ...],
    policy: Policy,
) -> str:
    """The book at the top of the page."""
    lines: list[str] = ["TRADE COMPLIANCE OBLIGATION CALENDAR"]

    total = len(assessments)
    met = sum(1 for a in assessments if a.obligation.status is Status.MET)
    not_applicable = sum(
        1 for a in assessments if a.obligation.status is Status.NOT_APPLICABLE
    )
    open_ = total - met - not_applicable
    overdue = overdue_obligations(assessments)
    soon = due_soon_obligations(assessments)

    lines.append("")
    lines.append(f"  {total} obligations on the book")
    lines.append(f"  {met} of them have been met")
    lines.append(f"  {not_applicable} of them do not apply")
    lines.append(f"  {open_} of them are still to do")
    lines.append(f"  {len(overdue)} of them are overdue")
    lines.append(f"  {len(soon)} of them fall due within {policy.lead_days} days")
    lines.append(
        f"  the worst of the overdue ones is {worst_severity(assessments).value}"
    )
    lines.append(
        f"  {_money(total_at_risk(assessments))} is at stake on the "
        f"overdue ones"
    )
    lines.append(
        f"  {_money(total_cost_so_far(assessments))} of cost has run up "
        f"while the overdue ones sat there"
    )
    lines.append(
        f"  {_money(total_remedy_cost(assessments))} is what it costs to "
        f"put the {len(overdue)} overdue ones right"
    )
    lines.append(
        f"  {_money(total_scheduled(assessments))} is scheduled to fall "
        f"due on the ones that are still to do"
    )

    lines.append("")
    lines.append("WHAT IS OVERDUE")
    lines.append("  the figures are the money at risk on each obligation")
    if not overdue:
        lines.append("  nothing: every obligation on the book is up to date")
    for assessment in _by_severity(assessments):
        if not assessment.overdue:
            continue
        lines.append(
            f"  {assessment.obligation.reference}  "
            f"{_money(assessment.risk_amount)}  "
            f"{assessment.severity.value}  "
            f"{assessment.days_overdue} days  "
            f"{_resolution_text(assessment)}  "
            f"{assessment.obligation.consequence.value}"
        )

    lines.append("")
    lines.append("WHAT FALLS DUE SOON")
    if not soon:
        lines.append("  nothing falls due in the lead time")
    for assessment in _by_severity(assessments):
        if not assessment.due_soon:
            continue
        lines.append(
            f"  {assessment.obligation.reference}  "
            f"{_when(assessment.days_until_due)}  "
            f"{_money(assessment.obligation.amount_at_risk)}  "
            f"{_kind_text(assessment.obligation.kind)}"
        )

    lines.append("")
    lines.append("WHAT TO DO")
    for assessment in _by_severity(assessments):
        if assessment.obligation.status is Status.MET:
            continue
        if assessment.obligation.status is Status.NOT_APPLICABLE:
            continue
        if not assessment.overdue and not assessment.due_soon:
            continue
        lines.append(f"  {assessment.obligation.reference}")
        lines.append(f"    {_action_text(assessment, policy)}")

    lines.append("")
    lines.append("WHAT HAS BEEN DONE")
    done = [
        a for a in _by_severity(assessments) if a.obligation.status is Status.MET
    ]
    if not done:
        lines.append("  nothing has been completed yet")
    for assessment in done:
        lines.append(
            f"  {assessment.obligation.reference}  "
            f"{assessment.obligation.completed_on.isoformat()}"
        )
        lines.append(f"    {_action_text(assessment, policy)}")

    lines.append("")
    lines.append("WHAT WAS DONE LATE")
    late = [a for a in _by_severity(assessments) if a.completed_late]
    if not late:
        lines.append("  nothing: every completed obligation was done on time")
    for assessment in late:
        lines.append(
            f"  {assessment.obligation.reference}  "
            f"{assessment.days_overdue} days  "
            f"{assessment.obligation.completed_on.isoformat()}"
        )

    lines.append("")
    lines.append("WHAT DOES NOT APPLY")
    not_applicable = [
        a
        for a in _by_severity(assessments)
        if a.obligation.status is Status.NOT_APPLICABLE
    ]
    if not not_applicable:
        lines.append("  every obligation on the book applies to this business")
    for assessment in not_applicable:
        lines.append(f"  {assessment.obligation.reference}")
        lines.append(f"    {_action_text(assessment, policy)}")

    lines.append("")
    lines.append("WHAT IS COMING")
    coming = [
        a
        for a in _by_severity(assessments)
        if a.obligation.status is Status.OPEN and not a.overdue and not a.due_soon
    ]
    if not coming:
        lines.append("  nothing further is scheduled")
    for assessment in coming:
        lines.append(
            f"  {assessment.obligation.reference}  "
            f"{_when(assessment.days_until_due)}  "
            f"{_money(assessment.obligation.amount_at_risk)}  "
            f"{_resolution_text(assessment)}"
        )

    lines.append("")
    lines.append("WHAT THE RESOLUTIONS MEAN")
    for resolution in Resolution:
        lines.append(f"  {resolution.value:<24} {_RESOLUTION_MEANINGS[resolution]}")

    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.append("  critical     a great deal is at stake")
    lines.append("  high         a meaningful amount is at stake")
    lines.append("  medium       worth working towards")
    lines.append("  low          worth knowing, not worth the work")
    lines.append("  none         nothing here is wrong")

    return "\n".join(lines)


def render_obligation(
    assessment: ObligationAssessment,
    policy: Policy,
) -> list[str]:
    """One obligation's block."""
    obligation = assessment.obligation
    lines: list[str] = [f"  {obligation.reference}"]
    lines.append(f"    kind           {obligation.kind.value}")
    lines.append(f"    due on         {obligation.due_on.isoformat()}")
    lines.append(f"    frequency      {obligation.frequency.value}")
    completed = (
        obligation.completed_on.isoformat() if obligation.completed_on else "not done"
    )
    lines.append(f"    completed on   {completed}")
    lines.append(f"    status         {obligation.status.value}")
    lines.append(f"    days overdue   {assessment.days_overdue}")
    # A negative number of days to a date that has already passed is
    # arithmetic, not information. It reads as "-34 days to due",
    # which a reader has to work out. Say how long ago it was due.
    if assessment.days_until_due < 0:
        lines.append(f"    days to due    {-assessment.days_until_due} days ago")
    else:
        lines.append(f"    days to due    {assessment.days_until_due}")
    lines.append(f"    value          {_money(obligation.amount_at_risk)}")
    lines.append(f"    at risk        {_money(assessment.risk_amount)}")
    lines.append(f"    cost so far    {_money(assessment.cost_so_far)}")
    lines.append(f"    to put right   {_money(assessment.remedy_cost)}")
    lines.append(f"    consequence    {_consequence_text(obligation.consequence)}")
    lines.append(f"    verdict        {_resolution_text(assessment)}")
    return lines


def render_obligations(
    assessments: tuple[ObligationAssessment, ...],
    policy: Policy,
) -> str:
    """Every obligation's block."""
    lines: list[str] = ["THE OBLIGATIONS"]
    for assessment in _by_severity(assessments):
        lines.append("")
        lines.extend(render_obligation(assessment, policy))
    return "\n".join(lines)


def render_report(
    assessments: tuple[ObligationAssessment, ...],
    policy: Policy,
) -> str:
    """The whole page."""
    parts = [render_book(assessments, policy), render_obligations(assessments, policy)]
    return "\n\n".join(parts)


#: What each resolution means.
_RESOLUTION_MEANINGS = {
    Resolution.NOTHING_TO_DO: "the obligation is done or does not apply",
    Resolution.COMPLETE_THE_OBLIGATION: "the obligation has to be completed",
    Resolution.FILE_A_CLAIM: "the claim has to be filed to keep it",
    Resolution.RENEW_THE_ADMISSION: "the admission has to be renewed",
    Resolution.PAY_THE_DUTY: "the duty has to be paid",
    Resolution.PROVIDE_SECURITY: "security has to be provided",
}
