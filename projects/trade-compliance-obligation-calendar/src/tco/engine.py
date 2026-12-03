"""The judgement.

For each obligation: is it done, is it late, what has the delay cost, and
what has to happen.

Three rules do most of the work.

**Only a missed obligation has money at stake.** An obligation that is
still to do is not at risk: it has time to be done. One that has been met,
or that does not apply, has nothing at stake at all. Putting the whole
book's value on one headline number made an obligation that was due in a
month look as though money had been lost.

**The cost of the delay is per obligation, not a share of what is at
stake.** A deferment statement that has been missed does not accrue a
percentage of the duty every day. It accrues a storage charge, or an
interest rate, or a flat penalty, and those are different numbers for
different obligations. A policy-wide rate applied to the money at stake
would be a figure nobody could stand behind.

**The difference between an obligation that was missed and one that was
done late.** An obligation that was done late cost what it cost, and
there is nothing more outstanding beyond the next one. An obligation that
was not done at all has the whole of what it was worth still at stake,
and the delay keeps running.
"""

from __future__ import annotations

from dataclasses import replace

from tco.model import (
    Consequence,
    Obligation,
    ObligationAssessment,
    Policy,
    Resolution,
    Severity,
    Status,
)


def _days_between(later, earlier) -> int:
    """The days from one date to the other."""
    return (later - earlier).days


def _severity_for(risk_amount: float, policy: Policy) -> Severity:
    """The band, cut on the money at risk.

    It is cut on the risk and not on the size of the obligation: a
    routine monthly return with nothing at stake is not a problem, and
    a small obligation that would cost the business its duty deferment
    is.
    """
    if risk_amount <= 0.0:
        return Severity.NONE
    if risk_amount >= policy.critical_value:
        return Severity.CRITICAL
    if risk_amount >= policy.high_value:
        return Severity.HIGH
    if risk_amount >= policy.medium_value:
        return Severity.MEDIUM
    return Severity.LOW


def _resolution_for(obligation: Obligation, overdue: bool) -> Resolution:
    """What has to be done about the obligation.

    The consequence decides what has to be done, because the
    consequence is what the authority will do about it. An obligation
    whose consequence is automatic duty has to be paid; one whose
    consequence is a lost claim has to be claimed.

    An obligation that has been met, or that does not apply, has
    nothing to do. An obligation that is still to do is not "nothing to
    do" -- it is simply not due yet, and the urgency of it is carried
    by how close it is, not by what the answer is.
    """
    if obligation.status is Status.MET:
        return Resolution.NOTHING_TO_DO
    if obligation.status is Status.NOT_APPLICABLE:
        return Resolution.NOTHING_TO_DO

    consequence = obligation.consequence
    if consequence is Consequence.AUTOMATIC_DUTY:
        return Resolution.PAY_THE_DUTY
    if consequence is Consequence.DEMAND_FOR_SECURITY:
        return Resolution.PROVIDE_SECURITY
    if consequence is Consequence.LOSS_OF_CLAIM:
        return Resolution.FILE_A_CLAIM
    if consequence is Consequence.LOSS_OF_ADMISSION:
        return Resolution.RENEW_THE_ADMISSION
    return Resolution.COMPLETE_THE_OBLIGATION


def assess_obligation(
    obligation: Obligation,
    policy: Policy,
) -> ObligationAssessment:
    """Work out what is wrong with one obligation."""
    days_until_due = _days_between(obligation.due_on, policy.as_at)

    overdue = False
    days_overdue = 0
    completed_late = False

    if obligation.status is Status.MET:
        # It was done. Late or not, there is nothing outstanding. The
        # days it took are worth recording, because a late completion
        # is the sign of a process that will be late again.
        if obligation.completed_on is not None:
            days_overdue = max(
                0, _days_between(obligation.completed_on, obligation.due_on)
            )
            completed_late = days_overdue > 0
    elif obligation.status is Status.OPEN:
        if days_until_due < 0:
            overdue = True
            days_overdue = -days_until_due

    due_soon = (
        obligation.status is Status.OPEN
        and not overdue
        and days_until_due <= policy.lead_days
    )

    # What the delay has cost so far. It only runs while the
    # obligation is still open: once it is done, the cost has stopped.
    if obligation.status is Status.OPEN and days_overdue > 0:
        cost_so_far = obligation.daily_cost * days_overdue
    else:
        cost_so_far = 0.0

    if obligation.status is Status.OPEN and overdue:
        remedy_cost = policy.remedy_cost
    else:
        remedy_cost = 0.0

    resolution = _resolution_for(obligation, overdue)

    assessment = ObligationAssessment(
        obligation=obligation,
        days_overdue=days_overdue,
        days_until_due=days_until_due,
        overdue=overdue,
        due_soon=due_soon,
        completed_late=completed_late,
        cost_so_far=cost_so_far,
        remedy_cost=remedy_cost,
        resolution=resolution,
        severity=Severity.NONE,
    )
    return replace(
        assessment, severity=_severity_for(assessment.risk_amount, policy)
    )


def assess(
    obligations: tuple[Obligation, ...],
    policy: Policy,
) -> tuple[ObligationAssessment, ...]:
    """Work out what is wrong with every obligation in the book."""
    return tuple(assess_obligation(o, policy) for o in obligations)


def obligations_needing_action(
    assessments: tuple[ObligationAssessment, ...],
) -> list[ObligationAssessment]:
    """The obligations that are still to do."""
    return [a for a in assessments if a.obligation.status is Status.OPEN]


def overdue_obligations(
    assessments: tuple[ObligationAssessment, ...],
) -> list[ObligationAssessment]:
    """The obligations that have been missed."""
    return [a for a in assessments if a.overdue]


def due_soon_obligations(
    assessments: tuple[ObligationAssessment, ...],
) -> list[ObligationAssessment]:
    """The obligations that fall due inside the lead time."""
    return [a for a in assessments if a.due_soon]


def total_at_risk(assessments: tuple[ObligationAssessment, ...]) -> float:
    """The money at stake across the book.

    Only the missed obligations count. An obligation that has time to
    be done has nothing at stake.
    """
    return sum(a.risk_amount for a in assessments)


def total_scheduled(
    assessments: tuple[ObligationAssessment, ...],
) -> float:
    """The value of the obligations that are still to do.

    This is the book that is coming, not the money that has been lost.
    It is reported separately so the two are never confused.
    """
    return sum(
        a.obligation.amount_at_risk
        for a in assessments
        if a.obligation.status is Status.OPEN and not a.overdue
    )


def total_cost_so_far(assessments: tuple[ObligationAssessment, ...]) -> float:
    """What the delay has cost across the book."""
    return sum(a.cost_so_far for a in assessments)


def total_remedy_cost(assessments: tuple[ObligationAssessment, ...]) -> float:
    """What it costs to put the book right."""
    return sum(a.remedy_cost for a in assessments)


def worst_severity(assessments: tuple[ObligationAssessment, ...]) -> Severity:
    """The worst thing in the book the business has to do about.

    It is taken over the obligations that have been **missed**. An
    obligation that is still to do has time to be done, and one that
    was met says nothing about how urgent the book is.
    """
    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    action = overdue_obligations(assessments)
    if not action:
        return Severity.NONE
    return min((a.severity for a in action), key=order.get)
