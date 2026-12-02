"""The judgement.

Whether each facility's bond covers the goods sitting in it, what it
costs to put right if it does not, and what the business should do
about it.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date

from cbd.model import (
    Book,
    Facility,
    FacilityAssessment,
    Policy,
    Resolution,
    Severity,
)


def _days_between(start: date, end: date) -> int:
    """The number of days from one date to another."""
    return (end - start).days


def _required_bond(duty_amount: float, policy: Policy) -> float:
    """What the bond has to stand behind.

    The bond covers the duty, with the business's own margin on top.
    The margin is there because the stock moves: goods arrive between
    one review and the next, and a bond set exactly at today's duty is
    already short by tomorrow.
    """
    return duty_amount * (1.0 + policy.bond_margin)


def _days_to_expiry(facility: Facility, as_at: date) -> int | None:
    """How many days the bond has left, where there is a bond."""
    if facility.bond is None:
        return None
    return _days_between(as_at, facility.bond.expires_on)


def _severity_for(risk_amount: float, policy: Policy) -> Severity:
    """How much a facility is worth worrying about.

    The band is cut on the money that is actually behind the
    facility's problem -- the amount the business would have to find
    if the deferral were given up.

    It is deliberately not cut on the shortfall. A small shortfall on a
    very large stock is not a small problem: the bond is a single
    promise about the whole facility, so a shortfall on any of it
    puts the whole deferral in question. The band has to say how
    much money is behind the question.

    It is also not cut on the duty on hand. A facility whose bond
    stands behind the duty but has lost the margin on top has only the
    margin at risk, and banding it on the whole duty would make it
    look as serious as a facility whose bond does not cover the
    stock at all.
    """
    if risk_amount >= policy.critical_value:
        return Severity.CRITICAL
    if risk_amount >= policy.high_value:
        return Severity.HIGH
    if risk_amount >= policy.medium_value:
        return Severity.MEDIUM
    if risk_amount > 0.0:
        return Severity.LOW
    return Severity.NONE


def _bond_cost(facility: Facility, policy: Policy) -> float:
    """What it costs to keep the bond in force for a year.

    A surety charges for the bond it writes, and the charge is a
    fraction of its face. The business pays that whether or not the
    bond is short.

    A bond that has already expired is not being kept in force by
    anybody, so there is no charge for it: the business is not paying a
    surety to keep a bond alive that has already run out.
    """
    if facility.bond is None:
        return 0.0
    if facility.bond.expires_on < policy.as_at:
        return 0.0
    return facility.bond.face_value * policy.bond_cost_rate


def _top_up_cost(facility: Facility, duty_amount: float, policy: Policy) -> float:
    """What it costs to put more face on the bond.

    The surety writes more security and the deferral carries on. The
    business pays the surety's charge on the larger bond, plus its own
    administrative cost for the time the increase takes to put through.

    The bond has to stand at the duty plus the business's own margin
    on top. What the business has to add is the difference between
    that and the face already on the bond -- not just the difference
    against the duty: the margin has to cover the whole stock, not
    only the part that was short.

    The administration is not the same for every increase. A small
    top-up is a short job: one instruction to the surety and a new
    bond at a slightly larger face. A large increase has to go
    through the same process as a new bond, because that is what it
    is. The days are scaled by how much of the job the increase is,
    and a top-up that adds nothing takes no time at all.
    """
    required = _required_bond(duty_amount, policy)
    increase = max(0.0, required - facility.bond.face_value)
    surety_cost = increase * policy.bond_cost_rate
    admin_cost = _admin_cost(increase, policy)
    return surety_cost + admin_cost


def _admin_cost(increase: float, policy: Policy) -> float:
    """What the business's own time costs on a bond increase.

    The time is the business's time, so it is charged per day it
    takes. How long it takes depends on how much is being asked for:
    a small top-up is a single instruction, and a large increase has
    to go through the same process as writing a new bond.

    The days are scaled by how big the increase is against a bond of
    the business's own size, and a top-up that adds nothing to the
    face takes no time at all.
    """
    if increase <= 0.0:
        return 0.0
    scaled_days = policy.bond_increase_days * min(
        1.0,
        increase / max(1.0, policy.bond_increase_threshold),
    )
    return policy.admin_cost_per_day * scaled_days


def _renewal_cost(facility: Facility, policy: Policy) -> float:
    """What it costs to renew a bond that is about to run out.

    A renewal is a new bond written at the same face, so the surety's
    charge for writing it is the same charge the business is already
    paying on the existing bond. The extra cost of a renewal is the
    business's own time putting it through.

    The charge on the existing bond is not a cost of renewing: it is
    already being paid, and it does not go up because the bond is
    being renewed. What a renewal costs on top is the administration.
    """
    return policy.admin_cost_per_day * policy.bond_increase_days


def _pay_duty_cost(duty_amount: float, policy: Policy) -> float:
    """What it costs to pay the duty and give the deferral up.

    The duty itself is not a cost -- it was always going to be paid.
    What is a cost is the penalty for paying it on demand, and the
    cost of pulling the goods out of the facility to do it.
    """
    penalty = duty_amount * policy.penalty_rate
    withdrawal = policy.withdrawal_cost
    return penalty + withdrawal


def renewal_face(assessment: FacilityAssessment) -> float:
    """The face the business should ask the surety to write.

    Where the bond has to stand at more than it needs -- because the
    stock has grown, or because the stock has gone and the bond was
    left standing -- the renewed bond is written at the face that
    covers the stock with the margin on top, and no more.
    """
    if assessment.bond_face_value > assessment.required_bond_value:
        return assessment.required_bond_value
    return assessment.bond_face_value


def assess_facility(facility: Facility, policy: Policy) -> FacilityAssessment:
    """Work out whether a facility's bond covers its stock."""
    as_at = policy.as_at
    duty_amount = facility.duty_amount
    required = _required_bond(duty_amount, policy)

    bond_in_force = True
    bond_face_value = 0.0
    shortfall = 0.0
    cover_shortfall = 0.0
    renewal_date: date | None = None

    if facility.bond is None:
        # There is no bond at all. Nothing stands behind the deferral,
        # so the whole duty is uncovered.
        bond_in_force = False
        shortfall = duty_amount
        cover_shortfall = duty_amount
    else:
        bond_face_value = facility.bond.face_value
        if as_at is not None and facility.bond.expires_on < as_at:
            # The bond has run out. An expired bond is not a bond:
            # whatever its face value says, there is nothing behind the
            # deferral, so the whole duty is uncovered -- not just the
            # part the face value falls short of.
            bond_in_force = False
            shortfall = duty_amount
            cover_shortfall = duty_amount
        else:
            # Two shortfalls, and they are not the same question. The
            # first is whether the bond stands behind the whole duty
            # on the stock: if it does not, customs can call the duty
            # in. The second is whether it carries the business's own
            # margin on top as well: if it does not, nothing is at
            # risk, but the business has no buffer for the goods that
            # arrive before the next review.
            shortfall = max(0.0, duty_amount - bond_face_value)
            cover_shortfall = max(0.0, required - bond_face_value)

    bond_cost = _bond_cost(facility, policy)

    # A bond that runs out inside its own renewal notice has to be
    # renewed, whatever the stock in the facility is doing. The
    # renewal notice is the business's own lead time: if the bond
    # expires inside it, there is not enough time left to put a
    # renewal through.
    if (
        facility.bond is not None
        and as_at is not None
        and facility.bond.expires_on >= as_at
    ):
        days_left = _days_to_expiry(facility, as_at)
        if days_left is not None and days_left <= facility.bond.renewal_notice_days:
            renewal_date = facility.bond.expires_on

    if not bond_in_force:
        resolution = Resolution.PAY_THE_DUTY
        remedy_cost = _pay_duty_cost(duty_amount, policy)
    elif shortfall > 0.0:
        # The bond does not stand behind the whole duty on the stock.
        # That is the thing that has to be put right first, whatever
        # else is true of the bond: renewing a bond that does not
        # cover the duty leaves the stock just as uncovered as it was.
        resolution = Resolution.INCREASE_THE_BOND
        remedy_cost = _top_up_cost(facility, duty_amount, policy)
        if renewal_date is not None:
            # The bond has to be renewed as well as increased, and
            # putting the increase through means writing a new bond.
            # The renewal's administration is a cost on top of the
            # increase, not a cost instead of it.
            remedy_cost += _renewal_cost(facility, policy)
    elif cover_shortfall > 0.0:
        # The bond stands behind the duty, but not the margin on top
        # of it. Nothing is at risk; the business's buffer is gone.
        resolution = Resolution.TOP_UP_THE_BOND
        remedy_cost = _top_up_cost(facility, duty_amount, policy)
        if renewal_date is not None:
            remedy_cost += _renewal_cost(facility, policy)
    elif renewal_date is not None:
        resolution = Resolution.RENEW_THE_BOND
        remedy_cost = _renewal_cost(facility, policy)
    else:
        resolution = Resolution.COVERED
        remedy_cost = 0.0

    assessment = FacilityAssessment(
        facility=facility,
        resolution=resolution,
        duty_amount=duty_amount,
        bond_face_value=bond_face_value,
        shortfall=shortfall,
        cover_shortfall=cover_shortfall,
        bond_cost=bond_cost,
        remedy_cost=remedy_cost,
        bond_in_force=bond_in_force,
        severity=Severity.NONE,
        renewal_date=renewal_date,
        required_bond_value=required,
        bond_cost_rate=policy.bond_cost_rate,
        over_bond_ratio=policy.over_bond_ratio,
        renewal_due=renewal_date is not None,
    )

    # The severity is cut on the money that is actually behind the
    # facility's problem, which is not the same for every kind of
    # problem. A facility whose bond has lost the margin has only the
    # margin at risk; one whose bond does not stand behind the duty
    # has the whole duty at risk.
    return replace(
        assessment, severity=_severity_for(assessment.risk_amount, policy)
    )


def assess(book: Book) -> tuple[FacilityAssessment, ...]:
    """Work out what is wrong with every facility in the book."""
    return tuple(
        assess_facility(facility, book.policy) for facility in book.facilities
    )


def total_duty_at_stake(assessments: tuple[FacilityAssessment, ...]) -> float:
    """The duty the customs authority would ask for across the book.

    This is the money behind every deferral the business is running.
    It is never added to the cost of putting the bonds right: the two
    are two ways of answering the same question.
    """
    return sum(assessment.duty_at_stake for assessment in assessments)


def total_remedy_cost(assessments: tuple[FacilityAssessment, ...]) -> float:
    """What it costs to put every bond right across the book."""
    return sum(
        assessment.remedy_cost
        for assessment in assessments
        if assessment.resolution is not Resolution.COVERED
    )


def total_shortfall(assessments: tuple[FacilityAssessment, ...]) -> float:
    """How much the bonds fall short of covering the duty.

    Only the shortfall against the duty counts. A facility whose bond
    covers the duty but not the margin on top of it has no shortfall
    in this sense: customs has the duty covered and nothing is at
    risk. Adding the margin shortfall to this total would answer a
    question nobody asked.

    A facility with no bond at all is not in this total either. Its
    duty was never covered, so there is no bond that has fallen short
    of anything; the deferral has nothing behind it from the start.
    That is a different situation and it is totalled separately.
    """
    return sum(
        assessment.shortfall
        for assessment in assessments
        if assessment.facility.bond is not None
        and assessment.resolution is not Resolution.COVERED
    )


def total_unbonded_duty(assessments: tuple[FacilityAssessment, ...]) -> float:
    """The duty on facilities that have no bond behind it at all.

    These are the facilities where the deferral was granted and no
    security was ever posted, or where the security is so far out of
    step with the stock that nothing stands behind the goods. The
    duty on them was never covered, so it does not belong in the
    shortfall total either.
    """
    return sum(
        assessment.duty_amount
        for assessment in assessments
        if assessment.facility.bond is None
    )


def total_cover_shortfall(assessments: tuple[FacilityAssessment, ...]) -> float:
    """How much the bonds fall short of the face they have to stand at.

    This is the shortfall against the duty plus the business's own
    margin on top, and it is a different figure from the shortfall
    against the duty. A reader who wants to know how much cover has
    to be added wants this one; a reader who wants to know how much
    duty is standing uncovered wants the other.
    """
    return sum(
        assessment.cover_shortfall
        for assessment in assessments
        if assessment.resolution is not Resolution.COVERED
    )


def total_wasted_bond_cost(assessments: tuple[FacilityAssessment, ...]) -> float:
    """What the book pays a year for bond that stands behind nothing.

    This is money for no cover at all. It is not a risk, and it is
    not a shortfall: it is the surety's charge on the part of a bond
    that is not needed to cover the stock on hand.
    """
    return sum(assessment.wasted_bond_cost for assessment in assessments)


def over_bonded_facilities(
    assessments: tuple[FacilityAssessment, ...],
) -> tuple[FacilityAssessment, ...]:
    """The facilities paying for bond they do not need.

    Any excess on the bond is being paid for and is not doing
    anything, so every facility with an excess is in this list. The
    ratio in the policy is what makes an excess worth *raising*: a
    bond standing a little above what it has to is normal, because
    the stock moves, and the business would be chasing the surety
    over a small sum.
    """
    return tuple(
        assessment for assessment in assessments if assessment.excess_bond > 0.0
    )


def worst_severity(assessments: tuple[FacilityAssessment, ...]) -> Severity:
    """The worst severity among the facilities that need action.

    Not the worst severity in the book. A facility that is fully
    covered is not a problem, so its severity says nothing about how
    urgent the book is. The headline has to report the worst thing
    the business actually has to do.
    """
    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    action = facilities_needing_action(assessments)
    if not action:
        return Severity.NONE
    return min((assessment.severity for assessment in action), key=order.get)


def facilities_needing_action(
    assessments: tuple[FacilityAssessment, ...],
) -> tuple[FacilityAssessment, ...]:
    """The facilities the business has to do something about."""
    return tuple(
        assessment
        for assessment in assessments
        if assessment.resolution is not Resolution.COVERED
    )


def duty_at_stake_in_action(
    assessments: tuple[FacilityAssessment, ...],
) -> float:
    """The duty behind the facilities that need something done.

    The duty at stake across the whole book is mostly on facilities
    that are perfectly covered, and it is not the number the reader
    wants. The number the reader wants is how much money is behind
    the facilities that are actually in question.
    """
    return sum(
        assessment.duty_at_stake for assessment in facilities_needing_action(assessments)
    )
