"""What the tool works out.

One rule ties the whole thing together: a day can be charged once and
once only. A container that was in the terminal on Monday was demurraged
on Monday; it cannot also be detained on Monday, because it was not out
with the customer yet. Bills that do both are the commonest error in
this whole area.
"""

from __future__ import annotations

from datetime import date

from dmt.model import (
    Charge,
    ChargeAssessment,
    ChargeKind,
    Container,
    ContainerType,
    Party,
    Policy,
    Resolution,
    Severity,
    Tariff,
    TariffBand,
    TariffTable,
)


def chargeable_window(
    charge: Charge,
    tariff: Tariff,
    policy: Policy,
) -> tuple[int, int]:
    """The days in the charge window that can actually be charged.

    Two things take days off the window.

    The free time comes off the start. The free days are the days the
    terminal allows before anything is charged at all, and they are
    consumed first: a container held for three days against seven free
    days has not started accruing anything.

    The days the container was not there come off the end. A container
    that came out on the fifth cannot be demurraged for the twentieth,
    and a container that was still inside on the tenth cannot be
    detained for the tenth.
    """
    total_days = (charge.to_day - charge.from_day).days + 1
    if total_days <= 0:
        return 0, 0

    # The days the container was actually in the place the charge is
    # about. Demurrage is about sitting in the terminal; detention is
    # about being out with the customer.
    if charge.kind is ChargeKind.DEMURRAGE:
        # The container is in the terminal until it is picked up. The
        # window starts when the bill says it starts, because the bill
        # is the only account of when it arrived.
        start = charge.from_day
        end = charge.container.picked_up_on or charge.to_day
    else:
        # The container is out with the customer from the day it was
        # released, and it stops when it goes back.
        start = charge.container.released_on or charge.from_day
        end = charge.container.returned_on or charge.to_day
        if start > end:
            return 0, 0

    present_days = (min(end, charge.to_day) - max(start, charge.from_day)).days + 1
    if present_days <= 0:
        return 0, 0

    # The free time comes off the start of the present days.
    billable = max(0, present_days - tariff.free_days)
    return billable, present_days


def _band_for_day(bands: tuple[TariffBand, ...], day: int) -> TariffBand | None:
    """The band a chargeable day falls in.

    The band is the highest one the day has reached. A day inside the
    free time is in no band at all.
    """
    chosen: TariffBand | None = None
    for band in bands:
        if day >= band.from_day:
            if chosen is None or band.from_day > chosen.from_day:
                chosen = band
    return chosen


def weekly_exposure(tariff: Tariff, present_days: int) -> float:
    """What another seven days of the charge would cost.

    A container left for a week does not cost seven days at the first
    rate. The tariff escalates, so the week is charged band by band:
    the days already run, then the next band, then the one after.

    The free time comes off the start here too, because the container
    is still inside it. A container that has two days of free time
    left does not start costing until it has used them up.

    The cap still applies. A charge that has already reached its cap
    cannot cost anything more however long it runs, and saying so is
    the difference between "leave it, it is capped" and a figure that
    keeps growing for no reason.
    """
    return tariff_amount(tariff, max(0, present_days + 7 - tariff.free_days)) - (
        tariff_amount(tariff, max(0, present_days - tariff.free_days))
    )


def next_day_cost(tariff: Tariff, present_days: int) -> float:
    """What the next day of a charge will cost.

    The next day is the day after the ones the container has already
    been there. Whether it is chargeable depends on the free time: a
    container that has not used up its free days costs nothing
    tomorrow either, and only starts costing on the day after the free
    time runs out.

    So the free time is taken off the present days, and the next
    chargeable day is whatever falls out of that.

    A tariff with no bands at all cannot cost anything.
    """
    if not tariff.bands:
        return 0.0
    # The days that will have run once tomorrow has been added.
    tomorrow = present_days + 1
    tomorrow_chargeable = max(0, tomorrow - tariff.free_days)
    today_chargeable = max(0, present_days - tariff.free_days)
    if tomorrow_chargeable == today_chargeable:
        # Tomorrow is still inside the free time. It costs nothing.
        return 0.0
    band = _band_for_day(tariff.bands, tomorrow_chargeable)
    if band is None:
        # Every band has been passed, which cannot happen with a band
        # that starts at day one, but the cap means it can cost no
        # more than the cap however long it runs.
        return 0.0
    return band.per_day


def tariff_amount(tariff: Tariff, chargeable_days: int) -> float:
    """What the tariff charges for so many days.

    The days are charged band by band. A tariff with a free time of
    three days and bands from day one, day four and day ten charges the
    first three chargeable days at the first rate, the next six at the
    second, and the rest at the third.
    """
    if chargeable_days <= 0:
        return 0.0

    total = 0.0
    for index, band in enumerate(tariff.bands):
        # The band runs from its start day to the start of the next
        # band, or to the end of the chargeable days.
        start = band.from_day
        if index + 1 < len(tariff.bands):
            end = tariff.bands[index + 1].from_day - 1
        else:
            end = chargeable_days
        end = min(end, chargeable_days)
        if end < start:
            continue
        days_in_band = end - start + 1
        total += days_in_band * band.per_day

    if tariff.cap is not None:
        total = min(total, tariff.cap)

    return total


def _severity_for(amount: float, policy: Policy) -> Severity:
    """The band, cut on the money at stake."""
    if amount <= 0.0:
        return Severity.NONE
    if amount >= policy.critical_value:
        return Severity.CRITICAL
    if amount >= policy.high_value:
        return Severity.HIGH
    if amount >= policy.medium_value:
        return Severity.MEDIUM
    return Severity.LOW


def _resolution_for(
    charge: Charge,
    policy: Policy,
    overcharge: float,
    still_running: bool,
    worth_contesting: bool,
) -> Resolution:
    """What has to be done about the charge.

    The order matters. A container still sitting in the terminal is
    generating charges right now, and that outranks everything else: the
    money has to stop before it can be argued about.
    """
    if still_running:
        # The container has not gone back, so the charge keeps running
        # and the money keeps growing. That has to stop first.
        #
        # But the overcharge is still an overcharge, and getting the
        # container out does not recover a penny of it. A charge that
        # is both running and overcharged needs both actions, so the
        # overcharge is recorded on the assessment separately and the
        # report tells the reader to do both. Saying only "get the
        # container out" would hide a real overcharge behind an action
        # that does not recover it.
        return Resolution.GET_THE_CONTAINER_OUT
    if overcharge > 0.0 and worth_contesting:
        return Resolution.CONTEST_IT
    if overcharge > 0.0:
        # The overcharge is real but too small to be worth the cost of
        # contesting it. It is still money.
        return Resolution.PAY_IT
    return Resolution.PAY_IT


def assess_charge(
    charge: Charge,
    tariffs: TariffTable,
    policy: Policy,
) -> ChargeAssessment:
    """Work out what one line on the bill is really worth."""
    tariff = tariffs.for_charge(charge.kind, charge.container.container_type)
    if tariff is None:
        # There is no tariff, so the charge cannot arise. It is not
        # zero; it is not a charge at all.
        raise ValueError(
            f"no {charge.kind.value} tariff for {charge.container.container_type.value}"
        )

    chargeable_days, present_days = chargeable_window(charge, tariff, policy)
    correct_amount = tariff_amount(tariff, chargeable_days)
    overcharge = charge.billed_amount - correct_amount

    # What the next day of the charge will cost. A charge that is
    # still running has not finished costing anything: what it costs
    # tomorrow is part of what is at stake today.
    #
    # A charge that has already stopped does not have a next day, so it
    # has no next day's cost. Printing a rate for a closed charge
    # would invite a reader to think something is still running.
    next_cost = 0.0

    # The carrier billed days that are not chargeable at all: either
    # days outside the free time, or days when the container was not
    # there to be charged for.
    wrong_days_billed = charge.billed_days > chargeable_days

    # The charge can be charged back to the other party only while the
    # bill is inside the period the business allows.
    charge_back_expired = (policy.as_at - charge.to_day).days > policy.charge_back_days

    # A charge is worth contesting when the money is bigger than the
    # cost of arguing about it.
    worth_contesting = overcharge > policy.contest_cost

    # The container is still generating charges if it has not gone back
    # and the charge has not ended.
    still_running = (
        not charge.container.is_returned
        and charge.to_day >= policy.as_at
    )

    if still_running:
        # Only a running charge has a next day. The present days are
        # what the free time is measured against, not the chargeable
        # days: a container still inside its free time costs nothing
        # tomorrow either.
        next_cost = next_day_cost(tariff, present_days)

    resolution = _resolution_for(
        charge,
        policy,
        overcharge,
        still_running,
        worth_contesting,
    )

    # The band is cut on the money that can still be saved.
    #
    # A charge that is still running has not finished costing anything.
    # What it has cost so far is the overcharge, and what it will cost
    # if it keeps running is the weekly exposure. Both are money that
    # is still in play, so both count towards the band.
    at_stake = max(overcharge, 0.0)
    running_amount = 0.0
    exposure = 0.0
    if still_running:
        exposure = weekly_exposure(tariff, present_days)
        running_amount = correct_amount + exposure
        at_stake += exposure

    severity = _severity_for(at_stake, policy)

    return ChargeAssessment(
        charge=charge,
        tariff=tariff,
        policy=policy,
        chargeable_days=chargeable_days,
        billed_days=charge.billed_days,
        correct_days=chargeable_days,
        correct_amount=correct_amount,
        billed_amount=charge.billed_amount,
        overcharge=overcharge,
        wrong_days_billed=wrong_days_billed,
        charge_back_expired=charge_back_expired,
        worth_contesting=worth_contesting,
        still_running=still_running,
        next_day_cost=next_cost,
        weekly_exposure=exposure,
        running_amount=running_amount,
        resolution=resolution,
        severity=severity,
    )


def assess(
    charges: tuple[Charge, ...],
    tariffs: TariffTable,
    policy: Policy,
) -> tuple[ChargeAssessment, ...]:
    """Work out every line on the bill."""
    return tuple(assess_charge(charge, tariffs, policy) for charge in charges)


def total_billed(assessments: tuple[ChargeAssessment, ...]) -> float:
    """What the carrier has billed in total."""
    return sum(a.billed_amount for a in assessments)


def total_correct(assessments: tuple[ChargeAssessment, ...]) -> float:
    """What the carrier should have billed in total."""
    return sum(a.correct_amount for a in assessments)


def total_overcharge(assessments: tuple[ChargeAssessment, ...]) -> float:
    """What the carrier has overcharged in total."""
    return sum(max(a.overcharge, 0.0) for a in assessments)


def total_undercharge(assessments: tuple[ChargeAssessment, ...]) -> float:
    """What the carrier has undercharged in total.

    A bill can be wrong in the business's favour. It is still a bill
    that will not be paid, and the tool has to say so.
    """
    return sum(max(-a.overcharge, 0.0) for a in assessments)


def total_worth_contesting(assessments: tuple[ChargeAssessment, ...]) -> float:
    """What is worth contesting.

    This is the overcharge on every charge big enough to be worth the
    cost of arguing about -- including the charges that are still
    running. Getting the container out stops the charge growing; it
    does not recover the overcharge already billed. So the money to
    contest and the money to stop are two separate totals over two
    separate lists, and neither hides part of the other.
    """
    return sum(a.overcharge for a in assessments if a.worth_contesting)


def total_still_running(assessments: tuple[ChargeAssessment, ...]) -> float:
    """What is about to be charged.

    This is what the running charges would cost over another week if
    nothing is done. A week, rather than a day, because a tariff
    escalates: the longer a container stays, the more each day costs,
    and a single day's rate says nothing about what the week will come
    to.
    """
    return sum(a.weekly_exposure for a in assessments if a.still_running)


def charges_to_contest(
    assessments: tuple[ChargeAssessment, ...],
) -> tuple[ChargeAssessment, ...]:
    """The charges worth contesting.

    These are the charges whose overcharge is big enough to be worth
    the cost of arguing about. The list matches the total: a charge
    that is still running and overcharged is in both this list and the
    still-running list, because both things have to be done.
    """
    return tuple(a for a in assessments if a.worth_contesting)


def charges_still_running(
    assessments: tuple[ChargeAssessment, ...],
) -> tuple[ChargeAssessment, ...]:
    """The charges still running."""
    return tuple(a for a in assessments if a.still_running)


def worst_severity(assessments: tuple[ChargeAssessment, ...]) -> Severity:
    """The worst band in the book."""
    order = [
        Severity.NONE,
        Severity.LOW,
        Severity.MEDIUM,
        Severity.HIGH,
        Severity.CRITICAL,
    ]
    if not assessments:
        return Severity.NONE
    return max((a.severity for a in assessments), key=order.index)


def double_counted_days(
    assessments: tuple[ChargeAssessment, ...],
) -> tuple[ChargeAssessment, ...]:
    """The charges billed for days that were not chargeable.

    A day the container was in the terminal cannot also be a day it was
    out with the customer. When both charges bill the same days, the
    carrier has billed twice for the same day.
    """
    return tuple(a for a in assessments if a.wrong_days_billed)
