"""The judgement.

What the rent should be under each lease, what was actually invoiced,
and where the two do not agree -- with the direction kept clear,
because an over-charge is money back and an under-charge is money owed.
"""

from __future__ import annotations

from datetime import date, timedelta

from lse.model import (
    Book,
    ChargeKind,
    DifferenceKind,
    EscalationType,
    Finding,
    IndexPeriod,
    IndexReading,
    Invoice,
    Lease,
    LeaseAssessment,
    Policy,
    Severity,
    Verdict,
)

#: The number of months in a year, for turning an annual rent into a
#: monthly one and back again.
_MONTHS_IN_YEAR = 12


def _add_months(when: date, months: int) -> date:
    """The date some months after another date.

    The day of the month is clamped to the length of the month it lands
    in, so that adding a month to the thirty-first of January gives
    the twenty-eighth of February rather than a date that does not
    exist.
    """
    if months == 0:
        return when
    total = when.month - 1 + months
    year = when.year + total // 12
    month = total % 12 + 1
    if month == 12:
        next_month_start = date(year + 1, 1, 1)
    else:
        next_month_start = date(year, month + 1, 1)
    last_day = (next_month_start - timedelta(days=1)).day
    return date(year, month, min(when.day, last_day))


def _months_between(start: date, end: date) -> int:
    """How many whole months there are from one date to another."""
    months = (end.year - start.year) * 12 + (end.month - start.month)
    if end.day < start.day:
        months -= 1
    return months


def _term_months(lease: Lease) -> int:
    """How many months of rent the term runs for.

    This is the number of the **last** month of the term, and the
    first month of the term is month one, so a lease running from the
    first of July 2025 to the thirtieth of June 2026 has twelve months
    of rent in it and its last month is month twelve.

    The end date is the last day of a month, so the number of months
    in the term is the number of whole months from the start to the
    end plus one. Counting the months that have **elapsed** instead
    drops the last month of every lease, which is the month the
    business pays rent for the last time.
    """
    return _months_between(lease.start_date, lease.end_date) + 1


def _rent_free_end(lease: Lease) -> date:
    """The date the rent-free period ends.

    A rent-free period of three months from the first of January runs
    to the first of April, and the rent is payable from the first of
    April. The escalated rent is measured from here, not from the
    start of the term: a step increase that starts on the first of
    January overstates every year of the lease.
    """
    return _add_months(lease.start_date, lease.rent_free_months)


def _escalation_base(lease: Lease) -> float:
    """The base rent the escalation is applied to.

    This is the rent payable after the rent-free period, at the
    lease's own starting rent. It is not the rent at the start of the
    term, because the rent-free period has already been given up by
    the time the first escalation lands.
    """
    return lease.base_rent


def _review_dates(lease: Lease) -> tuple[date, ...]:
    """The dates the rent is reviewed on.

    The first review is one review period after the rent-free period
    ends, because the rent during the rent-free period is not being
    escalated and so there is nothing to review.
    """
    first = _add_months(_rent_free_end(lease), lease.review_frequency_months)
    dates: list[date] = []
    when = first
    while when <= lease.end_date:
        dates.append(when)
        when = _add_months(when, lease.review_frequency_months)
    return tuple(dates)


def _cpi_for(
    readings: tuple[IndexReading, ...],
    review_date: date,
    period: IndexPeriod,
) -> tuple[float, date] | None:
    """The index reading the lease asks for, and the date it was for.

    Three different questions, three different answers, and getting
    them confused moves every year of the schedule:

    - the reading published **on** the review date;
    - the **average** of the readings over the year before the review;
    - the **latest** reading published on or before the review date.
    """
    if not readings:
        return None
    ordered = sorted(readings, key=lambda reading: reading.reading_date)

    if period is IndexPeriod.REVIEW_DATE:
        for reading in ordered:
            if reading.reading_date == review_date:
                return reading.value, reading.reading_date
        return None

    if period is IndexPeriod.LATEST_AVAILABLE:
        chosen = None
        for reading in ordered:
            if reading.reading_date <= review_date:
                chosen = reading
            else:
                break
        if chosen is None:
            return None
        return chosen.value, chosen.reading_date

    # The average of the twelve months before the review.
    window_start = _add_months(review_date, -12)
    in_window = [
        reading
        for reading in ordered
        if window_start < reading.reading_date <= review_date
    ]
    if not in_window:
        return None
    total = sum(reading.value for reading in in_window)
    return total / len(in_window), review_date


def _review_months(lease: Lease) -> tuple[tuple[date, int, int], ...]:
    """The reviews on a lease, with the months each one governs.

    Each review is given as the review date, the month of the term the
    review falls in, and the last month of the term that carries the
    rent the review set. A review on the first of the thirteenth month
    governs months thirteen to twenty-four, and no others: the months
    before it carry the rent before it and the months after it carry
    the next one.
    """
    result: list[tuple[date, int, int]] = []
    for review in _review_dates(lease):
        first = _months_between(lease.start_date, review) + 1
        last = first + lease.review_frequency_months - 1
        result.append((review, first, last))
    return tuple(result)


def _months_governed_by(
    lease: Lease,
    billed_months: set[int],
) -> set[int]:
    """The months of the term that a review has actually been billed on.

    A review five years out with nothing invoiced against it is not a
    problem the business has today. This is the rule that keeps the
    tool from raising faults and choices about reviews that have not
    happened yet or that nothing has been paid on.
    """
    governed: set[int] = set()
    for _review, first, last in _review_months(lease):
        for month in billed_months:
            if first <= month <= last:
                governed.add(month)
    return governed


def _base_rent_for(
    lease: Lease,
    readings: tuple[IndexReading, ...],
    lease_month: int,
) -> tuple[float, float | None, str]:
    """What the base rent should be in a month of the lease.

    Returns the rent due, the lower figure the tenant was entitled to
    argue for where the lease offered a choice, and a short note on
    how the figure was reached.

    The rent is worked out on an **annual** figure and divided down
    at the end. That matters for the "greater of" lease, where the
    fixed floor in the lease is an annual figure and has to be
    compared with the indexed rent on the same footing: comparing a
    yearly floor with a monthly rent makes the floor look twenty-four
    times too big and turns a lease into a nonsense shortfall.
    """
    if lease_month <= lease.rent_free_months:
        return 0.0, None, "the rent is free for this month"

    # The escalations are counted from the end of the rent-free period.
    # The rent during the free period is not being escalated, so there
    # is nothing to review and the first review falls one review period
    # after the free period ends.
    escalations = _escalations_by_month(lease, lease_month)

    base = _escalation_base(lease)

    if lease.escalation_type is EscalationType.FIXED_PERCENT:
        rent = base * ((1.0 + lease.escalation_percent) ** escalations)
        return rent, None, "the lease escalates by a fixed percentage"

    if lease.escalation_type is EscalationType.FIXED_AMOUNT:
        rent = base + lease.escalation_amount * escalations
        return rent, None, "the lease escalates by a fixed amount"

    if lease.escalation_type is EscalationType.CPI:
        if escalations == 0:
            return base, None, "the rent has not been reviewed yet"
        multiplier = _cpi_multiplier(lease, readings, escalations)
        if multiplier is None:
            return base, None, "the index could not be read"
        rent = base * multiplier
        return rent, None, "the rent follows the index"

    # Greater of a fixed figure and the index.
    #
    # Both figures are annual. The landlord charges the greater of
    # the two, but the tenant was entitled to argue for the lower one,
    # and that is what the alternative figure is: without it the
    # reader cannot tell what the landlord was allowed to charge as
    # against what the landlord did charge.
    if escalations == 0:
        return base, None, "the rent has not been reviewed yet"
    review_dates = _review_dates(lease)
    if escalations > len(review_dates):
        return base, None, "the index could not be read"
    reading = _cpi_for(
        readings, review_dates[escalations - 1], lease.index_period
    )
    if reading is None:
        return base, None, "the index could not be read"
    multiplier = _cpi_multiplier(lease, readings, escalations)
    if multiplier is None:
        return base, None, "the index could not be read"
    indexed = base * multiplier
    floor = lease.greater_of_floor
    if indexed >= floor:
        return indexed, floor, "the index is the greater of the two figures"
    return floor, indexed, "the fixed figure is the greater of the two figures"


def _escalations_by_month(lease: Lease, lease_month: int) -> int:
    """How many escalations have landed by a month of the lease.

    The first escalation lands at the end of the rent-free period plus
    one review period. Counting from the start of the term instead
    would pull every escalation forward by the length of the free
    period and overstate the rent for every year of the lease.
    """
    first_review = _add_months(
        _rent_free_end(lease), lease.review_frequency_months
    )
    if lease_month <= 0:
        return 0
    # The month of the term on which the first review falls.
    first_review_month = _months_between(lease.start_date, first_review) + 1
    if lease_month < first_review_month:
        return 0
    elapsed = lease_month - first_review_month
    return elapsed // lease.review_frequency_months + 1


def _cpi_multiplier(
    lease: Lease,
    readings: tuple[IndexReading, ...],
    escalations: int,
) -> float | None:
    """The multiplier the index gives for a lease reviewed n times.

    The multiplier is the index reading at the review divided by the
    index reading the lease's starting rent was set on, because the
    starting rent was fixed on the index as it stood at the start of
    the term. A lease that indexes from a base of 100 goes to 103 when
    the index reads 103, and to 110 when it reads 110.

    The base reading is the one at the **start of the term**, not the
    one at the end of the rent-free period. The rent-free period is a
    concession on the rent; it does not move the index the lease was
    written against.

    The base is always the reading on the first day of the term, or
    the latest one published on or before it. Which period the lease
    names for the *reviews* does not change the base: the base is the
    figure the starting rent was fixed on, and there is only one of
    those.
    """
    review_dates = _review_dates(lease)
    if escalations > len(review_dates):
        return None
    if not readings:
        return None

    base_reading = _cpi_for(
        readings, lease.start_date, IndexPeriod.LATEST_AVAILABLE
    )
    if base_reading is None:
        return None

    current = _cpi_for(
        readings, review_dates[escalations - 1], lease.index_period
    )
    if current is None:
        return None
    if base_reading[0] == 0:
        return None
    return current[0] / base_reading[0]



def _monthly(amount: float) -> float:
    """A yearly figure as a monthly one."""
    return amount / _MONTHS_IN_YEAR


def _invoiced_for(
    invoices: tuple[Invoice, ...],
    lease_id: str,
    charge_kind: ChargeKind,
) -> dict[int, float]:
    """What was invoiced on a lease, by month of the lease."""
    totals: dict[int, float] = {}
    for invoice in invoices:
        if invoice.lease_id != lease_id:
            continue
        if invoice.charge_kind is not charge_kind:
            continue
        totals[invoice.lease_month] = (
            totals.get(invoice.lease_month, 0.0) + invoice.amount
        )
    return totals


def _periods_of(lease: Lease, invoices: tuple[Invoice, ...]) -> list[int]:
    """The months of the lease that have been invoiced.

    Only months with an invoice on them are examined, because a month
    with no invoice is a month the landlord has not billed and there
    is nothing to compare.
    """
    months = {
        invoice.lease_month
        for invoice in invoices
        if invoice.lease_id == lease.lease_id
    }
    return sorted(months)


def _severity_for(amount: float, policy: Policy) -> Severity:
    """How much a lease is worth worrying about.

    The band is cut on the **money at stake** -- the over-charge that
    can be claimed back and the shortfall that is owed -- and not on
    a rate. A rate is the wrong thing to band on here for a reason
    that is easy to state: the escalation percentage is the same
    three percent on a lease worth two million and on a lease worth
    twenty thousand, so a band cut on it says the same thing about
    every lease on the book. The band has to say which lease the
    business should open first.
    """
    if amount >= policy.critical_value:
        return Severity.CRITICAL
    if amount >= policy.high_value:
        return Severity.HIGH
    if amount >= policy.medium_value:
        return Severity.MEDIUM
    if amount > 0.0:
        return Severity.LOW
    return Severity.NONE


def _review_due(lease: Lease, policy: Policy) -> bool:
    """Whether the lease's review date has passed.

    A review that has not happened yet is not late. The date the
    review is done as at is what decides it, and it comes from the
    policy rather than from the clock, so that a review of the same
    book tomorrow gives the same answer.
    """
    as_at = policy.as_at
    if as_at is None:
        return False
    return bool(_review_dates(lease)) and as_at >= _review_dates(lease)[0]


def assess_lease(
    lease: Lease,
    invoices: tuple[Invoice, ...],
    readings: tuple[IndexReading, ...],
    policy: Policy,
) -> LeaseAssessment:
    """Work out what is wrong with one lease and what to do about it."""
    findings: list[Finding] = []
    overcharged = 0.0
    undercharged = 0.0

    ended = policy.as_at is not None and policy.as_at > lease.end_date
    review_due = _review_due(lease, policy)

    base_invoiced = _invoiced_for(invoices, lease.lease_id, ChargeKind.BASE_RENT)
    service_invoiced = _invoiced_for(
        invoices, lease.lease_id, ChargeKind.SERVICE_CHARGE
    )

    # A lease that has ended is not running. The rent stops at the end
    # date, so an escalation that would have applied after it is not
    # exposure -- there is no rent to be invoiced and no rent to be
    # paid. A month of the term beyond the end date is therefore
    # skipped entirely, and the lease is reported as closed rather
    # than as a lease with money on it.
    #
    # A lease that has ended carries no money at all, in either
    # direction. An over-charge on a lease that has run out is not
    # money the business can get back, because there is nothing left
    # to pay it against, and a shortfall on one is not money the
    # business owes, because the landlord has no review left to ask
    # for it at. Either would be a figure on the book that no reader
    # could act on.
    term_months = _term_months(lease)

    # The differences are collected month by month and then gathered
    # up into one finding per kind. A lease that has been over-charged
    # for two years is one thing that happened, worth one number, and
    # a reader who is handed twenty-four separate lines has to do the
    # summing themselves.
    base_over: list[tuple[int, float, float, float]] = []
    base_under: list[tuple[int, float, float, float]] = []
    service_over: list[tuple[int, float, float]] = []
    service_under: list[tuple[int, float, float]] = []
    base_not_billed: list[tuple[int, float]] = []

    # The base rent is compared against the base rent that was
    # invoiced, and only against the base rent that was invoiced.
    #
    # The months of the lease are not the same thing as the months the
    # base rent was billed for. A month can carry an invoice of some
    # other kind -- a service charge, a rate, a one-off -- and no base
    # rent invoice at all, because the landlord has not billed the rent
    # for that month yet. Reading the base rent for such a month as
    # zero would tell the tenant it owes the rent it was never
    # invoiced for, which is a shortfall the landlord has not created
    # and cannot be blamed for. It would also put the money on the
    # books as a charge the tenant has received and under-paid on,
    # which is a different thing from a charge it has never received.
    #
    # So the comparison runs over the months where base rent was
    # actually invoiced, and the months where it was not are collected
    # separately and reported as their own finding. The money is the
    # same -- the tenant will owe it either way -- but the words are
    # not, and a finance team reading "the landlord has charged less
    # than the lease allows" about a month the landlord never charged
    # for would put a dispute to the landlord that the landlord would
    # rightly refuse.
    for lease_month in sorted(base_invoiced):
        if lease_month > term_months:
            continue
        if ended:
            continue

        due, alternative, note = _base_rent_for(
            lease, readings, lease_month
        )
        invoiced = base_invoiced[lease_month]
        expected = _monthly(due)

        difference = invoiced - expected
        if abs(difference) <= policy.tolerance:
            continue

        if difference > 0:
            base_over.append((lease_month, invoiced, expected, difference))
        else:
            base_under.append((lease_month, invoiced, expected, -difference))

    # The months where the landlord billed something but did not bill
    # the rent. These are months the landlord has simply not invoiced
    # yet, and they are worth telling the business about before the
    # landlord asks for the money rather than after.
    for lease_month in _periods_of(lease, invoices):
        if lease_month > term_months:
            continue
        if ended:
            continue
        if lease_month in base_invoiced:
            continue
        due, alternative, note = _base_rent_for(
            lease, readings, lease_month
        )
        expected = _monthly(due)
        if expected <= policy.tolerance:
            # Nothing is due in this month -- it is a rent-free month,
            # or a month the lease says carries no rent. There is
            # nothing for the landlord to have billed.
            continue
        base_not_billed.append((lease_month, expected))

    # The service charge is checked on its own. Escalations apply to
    # base rent and not to the service charge, and a lease that says
    # so must not have the service charge checked against the
    # escalated base rent.
    for lease_month in sorted(service_invoiced):
        if ended:
            continue
        invoiced = service_invoiced[lease_month]
        expected = _monthly(lease.service_charge)
        difference = invoiced - expected
        if abs(difference) <= policy.tolerance:
            continue
        if difference > 0:
            service_over.append((lease_month, invoiced, difference))
        else:
            service_under.append((lease_month, invoiced, -difference))

    overcharged = (
        sum(item[3] for item in base_over)
        + sum(item[2] for item in service_over)
    )
    undercharged = (
        sum(item[3] for item in base_under)
        + sum(item[2] for item in service_under)
        + sum(item[1] for item in base_not_billed)
    )

    if base_over:
        total = sum(item[3] for item in base_over)
        first = base_over[0]
        last = base_over[-1]
        months = len(base_over)
        findings.append(
            Finding(
                kind=DifferenceKind.OVER_CHARGED,
                amount=total,
                lease_month=first[0],
                months_affected=months,
                reason_text=(
                    f"The base rent has been invoiced above what the lease "
                    f"allows in {months} month"
                    f"{'s' if months != 1 else ''} of the term, "
                    f"from month {first[0]} to month {last[0]}. In month "
                    f"{first[0]} the landlord invoiced {first[1]:,.2f} and "
                    f"the lease allows {first[2]:,.2f}. The landlord has "
                    f"charged {total:,.2f} more than the lease allows."
                ),
                action_text=(
                    f"Put the {total:,.2f} to the landlord and ask for it "
                    f"back in writing, showing the clause that sets the "
                    f"rent."
                ),
            )
        )

    if service_over:
        total = sum(item[2] for item in service_over)
        first = service_over[0]
        months = len(service_over)
        findings.append(
            Finding(
                kind=DifferenceKind.OVER_CHARGED,
                amount=total,
                lease_month=first[0],
                months_affected=months,
                reason_text=(
                    f"The service charge has been invoiced at "
                    f"{first[1]:,.2f} a month where the lease fixes it at "
                    f"{_monthly(lease.service_charge):,.2f}, in "
                    f"{months} month"
                    f"{'s' if months != 1 else ''} of the term. "
                    f"The service charge is a fixed sum under this lease "
                    f"and does not move with the escalation, so the "
                    f"landlord has no clause to point at. The landlord "
                    f"has charged {total:,.2f} more than the lease allows."
                ),
                action_text=(
                    f"Ask the landlord for the {total:,.2f} back. The "
                    f"service charge is a fixed sum and the escalation "
                    f"clause does not touch it."
                ),
            )
        )

    if base_under:
        total = sum(item[3] for item in base_under)
        first = base_under[0]
        last = base_under[-1]
        months = len(base_under)
        findings.append(
            Finding(
                kind=DifferenceKind.UNDER_CHARGED,
                amount=total,
                lease_month=first[0],
                months_affected=months,
                reason_text=(
                    f"The base rent has been invoiced below what the lease "
                    f"allows in {months} month"
                    f"{'s' if months != 1 else ''} of the term, "
                    f"from month {first[0]} to month {last[0]}. In month "
                    f"{first[0]} the landlord invoiced {first[1]:,.2f} and "
                    f"the lease allows {first[2]:,.2f}. The landlord has "
                    f"charged {total:,.2f} less than the lease allows."
                ),
                action_text=(
                    f"Plan for the {total:,.2f} shortfall before the lease "
                    f"ends. If the landlord asks for it at the next "
                    f"review, the lease allows it."
                ),
            )
        )

    if base_not_billed:
        total = sum(item[1] for item in base_not_billed)
        first = base_not_billed[0]
        last = base_not_billed[-1]
        months = len(base_not_billed)
        findings.append(
            Finding(
                kind=DifferenceKind.NOT_BILLED,
                amount=total,
                lease_month=first[0],
                months_affected=months,
                reason_text=(
                    f"The landlord has not billed the base rent for "
                    f"{months} month"
                    f"{'s' if months != 1 else ''} of the term, "
                    f"from month {first[0]} to month {last[0]}. The lease "
                    f"allows {first[1]:,.2f} a month for the rent and the "
                    f"landlord has not invoiced it. This is not an "
                    f"under-charge -- the landlord has not charged less "
                    f"than the lease allows, it has not charged at all "
                    f"yet -- but the money will be asked for, and the "
                    f"business will owe {total:,.2f}."
                ),
                action_text=(
                    f"Check with the landlord that the base rent for "
                    f"those {months} month"
                    f"{'s' if months != 1 else ''} has not been sent, and "
                    f"put {total:,.2f} into the plan for the lease."
                ),
            )
        )

    if service_under:
        total = sum(item[2] for item in service_under)
        first = service_under[0]
        months = len(service_under)
        findings.append(
            Finding(
                kind=DifferenceKind.UNDER_CHARGED,
                amount=total,
                lease_month=first[0],
                months_affected=months,
                reason_text=(
                    f"The service charge has been invoiced at "
                    f"{first[1]:,.2f} a month where the lease fixes it at "
                    f"{_monthly(lease.service_charge):,.2f}. The landlord "
                    f"has charged {total:,.2f} less than the lease allows."
                ),
                action_text=(
                    f"Plan for the {total:,.2f} shortfall before the lease "
                    f"ends."
                ),
            )
        )

    findings.extend(
        _schedule_faults(lease, readings, invoices, policy, ended)
    )
    findings.extend(
        _greater_of_findings(lease, readings, invoices, policy, ended)
    )

    amount_at_stake = overcharged + undercharged

    verdict = _verdict_for(
        lease, findings, overcharged, undercharged, review_due, ended, policy
    )

    return LeaseAssessment(
        lease=lease,
        findings=tuple(findings),
        verdict=verdict,
        overcharged=overcharged,
        undercharged=undercharged,
        amount_at_stake=amount_at_stake,
        severity=_severity_for(amount_at_stake, policy),
        ended=ended,
        review_due=review_due,
    )


def _schedule_faults(
    lease: Lease,
    readings: tuple[IndexReading, ...],
    invoices: tuple[Invoice, ...],
    policy: Policy,
    ended: bool,
) -> list[Finding]:
    """The faults in the schedule itself.

    These are not over-charges and not under-charges. They are the
    case where the whole ladder of rents is built wrongly, and the
    money each month is wrong is a consequence of that rather than the
    finding itself.
    """
    faults: list[Finding] = []

    if lease.escalation_type in (EscalationType.CPI, EscalationType.GREATER_OF):
        if not readings:
            faults.append(
                Finding(
                    kind=DifferenceKind.SCHEDULE_FAULT,
                    amount=0.0,
                    reason_text=(
                        f"The lease indexes the rent to "
                        f"{lease.index_source or 'an index'} and there is "
                        f"no reading on the file, so the escalated rent "
                        f"cannot be worked out at all."
                    ),
                    action_text=(
                        f"Get the index readings for the term on the file "
                        f"before anyone pays a reviewed rent."
                    ),
                )
            )
        else:
            # Only the reviews that have actually been billed are
            # worth a fault. A review five years out with no invoice
            # against it is not a problem the business has today, and
            # raising it would bury the reviews that are.
            billed_months = set(_periods_of(lease, invoices))
            governed = _months_governed_by(lease, billed_months)
            term_months = _term_months(lease)
            for review, first, last in _review_months(lease):
                if ended:
                    break
                reading = _cpi_for(readings, review, lease.index_period)
                if reading is not None:
                    continue
                if first > term_months:
                    continue
                if not any(first <= month <= last for month in governed):
                    continue
                faults.append(
                    Finding(
                        kind=DifferenceKind.SCHEDULE_FAULT,
                        amount=0.0,
                        reason_text=(
                            f"The lease indexes the rent and the "
                            f"reading for the review on "
                            f"{review.isoformat()} is not on the file, "
                            f"so the rent for that year cannot be "
                            f"worked out from the lease."
                        ),
                        action_text=(
                            f"Get the index reading for "
                            f"{review.isoformat()} and agree it with "
                            f"the landlord in writing."
                        ),
                    )
                )

    # A rent-free period that has been invoiced at full rent. The
    # rent-free period is a concession the lease gives, and it is
    # given once: a schedule that discounts the rent for the free
    # period and also starts the escalations from the discounted base
    # has counted it twice.
    free_months = lease.rent_free_months
    if free_months > 0:
        for lease_month in range(1, free_months + 1):
            invoiced = _invoiced_for(
                invoices, lease.lease_id, ChargeKind.BASE_RENT
            ).get(lease_month, 0.0)
            if invoiced > policy.tolerance:
                faults.append(
                    Finding(
                        kind=DifferenceKind.SCHEDULE_FAULT,
                        amount=0.0,
                        lease_month=lease_month,
                        reason_text=(
                            f"Month {lease_month} of the lease is one of "
                            f"the {free_months} rent-free months and the "
                            f"landlord invoiced {invoiced:,.2f} for it. "
                            f"The rent-free period is given once and "
                            f"cannot also be counted in the base the "
                            f"escalations are worked out from."
                        ),
                        action_text=(
                            f"Have the rent-free period shown on the "
                            f"schedule, and make sure the escalations "
                            f"start from the end of it rather than from "
                            f"the start of the term."
                        ),
                    )
                )

    return faults


def _greater_of_findings(
    lease: Lease,
    readings: tuple[IndexReading, ...],
    invoices: tuple[Invoice, ...],
    policy: Policy,
    ended: bool,
) -> list[Finding]:
    """What the tenant was entitled to argue for on a greater-of lease.

    The lease says the **greater** of two figures is payable, and the
    landlord charges the greater. That is not a mistake and there is
    no money to claim back.

    It is still worth saying what the lower figure was, because that
    is what the tenant was entitled to argue for, and a reader who
    only sees the greater has no idea there was an alternative. A tool
    that computed the greater and never showed the alternative has
    thrown away the one thing the reader needed.
    """
    if lease.escalation_type is not EscalationType.GREATER_OF:
        return []

    findings: list[Finding] = []
    billed_months = set(_periods_of(lease, invoices))
    governed = _months_governed_by(lease, billed_months)
    for escalations, (review, first, last) in enumerate(
        _review_months(lease), start=1
    ):
        if ended:
            break
        if not any(first <= month <= last for month in governed):
            continue
        reading = _cpi_for(readings, review, lease.index_period)
        if reading is None:
            continue
        multiplier = _cpi_multiplier(lease, readings, escalations)
        if multiplier is None:
            continue
        indexed = _escalation_base(lease) * multiplier
        floor = lease.greater_of_floor
        if indexed < floor:
            # The fixed figure is the greater of the two, so there is
            # no alternative to argue for: the landlord has taken the
            # figure the lease makes payable.
            continue
        findings.append(
            Finding(
                kind=DifferenceKind.GREATER_OF_CHOSEN,
                amount=0.0,
                reason_text=(
                    f"At the review on {review.isoformat()} the lease "
                    f"makes the greater of the fixed figure and the "
                    f"index payable. The index gives "
                    f"{_monthly(indexed):,.2f} a month and the fixed "
                    f"figure gives {_monthly(floor):,.2f} a month, and "
                    f"the landlord has charged the index figure, which "
                    f"is what the lease requires. There is nothing to "
                    f"claim back, but the tenant was entitled to argue "
                    f"for the lower figure if the review is disputed."
                ),
                action_text=(
                    f"Agree the index reading for {review.isoformat()} "
                    f"with the landlord in writing, so that the review "
                    f"is not reopened on the next one."
                ),
                alternative_amount=_monthly(floor),
            )
        )
    return findings


def _verdict_for(
    lease: Lease,
    findings: tuple[Finding, ...],
    overcharged: float,
    undercharged: float,
    review_due: bool,
    ended: bool,
    policy: Policy,
) -> Verdict:
    """What the business should do about the lease.

    The order of the tests matters. A lease that has ended is closed
    whatever else is true of it: there is no more rent to be invoiced
    and no more rent to be paid, so nothing can be done about it.
    """
    if ended:
        return Verdict.CLOSED

    schedule_faults = [
        finding
        for finding in findings
        if finding.kind is DifferenceKind.SCHEDULE_FAULT
    ]
    if schedule_faults:
        return Verdict.CORRECT_THE_SCHEDULE

    if overcharged > 0:
        # A sub-lease is different. The tenant is not the head tenant
        # and cannot usually claim against the head lease, so the
        # over-charge is found and reported but it is not something
        # the business can claim back on its own.
        if lease.is_sublease and not policy.sublease_claimable:
            return Verdict.DISPUTE_THE_HEAD_TENANT
        return Verdict.DISPUTE

    if undercharged > 0:
        return Verdict.PLAN_FOR_SHORTFALL

    if any(
        finding.kind is DifferenceKind.GREATER_OF_CHOSEN for finding in findings
    ):
        return Verdict.AGREE_THE_READING

    if not review_due:
        return Verdict.WAIT_FOR_REVIEW

    return Verdict.ACCEPT


def assess(book: Book) -> tuple[LeaseAssessment, ...]:
    """Work out what is wrong with every lease in the book."""
    return tuple(
        assess_lease(lease, book.invoices, book.index_readings, book.policy)
        for lease in book.leases
    )


def total_overcharged(assessments: tuple[LeaseAssessment, ...]) -> float:
    """What the landlords have taken that the leases did not allow.

    This is money the business can get back, and it is never added to
    the shortfall: the two are two different books, and a reader who
    compared them would be comparing money owed with money owed the
    other way.
    """
    return sum(assessment.overcharged for assessment in assessments)


def total_undercharged(assessments: tuple[LeaseAssessment, ...]) -> float:
    """What the landlords have not taken that the leases allowed.

    This is money the business owes, or will owe at the next review.
    """
    return sum(assessment.undercharged for assessment in assessments)


def overcharged_count(assessments: tuple[LeaseAssessment, ...]) -> int:
    """How many leases the over-charge total covers."""
    return sum(1 for assessment in assessments if assessment.overcharged > 0.0)


def undercharged_count(assessments: tuple[LeaseAssessment, ...]) -> int:
    """How many leases the shortfall total covers."""
    return sum(1 for assessment in assessments if assessment.undercharged > 0.0)


def difference_counts(
    assessments: tuple[LeaseAssessment, ...],
) -> dict[DifferenceKind, int]:
    """How many of each kind of difference there are on the book."""
    counts: dict[DifferenceKind, int] = {}
    for assessment in assessments:
        for finding in assessment.findings:
            counts[finding.kind] = counts.get(finding.kind, 0) + 1
    return counts


def worst_severity(assessments: tuple[LeaseAssessment, ...]) -> Severity:
    """The worst severity in the book."""
    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    if not assessments:
        return Severity.NONE
    return min((assessment.severity for assessment in assessments), key=order.get)
