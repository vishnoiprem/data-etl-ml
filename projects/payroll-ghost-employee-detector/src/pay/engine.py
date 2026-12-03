"""The judgement.

Who is on the payroll but should not be, which payments are above the
band for the role, what each of those is worth, and what the business
should do about them.

Most of the work in here is about not being wrong in a way that costs
the business money or its credibility. A tool that flags a legitimate
final payment, or a couple who share a bank account, or an employee on
a long-running leave, is a tool the reader learns to ignore -- and then
it is not catching anything at all. The rules below are narrow on
purpose.
"""

from __future__ import annotations

from datetime import date, timedelta

from pay.model import (
    Action,
    Book,
    Employee,
    EmployeeAssessment,
    EmployeeStatus,
    Finding,
    FindingKind,
    MoneyTreatment,
    Payment,
    PaymentType,
    Policy,
    Severity,
)


def _severity_for(amount: float, policy: Policy) -> Severity:
    """How much a finding is worth worrying about.

    The band is cut on the **money at stake** -- the same money the
    row prints. This is worth being explicit about, because the two
    obvious alternatives are both wrong.

    Cutting on a count of employees would measure how many people the
    reader has to phone, not how much money is going out of the door,
    and a payroll run can have a hundred small problems and one large
    one, and the large one is the one that matters.

    Cutting on a rate would be worse still, but there is no rate here:
    everything the tool reports is a sum of money, so the band is cut
    on the sum.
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


def _period_start(period: str) -> date | None:
    """The first day of a period, where the period is a month.

    A period is written as a year and a month, "2025-11". This is what
    tells the tool whether a payment is for work done before somebody
    left or entirely after.
    """
    parts = period.split("-")
    if len(parts) != 2:
        return None
    try:
        return date(int(parts[0]), int(parts[1]), 1)
    except ValueError:
        return None


def _period_is_after_termination(
    employee: Employee,
    payment: Payment,
    book: Book,
) -> bool:
    """Whether this payment was made after the employee left.

    Two things have to be true.

    The first is the **pay date of the run the payment was made on**.
    The comparison is against the pay date, not against the period end
    and not against today. Someone who left on the tenth of the month
    is owed pay for the nine days they worked, and the run that pays
    it is not a ghost payment.

    The second is that the period the payment is for **starts** after
    the termination. A payment for the month somebody left in covers
    the days they worked as well as the days they did not, so it is
    not a ghost payment -- even though the money went out after they
    left. Only a period that begins once they are gone is money paid
    to somebody who is not there.

    The pay date of the run the payment belongs to is looked up, not
    the pay date of the run under review. A book carries the earlier
    runs as well, and a payment from one of those is judged against
    the day that run was paid.
    """
    if employee.terminated_on is None:
        return False
    run = book.run_for(payment.run_id)
    if run is None:
        return False
    if run.pay_date <= employee.terminated_on:
        return False

    period_start = _period_start(payment.period)
    if period_start is None:
        # Without a period to go on, the pay date is all there is.
        return True
    return period_start > employee.terminated_on


def _terminated_still_paid(
    employee: Employee,
    payment: Payment,
    book: Book,
) -> Finding | None:
    """A terminated employee who is still being paid.

    The final payment is the exception that matters most. When
    somebody leaves, the business owes them accrued holiday, a final
    timesheet, and anything else outstanding. The payroll marks that
    one payment as final and the run after it should have nothing on
    it. So a payment marked final for a terminated employee is
    legitimate, and charging for it would be claiming back money the
    business owes the employee.

    The other case is the real ghost: a payment for a period after the
    employee left, not marked final, going out to a person who does
    not work here any more.
    """
    if not employee.is_terminated():
        return None
    if not _period_is_after_termination(employee, payment, book):
        return None

    if payment.is_final_payment:
        # The payroll has said this is the last payment for the
        # employee. That is what a final payment is, and it is
        # legitimate: it is the accrued holiday and the last
        # timesheet. It is not a ghost payment and it is not charged.
        return None

    run = book.run_for(payment.run_id)
    paid_on = run.pay_date.isoformat() if run is not None else "on this run"
    reason = (
        f"{employee.name} left on {employee.terminated_on.isoformat()} and "
        f"this payment for {payment.period} was made {paid_on}, after "
        f"that. The payroll is still paying an employee who does not "
        f"work here any more."
    )
    return Finding(
        kind=FindingKind.TERMINATED_STILL_PAID,
        employee_id=employee.employee_id,
        payment=payment,
        amount=payment.gross_amount,
        treatment=MoneyTreatment.RECOVERABLE,
        reason_text=reason,
        action_text=(
            f"Stop the payment, and take {payment.gross_amount:,.2f} back "
            f"if it has already gone out."
        ),
        action=Action.RECOVER,
    )


def _duplicate_account_findings(
    employee: Employee,
    payment: Payment,
    book: Book,
) -> list[Finding]:
    """Two employee records paid into the same account in the same period.

    The key is the **account plus the period**, and only the payment
    types the business counts as earnings. Both halves of that matter.

    The period: two employees paid into the same account in different
    periods are two ordinary payments. A couple on a joint account are
    paid on different days, so their payments sit in different
    periods and are not a duplicate at all.

    The earnings types: an expense reimbursement is money the business
    owes back, not earnings, and two of them into one account is two
    employees being reimbursed.

    An account the business already knows is shared is not a finding
    either. The business has said "we know this one".
    """
    findings: list[Finding] = []
    if not payment.is_earnings(book.policy.earnings_types):
        return findings

    account = book.account_for(payment.account_last4)
    if account is not None and account.shared_account:
        # The business knows this account is shared. Flagging it would
        # be flagging something that has already been looked at.
        return findings

    # Find the other employees paid into this account, in this period,
    # on an earnings payment.
    others: list[tuple[Employee, Payment]] = []
    for other_payment in book.payments:
        if other_payment.account_last4 != payment.account_last4:
            continue
        if other_payment.period != payment.period:
            # A different period is not a duplicate. Two employees on a
            # joint account are paid in different periods and that is
            # how it should be.
            continue
        if not other_payment.is_earnings(book.policy.earnings_types):
            continue
        if other_payment.employee_id == payment.employee_id:
            continue
        other_employee = book.employee_for(other_payment.employee_id)
        if other_employee is None:
            continue
        others.append((other_employee, other_payment))

    if not others:
        return findings

    # Report the duplicate against the employee whose id sorts first,
    # so that the same pair of employees is not reported twice and the
    # money is not counted twice.
    #
    # Where three employees are paid into one account, the first one
    # gets a single finding naming the other two. It would be
    # misleading to give that employee two findings about the same
    # payment: the reader would see two problems where there is one
    # account being paid three times, and the money would look like
    # two recoveries when it is one.
    first = min(
        (employee.employee_id, *(other.employee_id for other, _ in others))
    )
    if employee.employee_id != first:
        return findings

    # The money at stake is the whole of the account's payments for
    # the period, less the one payment that is most likely to be the
    # legitimate one. Which one that is cannot be known from the
    # payroll, so the largest is left alone and the rest is the money
    # the business may be able to get back.
    #
    # With two employees this is the smaller of the two payments,
    # which is the same answer as "the payment that is not the
    # largest".
    payments_in = [payment, *(other_payment for _, other_payment in others)]
    amounts = sorted(
        (p.gross_amount for p in payments_in), reverse=True
    )
    amount = sum(amounts[1:])

    other_names = ", ".join(other.name for other, _ in others)
    if len(others) == 1:
        reason = (
            f"{employee.name} and {other_names} are both paid into "
            f"account {payment.account_last4} in {payment.period}. Two "
            f"employee records are being paid out of one account, so one "
            f"of them is being paid money that is not its own, or the "
            f"same person is on the payroll twice."
        )
    else:
        reason = (
            f"{employee.name} and {other_names} are all paid into "
            f"account {payment.account_last4} in {payment.period}. "
            f"More than one employee record is being paid out of one "
            f"account, so some of them are being paid money that is not "
            f"theirs, or the same person is on the payroll more than "
            f"once."
        )
    findings.append(
        Finding(
            kind=FindingKind.DUPLICATE_ACCOUNT,
            employee_id=employee.employee_id,
            payment=payment,
            amount=amount,
            treatment=MoneyTreatment.RECOVERABLE,
            reason_text=reason,
            action_text=(
                f"Check which of the records on account "
                f"{payment.account_last4} is right, and recover "
                f"{amount:,.2f} if it is a duplicate payment."
            ),
            action=Action.RECOVER,
        )
    )
    return findings


def _wrong_account_finding(
    employee: Employee,
    payment: Payment,
    book: Book,
) -> Finding | None:
    """The money goes to an account that is not the employee's.

    The payroll's payment record carries the account the money went
    to. The staff record carries the account the employee's pay is
    supposed to go to. Where the two disagree, the money has gone
    somewhere the business did not intend, which is how a ghost
    employee's pay ends up in somebody else's account and nobody
    notices for years.
    """
    if not employee.account_last4:
        return None
    if payment.account_last4 == employee.account_last4:
        return None

    reason = (
        f"The staff record has {employee.name}'s pay going to account "
        f"{employee.account_last4}, and this payment went to account "
        f"{payment.account_last4}. The money has gone to an account that "
        f"is not this employee's."
    )
    return Finding(
        kind=FindingKind.WRONG_ACCOUNT,
        employee_id=employee.employee_id,
        payment=payment,
        amount=payment.gross_amount,
        treatment=MoneyTreatment.RECOVERABLE,
        reason_text=reason,
        action_text=(
            f"Confirm the account with {employee.name} and recover "
            f"{payment.gross_amount:,.2f} if it is not theirs."
        ),
        action=Action.CONFIRM_ACCOUNT,
    )


def _no_timesheet_finding(
    employee: Employee,
    payment: Payment,
    book: Book,
) -> Finding | None:
    """A payment with nothing behind it.

    This is a different finding from a salary ghost, and the two are
    kept apart. A salary ghost is somebody who should not be on the
    payroll at all. This is somebody who is on the payroll, is being
    paid for hours, and has no timesheet to show what the hours were.

    It only applies to payments for hours -- an hourly or overtime
    payment. A salaried employee has no timesheet and is not expected
    to have one, so a missing timesheet on a salary payment is not a
    finding at all.
    """
    if payment.type not in (PaymentType.HOURLY, PaymentType.OVERTIME):
        return None
    if payment.has_timesheet:
        return None
    if book.timesheet_for(employee.employee_id, payment.period) is not None:
        # There is a timesheet on file for this employee in this
        # period, even though the payment record does not carry the
        # flag. The flag is a payroll note; the file is the evidence.
        return None

    reason = (
        f"{employee.name} was paid {payment.hours_paid:,.2f} hours in "
        f"{payment.period} and there is no timesheet on file for that "
        f"period. The payment has nothing behind it."
    )
    return Finding(
        kind=FindingKind.NO_TIMESHEET,
        employee_id=employee.employee_id,
        payment=payment,
        amount=payment.gross_amount,
        treatment=MoneyTreatment.RECOVERABLE,
        reason_text=reason,
        action_text=(
            f"Ask for the timesheet for {payment.period}, and recover "
            f"{payment.gross_amount:,.2f} if it does not exist."
        ),
        action=Action.RECOVER,
    )


def _hours_jump_finding(
    employee: Employee,
    payment: Payment,
    book: Book,
) -> Finding | None:
    """The hours jumped sharply and nobody asked.

    This is a query, not a loss. The hours were paid and the money was
    earned; what is missing is the question. So the money is not
    recoverable and it is not added to the recovery total.

    The rule only applies to a payment whose hours are evidenced -- a
    salaried employee has no hours to jump, and a payment with no
    timesheet behind it has already been reported as such. Reporting
    both would be the same piece of evidence counted twice, and the
    two would be added together into a single number that is neither.
    """
    if payment.type not in (PaymentType.HOURLY, PaymentType.OVERTIME):
        return None

    threshold = book.policy.hours_jump_threshold
    if payment.hours_paid <= threshold:
        return None

    if not payment.has_timesheet:
        # There is no timesheet behind this payment at all, so there
        # is nothing to compare the hours paid against. The absence of
        # a timesheet is the other rule's job, and reporting it twice
        # would put the same money on the book twice under two names.
        return None

    timesheet = book.timesheet_for(employee.employee_id, payment.period)
    if timesheet is not None and timesheet.hours_worked < payment.hours_paid:
        # The timesheet says fewer hours than were paid, so the jump
        # is not a jump at all -- it is a difference between the
        # hours worked and the hours paid, which is worth chasing for
        # a different reason and is not what this rule is for.
        return None

    reason = (
        f"{employee.name} was paid {payment.hours_paid:,.2f} hours in "
        f"{payment.period}, above the {threshold:,.2f} hours the "
        f"business queries. Nobody asked why."
    )
    return Finding(
        kind=FindingKind.HOURS_JUMP,
        employee_id=employee.employee_id,
        payment=payment,
        amount=payment.gross_amount,
        treatment=MoneyTreatment.QUERY_ONLY,
        reason_text=reason,
        action_text=(
            f"Ask {employee.name}'s manager where the extra hours came "
            f"from before the next run."
        ),
        action=Action.QUERY_HOURS,
    )


def _above_band_finding(
    employee: Employee,
    payment: Payment,
    book: Book,
) -> Finding | None:
    """The pay is above the band the business pays for the role.

    This is a query and not a loss. The employee did the work and the
    money was earned, so it cannot be recovered. Reporting it as
    money owed back would be the classic over-claim, and it would
    swamp the real recoveries on the book.
    """
    band = book.band_for(employee.role)
    if band is None:
        return None

    # The band is a band on the year, so it is compared with the
    # employee's annual pay, not with one payment. A monthly payment
    # is a twelfth of a year, so the payment is annualised before the
    # comparison; comparing a monthly payment with an annual band
    # would call every salaried employee below the band and the rule
    # would never fire.
    #
    # A final payment is not a period of pay at all. It is the accrued
    # holiday and the last timesheet, made once on the way out.
    # Annualising it would multiply one-off money by twelve and call
    # a controller's final payment a salary above the band.
    if payment.is_final_payment:
        return None

    if employee.pay_schedule == "fortnightly":
        periods_per_year = 26.0
    else:
        periods_per_year = 12.0
    annualised = payment.gross_amount * periods_per_year
    if annualised <= band.max_annual:
        return None

    over = annualised - band.max_annual
    reason = (
        f"{employee.name} is paid {annualised:,.2f} a year as a "
        f"{employee.role}, and the band for that role runs to "
        f"{band.max_annual:,.2f}. The pay is {over:,.2f} a year above "
        f"the top of the band."
    )
    return Finding(
        kind=FindingKind.ABOVE_BAND,
        employee_id=employee.employee_id,
        payment=payment,
        amount=payment.gross_amount,
        treatment=MoneyTreatment.QUERY_ONLY,
        reason_text=reason,
        action_text=(
            f"Check whether {employee.name}'s band should be raised, or "
            f"whether the pay was set by mistake."
        ),
        action=Action.ADJUST_BAND,
    )


def _findings_for(
    employee: Employee,
    payment: Payment,
    book: Book,
) -> list[Finding]:
    """Everything wrong with one payment to one employee.

    The rules come in two groups and the order matters.

    The first group says the payment itself is wrong: a leaver still
    on the run, a duplicate account, an account that is not the
    employee's, hours with nothing behind them. The money on these
    can be recovered.

    The second group says the pay looks wrong but the work was done:
    the pay is above the band, or the hours jumped. The money on
    these cannot be recovered.

    A payment that is in the first group is **not** put into the
    second group as well. Both groups price the same payment, so
    putting it in both would count the same money twice: once as a
    recovery and once as a query. The reader would then have two
    figures that describe one payment, and would have to work out for
    themselves that they are the same money -- which is exactly the
    kind of arithmetic a report should not leave to its reader.
    """
    findings: list[Finding] = []

    terminated = _terminated_still_paid(employee, payment, book)
    if terminated is not None:
        findings.append(terminated)

    findings.extend(_duplicate_account_findings(employee, payment, book))

    wrong_account = _wrong_account_finding(employee, payment, book)
    if wrong_account is not None:
        findings.append(wrong_account)

    no_timesheet = _no_timesheet_finding(employee, payment, book)
    if no_timesheet is not None:
        findings.append(no_timesheet)

    # The payment is already counted as money the business can get
    # back. Putting it in the query figures as well would count the
    # same money twice, and the two totals would not add up to
    # anything the reader could act on.
    if any(
        finding.treatment is MoneyTreatment.RECOVERABLE for finding in findings
    ):
        return findings

    hours_jump = _hours_jump_finding(employee, payment, book)
    if hours_jump is not None:
        findings.append(hours_jump)

    above_band = _above_band_finding(employee, payment, book)
    if above_band is not None:
        findings.append(above_band)

    return findings


def _deduplicate_findings(findings: list[Finding]) -> list[Finding]:
    """The same finding about the same payment, only once.

    A rule can be reached from more than one direction -- a payment
    can be caught by two employees' side of a duplicate, for instance.
    The same kind of finding about the same payment is one piece of
    evidence, and counting it twice would put the same money on the
    book twice.
    """
    seen: set[tuple[FindingKind, str, str, str]] = set()
    kept: list[Finding] = []
    for finding in findings:
        key = (
            finding.kind,
            finding.employee_id,
            finding.payment.run_id,
            finding.payment.type.value,
        )
        if key in seen:
            continue
        seen.add(key)
        kept.append(finding)
    return kept


def _payment_in_scope(payment: Payment, book: Book) -> bool:
    """Whether this payment has been paid as at the review date.

    The review is done as at a date, and a payment that goes out after
    that date has not been paid yet as far as this review is
    concerned. A book can carry the payments of a run that is still
    in flight, and counting those would put money on the book that
    the business has not yet spent.

    A review with no date set covers everything: the business has not
    said where to stop, so the tool does not stop for it.
    """
    as_at = book.policy.as_at
    if as_at is None:
        return True
    run = book.run_for(payment.run_id)
    if run is None:
        return True
    return run.pay_date <= as_at


def _money_at_stake(
    findings: list[Finding],
    treatment: MoneyTreatment,
) -> float:
    """What the findings of one kind come to, counting each payment once.

    A payment can carry more than one finding -- it can be a ghost
    payment *and* one that went to the wrong account -- and each of
    those findings is a real problem. But the money is the money: one
    payment is one amount, and adding it twice would tell the reader
    the business is owed twice what it is owed.

    So the figure is the sum of the **payments** that carry a finding
    of this kind, not the sum of the findings. Each payment is
    counted once, at the amount the first finding on it put forward.
    The duplicate rule puts forward the smaller of the two payments,
    which is the right figure for a duplicate, so the first finding
    on a payment is the one whose amount is used.
    """
    amounts: dict[tuple[str, str, str], float] = {}
    for finding in findings:
        if finding.treatment is not treatment:
            continue
        key = (
            finding.payment.run_id,
            finding.employee_id,
            finding.payment.type.value,
        )
        # The first finding on a payment is the one whose amount is
        # used. The duplicate rule puts forward the smaller of the two
        # payments, which is the right figure for a duplicate, so a
        # later finding on the same payment must not replace it.
        amounts.setdefault(key, finding.amount)
    return sum(amounts.values())


def assess_employee(
    employee: Employee,
    book: Book,
) -> EmployeeAssessment:
    """Work out what is wrong with one employee's payments on the run."""
    findings: list[Finding] = []
    for payment in book.payments:
        if payment.run_id != book.run.run_id:
            continue
        if payment.employee_id != employee.employee_id:
            continue
        if not _payment_in_scope(payment, book):
            continue
        findings.extend(_findings_for(employee, payment, book))
    findings = _deduplicate_findings(findings)

    recoverable = _money_at_stake(findings, MoneyTreatment.RECOVERABLE)
    query = _money_at_stake(findings, MoneyTreatment.QUERY_ONLY)

    return EmployeeAssessment(
        employee=employee,
        findings=tuple(findings),
        recoverable_amount=recoverable,
        query_amount=query,
        severity=_severity_for(
            recoverable if recoverable > 0.0 else query, book.policy
        ),
    )


def assess(book: Book) -> tuple[EmployeeAssessment, ...]:
    """Work out what is wrong with every employee on the run.

    Only the employees who are on the run are assessed. An employee in
    the staff record who has no payment on this run has nothing to be
    wrong about here, and putting them on the book would make the
    totals cover people the reader cannot see.
    """
    paid_ids = {
        payment.employee_id
        for payment in book.payments
        if payment.run_id == book.run.run_id
        and _payment_in_scope(payment, book)
    }
    return tuple(
        assess_employee(employee, book)
        for employee in book.employees
        if employee.employee_id in paid_ids
    )


def finding_counts(
    assessments: tuple[EmployeeAssessment, ...],
) -> dict[FindingKind, int]:
    """How many of each kind of finding there are on the book."""
    counts: dict[FindingKind, int] = {}
    for assessment in assessments:
        for finding in assessment.findings:
            counts[finding.kind] = counts.get(finding.kind, 0) + 1
    return counts


def total_recoverable(assessments: tuple[EmployeeAssessment, ...]) -> float:
    """The money the business can get back.

    This is only the money that can be recovered. Money paid above the
    band for a role is not added to it: the work was done, and a
    number that included it would be a claim the business cannot make.
    """
    return sum(assessment.recoverable_amount for assessment in assessments)


def total_query(assessments: tuple[EmployeeAssessment, ...]) -> float:
    """The money that was paid and is worth asking about.

    This is never added to the recovery. The two are different things
    and the reader has to be able to see each of them on its own.
    """
    return sum(assessment.query_amount for assessment in assessments)


def recoverable_count(assessments: tuple[EmployeeAssessment, ...]) -> int:
    """How many employees the recovery figure covers."""
    return sum(
        1 for assessment in assessments if assessment.recoverable_amount > 0.0
    )


def query_count(assessments: tuple[EmployeeAssessment, ...]) -> int:
    """How many employees the query figure covers."""
    return sum(1 for assessment in assessments if assessment.query_amount > 0.0)


def worst_severity(assessments: tuple[EmployeeAssessment, ...]) -> Severity:
    """The worst severity on the book."""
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


def clean_count(assessments: tuple[EmployeeAssessment, ...]) -> int:
    """How many employees on the run have nothing wrong with them."""
    return sum(1 for assessment in assessments if assessment.is_clean)
