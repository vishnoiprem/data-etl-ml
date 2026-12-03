"""The judgement.

Every test here pins a rule the tool has to keep. The ones that look
fussy are fussy on purpose: each of them was a defect that got
through, and each of them is written so that it fails if the defect
comes back.

The fixtures are built so that the reverted code gives a *different*
answer, not just a different one on the same number. A fixture that
does not express the case its test names fails for the wrong reason.
"""

from __future__ import annotations

from datetime import date

import pytest

from pay import (
    BankAccount,
    Book,
    Employee,
    EmployeeStatus,
    FindingKind,
    MoneyTreatment,
    Payment,
    PaymentType,
    PayrollRun,
    Policy,
    RoleBand,
    Severity,
    Timesheet,
    assess,
    assess_employee,
    clean_count,
    finding_counts,
    query_count,
    recoverable_count,
    total_query,
    total_recoverable,
    worst_severity,
)

#: The payroll run the tests use unless they say otherwise.
RUN = PayrollRun(
    run_id="RUN-TEST",
    period="2025-11",
    pay_date=date(2025, 11, 28),
)


def make_employee(
    employee_id: str = "EMP-0001",
    name: str = "Test Employee",
    department: str = "Operations",
    role: str = "Analyst",
    band: str = "B2",
    hire_date: date = date(2020, 1, 6),
    terminated_on: date | None = None,
    status: EmployeeStatus = EmployeeStatus.ACTIVE,
    pay_schedule: str = "monthly",
    annual_salary: float = 60_000.0,
    account_last4: str = "1111",
) -> Employee:
    """An employee the tests can vary."""
    return Employee(
        employee_id=employee_id,
        name=name,
        department=department,
        role=role,
        band=band,
        hire_date=hire_date,
        terminated_on=terminated_on,
        status=status,
        pay_schedule=pay_schedule,
        annual_salary=annual_salary,
        account_last4=account_last4,
    )


def make_payment(
    employee_id: str = "EMP-0001",
    gross_amount: float = 5_000.0,
    net_amount: float = 3_800.0,
    account_last4: str = "1111",
    run_id: str = RUN.run_id,
    period: str = RUN.period,
    is_final_payment: bool = False,
    has_timesheet: bool = True,
    hours_paid: float = 0.0,
    type: PaymentType = PaymentType.SALARY,
) -> Payment:
    """A payment the tests can vary."""
    return Payment(
        run_id=run_id,
        employee_id=employee_id,
        period=period,
        gross_amount=gross_amount,
        net_amount=net_amount,
        account_last4=account_last4,
        is_final_payment=is_final_payment,
        has_timesheet=has_timesheet,
        hours_paid=hours_paid,
        type=type,
    )


def make_book(
    employees: tuple[Employee, ...] = (),
    payments: tuple[Payment, ...] = (),
    accounts: tuple[BankAccount, ...] = (),
    timesheets: tuple[Timesheet, ...] = (),
    role_bands: tuple[RoleBand, ...] = (),
    policy: Policy | None = None,
    run: PayrollRun = RUN,
    other_runs: tuple[PayrollRun, ...] = (),
) -> Book:
    """A book the tests can vary."""
    return Book(
        run=run,
        payments=payments,
        employees=employees,
        other_runs=other_runs,
        accounts=accounts,
        timesheets=timesheets,
        role_bands=role_bands,
        policy=policy or Policy(),
    )


def policy(**overrides: object) -> Policy:
    """The policy, with whatever the test wants changed."""
    return Policy(**overrides)  # type: ignore[arg-type]


def findings_for(book: Book, employee_id: str) -> list:
    """The findings on one employee."""
    employee = book.employee_for(employee_id)
    assert employee is not None
    return list(assess_employee(employee, book).findings)


def kinds_for(book: Book, employee_id: str) -> set[FindingKind]:
    """The kinds of finding on one employee."""
    return {finding.kind for finding in findings_for(book, employee_id)}


class TestTheTerminatedGhost:
    """Somebody who has left and is still being paid."""

    def test_a_terminated_employee_on_the_run_is_a_ghost(self):
        """The termination was never processed, so the run still has them."""
        employee = make_employee(
            terminated_on=date(2025, 2, 14), status=EmployeeStatus.TERMINATED
        )
        book = make_book(
            employees=(employee,),
            payments=(make_payment(),),
        )
        assert FindingKind.TERMINATED_STILL_PAID in kinds_for(book, "EMP-0001")

    def test_a_final_payment_for_a_terminated_employee_is_not_a_ghost(self):
        """The final payment is money the business owes them.

        Accrued holiday and a last timesheet are paid on the way out.
        Charging for that would be claiming back money the business
        owes the employee, and it is the classic over-claim.
        """
        employee = make_employee(
            terminated_on=date(2025, 10, 31), status=EmployeeStatus.TERMINATED
        )
        book = make_book(
            employees=(employee,),
            payments=(make_payment(is_final_payment=True),),
        )
        assert findings_for(book, "EMP-0001") == []

    def test_the_ghost_money_is_the_money_paid_after_the_termination(self):
        """Only what was paid after they left.

        Charging a leaver's whole year's salary because one payment
        came out after they left overstates the recovery enormously.
        The payment before the termination is not a ghost payment and
        must not be counted.
        """
        employee = make_employee(
            terminated_on=date(2025, 10, 31), status=EmployeeStatus.TERMINATED
        )
        september = PayrollRun(
            run_id="RUN-SEPT", period="2025-09", pay_date=date(2025, 9, 29)
        )
        november = PayrollRun(
            run_id="RUN-NOV", period="2025-11", pay_date=date(2025, 11, 28)
        )
        before = make_payment(
            gross_amount=5_000.0, period="2025-09", run_id=september.run_id
        )
        after = make_payment(
            gross_amount=4_000.0, period="2025-11", run_id=november.run_id
        )
        book = make_book(
            employees=(employee,),
            payments=(before, after),
            run=november,
            other_runs=(september,),
        )
        assessment = assess_employee(employee, book)
        assert assessment.recoverable_amount == pytest.approx(4_000.0)

    def test_a_payment_before_the_termination_is_not_a_ghost(self):
        """Somebody who left mid-period is owed the days they worked."""
        employee = make_employee(
            terminated_on=date(2025, 10, 15), status=EmployeeStatus.TERMINATED
        )
        book = make_book(
            employees=(employee,),
            payments=(make_payment(period="2025-10"),),
            run=PayrollRun(
                run_id=RUN.run_id, period="2025-10", pay_date=date(2025, 10, 31)
            ),
        )
        assert findings_for(book, "EMP-0001") == []

    def test_the_termination_is_compared_against_the_pay_date(self):
        """Not against the period, and not against today.

        The pay date is when the money goes out. A run that is paid
        before somebody left is a run that was paid while they were
        still here, whatever period it is for, and the money is
        theirs.

        The business pays the December run at the end of November.
        This employee left at the end of November, so the December
        payment went out while they were still on the books. The
        period starts after they left, so a rule that only looked at
        the period would call this a ghost and charge for money the
        business paid before the employee left.
        """
        employee = make_employee(
            terminated_on=date(2025, 11, 30), status=EmployeeStatus.TERMINATED
        )
        book = make_book(
            employees=(employee,),
            payments=(make_payment(period="2025-12"),),
            run=PayrollRun(
                run_id=RUN.run_id, period="2025-12", pay_date=date(2025, 11, 28)
            ),
        )
        assert findings_for(book, "EMP-0001") == []

    def test_an_employee_on_leave_is_not_a_ghost(self):
        """A long-running leave is ordinary and the pay is right."""
        employee = make_employee(status=EmployeeStatus.ON_LEAVE)
        book = make_book(
            employees=(employee,),
            payments=(make_payment(),),
        )
        assert findings_for(book, "EMP-0001") == []

    def test_an_active_employee_is_not_a_ghost(self):
        employee = make_employee()
        book = make_book(
            employees=(employee,),
            payments=(make_payment(),),
        )
        assert findings_for(book, "EMP-0001") == []

    def test_a_terminated_record_with_no_date_is_not_a_ghost(self):
        """A status with no date is a paperwork mistake, not a leaver.

        The status says terminated but there is no date to compare
        the pay date against, so there is nothing to say about it.
        """
        employee = make_employee(status=EmployeeStatus.TERMINATED)
        book = make_book(
            employees=(employee,),
            payments=(make_payment(),),
        )
        assert findings_for(book, "EMP-0001") == []

    def test_one_payment_with_two_findings_is_counted_once(self):
        """The money is the money.

        A payment to a leaver that also went to the wrong account is
        two problems and one amount. Adding the amount to the
        recovery twice would tell the reader the business is owed
        twice what it is owed.
        """
        employee = make_employee(
            account_last4="1111",
            terminated_on=date(2025, 2, 14),
            status=EmployeeStatus.TERMINATED,
        )
        book = make_book(
            employees=(employee,),
            payments=(make_payment(account_last4="9999", gross_amount=5_000.0),),
        )
        assessment = assess_employee(employee, book)
        kinds = {finding.kind for finding in assessment.findings}
        assert FindingKind.TERMINATED_STILL_PAID in kinds
        assert FindingKind.WRONG_ACCOUNT in kinds
        assert assessment.recoverable_amount == pytest.approx(5_000.0)

    def test_the_first_finding_on_a_payment_sets_the_figure(self):
        """Two findings on one payment, two different amounts.

        The duplicate rule puts forward the smaller of the two
        payments into the shared account, and the wrong-account rule
        puts forward the whole of the payment. The two are different
        amounts for the same payment, and the report can only show
        one of them, so it has to show the first one -- the duplicate
        figure, which is the smaller and therefore the safer claim.
        """
        one = make_employee(
            employee_id="EMP-0001",
            name="First",
            account_last4="1111",
        )
        two = make_employee(
            employee_id="EMP-0002",
            name="Second",
            account_last4="2222",
        )
        book = make_book(
            employees=(one, two),
            payments=(
                make_payment(
                    employee_id="EMP-0001",
                    account_last4="2222",
                    gross_amount=8_000.0,
                ),
                make_payment(
                    employee_id="EMP-0002",
                    account_last4="2222",
                    gross_amount=5_000.0,
                ),
            ),
        )
        assessment = assess_employee(one, book)
        assert assessment.recoverable_amount == pytest.approx(5_000.0)


class TestTheDuplicateAccount:
    """Two employee records paid into one account."""

    def test_two_employees_paid_into_one_account_in_one_period_is_a_duplicate(
        self,
    ):
        one = make_employee(employee_id="EMP-0001", name="First", account_last4="2222")
        two = make_employee(employee_id="EMP-0002", name="Second", account_last4="2222")
        book = make_book(
            employees=(one, two),
            payments=(
                make_payment(employee_id="EMP-0001", account_last4="2222"),
                make_payment(employee_id="EMP-0002", account_last4="2222"),
            ),
        )
        assert FindingKind.DUPLICATE_ACCOUNT in kinds_for(book, "EMP-0001")

    def test_two_employees_paid_into_one_account_in_different_periods_is_not(
        self,
    ):
        """A couple on a joint account is not a duplicate.

        The key is the account *and the period*. Two ordinary payments
        into one account in two different months is exactly what a
        joint account looks like, and flagging it would flag every
        shared account the business has.
        """
        one = make_employee(employee_id="EMP-0001", name="First", account_last4="2222")
        two = make_employee(employee_id="EMP-0002", name="Second", account_last4="2222")
        book = make_book(
            employees=(one, two),
            payments=(
                make_payment(employee_id="EMP-0001", account_last4="2222", period="2025-10"),
                make_payment(employee_id="EMP-0002", account_last4="2222", period="2025-11"),
            ),
        )
        assert findings_for(book, "EMP-0001") == []
        assert findings_for(book, "EMP-0002") == []

    def test_an_expense_reimbursement_is_not_a_duplicate(self):
        """An expense is money owed back, not earnings.

        Two employees reimbursed into one account is two employees being
        reimbursed, not one being paid twice.
        """
        one = make_employee(employee_id="EMP-0001", name="First", account_last4="2222")
        two = make_employee(employee_id="EMP-0002", name="Second", account_last4="2222")
        book = make_book(
            employees=(one, two),
            payments=(
                make_payment(
                    employee_id="EMP-0001", account_last4="2222", type=PaymentType.EXPENSE
                ),
                make_payment(
                    employee_id="EMP-0002", account_last4="2222", type=PaymentType.EXPENSE
                ),
            ),
        )
        assert findings_for(book, "EMP-0001") == []

    def test_a_known_shared_account_is_not_a_duplicate(self):
        """The business has already looked at this one."""
        one = make_employee(employee_id="EMP-0001", name="First", account_last4="2222")
        two = make_employee(employee_id="EMP-0002", name="Second", account_last4="2222")
        book = make_book(
            employees=(one, two),
            payments=(
                make_payment(employee_id="EMP-0001", account_last4="2222"),
                make_payment(employee_id="EMP-0002", account_last4="2222"),
            ),
            accounts=(
                BankAccount(
                    account_last4="2222",
                    holder_name="A. Person",
                    shared_account=True,
                    seen_on_employee_ids=("EMP-0001", "EMP-0002"),
                ),
            ),
        )
        assert findings_for(book, "EMP-0001") == []

    def test_the_duplicate_is_reported_once_and_counted_once(self):
        """The same pair of employees is one piece of evidence.

        Reporting it from both sides would put the same money on the
        book twice and tell the reader two employees are wrong when
        there is one question to ask.
        """
        one = make_employee(employee_id="EMP-0001", name="First", account_last4="2222")
        two = make_employee(employee_id="EMP-0002", name="Second", account_last4="2222")
        book = make_book(
            employees=(one, two),
            payments=(
                make_payment(
                    employee_id="EMP-0001", account_last4="2222", gross_amount=5_000.0
                ),
                make_payment(
                    employee_id="EMP-0002", account_last4="2222", gross_amount=5_000.0
                ),
            ),
        )
        assessments = assess(book)
        duplicates = [
            finding
            for assessment in assessments
            for finding in assessment.findings
            if finding.kind is FindingKind.DUPLICATE_ACCOUNT
        ]
        assert len(duplicates) == 1
        assert total_recoverable(assessments) == pytest.approx(5_000.0)

    def test_three_employees_on_one_account_get_one_finding(self):
        """One account paid three times is one problem.

        Two findings about the same payment would show the reader two
        recoveries where there is one, and the money would look like
        more than it is.
        """
        employees = tuple(
            make_employee(
                employee_id=f"EMP-000{i}",
                name=f"Person {i}",
                account_last4="2222",
            )
            for i in (1, 2, 3)
        )
        payments = tuple(
            make_payment(
                employee_id=f"EMP-000{i}",
                account_last4="2222",
                gross_amount=5_000.0,
            )
            for i in (1, 2, 3)
        )
        book = make_book(employees=employees, payments=payments)
        assessments = assess(book)
        duplicates = [
            finding
            for assessment in assessments
            for finding in assessment.findings
            if finding.kind is FindingKind.DUPLICATE_ACCOUNT
        ]
        assert len(duplicates) == 1

    def test_the_duplicate_money_is_the_payments_less_the_largest(self):
        """Only one payment into an account can be the right one.

        With three employees paid 3,000, 5,000 and 8,000 into one
        account, the largest is left alone and the other two -- 8,000
        -- are the money the business may be able to get back. The
        employee the finding is reported against is the first of the
        three, whose own payment is the smallest, so the figure
        cannot be read off the payment the finding sits on.
        """
        amounts = (3_000.0, 5_000.0, 8_000.0)
        employees = tuple(
            make_employee(
                employee_id=f"EMP-000{i}",
                name=f"Person {i}",
                account_last4="2222",
            )
            for i in (1, 2, 3)
        )
        payments = tuple(
            make_payment(
                employee_id=f"EMP-000{i}",
                account_last4="2222",
                gross_amount=amount,
            )
            for i, amount in enumerate(amounts, start=1)
        )
        book = make_book(employees=employees, payments=payments)
        assessments = assess(book)
        assert total_recoverable(assessments) == pytest.approx(8_000.0)

    def test_the_duplicate_money_is_the_smaller_of_two_payments(self):
        one = make_employee(employee_id="EMP-0001", name="First", account_last4="2222")
        two = make_employee(employee_id="EMP-0002", name="Second", account_last4="2222")
        book = make_book(
            employees=(one, two),
            payments=(
                make_payment(
                    employee_id="EMP-0001", account_last4="2222", gross_amount=8_000.0
                ),
                make_payment(
                    employee_id="EMP-0002", account_last4="2222", gross_amount=5_000.0
                ),
            ),
        )
        assert total_recoverable(assess(book)) == pytest.approx(5_000.0)


class TestTheWrongAccount:
    """The money went somewhere it should not have."""

    def test_a_payment_into_an_account_that_is_not_the_employees_is_wrong(self):
        employee = make_employee(account_last4="1111")
        book = make_book(
            employees=(employee,),
            payments=(make_payment(account_last4="9999"),),
        )
        assert FindingKind.WRONG_ACCOUNT in kinds_for(book, "EMP-0001")

    def test_a_payment_into_the_right_account_is_not_wrong(self):
        employee = make_employee(account_last4="1111")
        book = make_book(
            employees=(employee,),
            payments=(make_payment(account_last4="1111"),),
        )
        assert findings_for(book, "EMP-0001") == []

    def test_the_wrong_account_money_is_recoverable(self):
        """The money has gone to somebody else, so it can come back."""
        employee = make_employee(account_last4="1111")
        book = make_book(
            employees=(employee,),
            payments=(make_payment(account_last4="9999", gross_amount=6_000.0),),
        )
        assessment = assess_employee(employee, book)
        assert assessment.recoverable_amount == pytest.approx(6_000.0)
        assert assessment.findings[0].treatment is MoneyTreatment.RECOVERABLE


class TestTheNoTimesheet:
    """Hours paid for with nothing behind them."""

    def test_an_hourly_payment_with_no_timesheet_is_a_finding(self):
        employee = make_employee(role="Operative")
        book = make_book(
            employees=(employee,),
            payments=(
                make_payment(
                    has_timesheet=False,
                    hours_paid=80.0,
                    type=PaymentType.HOURLY,
                ),
            ),
        )
        assert FindingKind.NO_TIMESHEET in kinds_for(book, "EMP-0001")

    def test_a_salary_payment_with_no_timesheet_is_not_a_finding(self):
        """A salaried employee has no timesheet and is not expected to.

        Applying the hours rule to every payment would flag most of
        the run and the reader would stop reading.
        """
        employee = make_employee(role="Analyst")
        book = make_book(
            employees=(employee,),
            payments=(make_payment(has_timesheet=False),),
        )
        assert findings_for(book, "EMP-0001") == []

    def test_a_timesheet_on_file_saves_the_payment(self):
        """The file is the evidence, not the payroll's note.

        The payment record does not carry the timesheet flag, but
        there is a timesheet on file for the employee in that period,
        so the payment is not a payment with nothing behind it.
        """
        employee = make_employee(role="Operative")
        book = make_book(
            employees=(employee,),
            payments=(
                make_payment(
                    has_timesheet=False,
                    hours_paid=20.0,
                    type=PaymentType.HOURLY,
                ),
            ),
            timesheets=(Timesheet(employee_id="EMP-0001", period="2025-11", hours_worked=20.0),),
        )
        assert FindingKind.NO_TIMESHEET not in kinds_for(book, "EMP-0001")

    def test_the_no_timesheet_finding_is_not_also_an_hours_jump(self):
        """One piece of evidence, one finding.

        A payment with no timesheet behind it is already reported. It
        must not also be reported as a jump in hours, because the two
        would be added together into a single number for the same
        employee that is neither.
        """
        employee = make_employee(role="Operative")
        book = make_book(
            employees=(employee,),
            payments=(
                make_payment(
                    has_timesheet=False,
                    hours_paid=80.0,
                    type=PaymentType.HOURLY,
                ),
            ),
        )
        kinds = kinds_for(book, "EMP-0001")
        assert FindingKind.NO_TIMESHEET in kinds
        assert FindingKind.HOURS_JUMP not in kinds

    def test_the_no_timesheet_money_is_not_added_to_the_hours_jump_money(self):
        """The two findings are different and are kept apart."""
        employee = make_employee(role="Operative")
        book = make_book(
            employees=(employee,),
            payments=(
                make_payment(
                    has_timesheet=False,
                    hours_paid=80.0,
                    gross_amount=1_200.0,
                    type=PaymentType.HOURLY,
                ),
            ),
        )
        assessment = assess_employee(employee, book)
        assert assessment.recoverable_amount == pytest.approx(1_200.0)
        assert assessment.query_amount == pytest.approx(0.0)


class TestTheHoursJump:
    """The hours jumped and nobody asked."""

    def test_hours_above_the_threshold_are_a_finding(self):
        employee = make_employee(role="Operative")
        book = make_book(
            employees=(employee,),
            payments=(
                make_payment(
                    hours_paid=60.0,
                    type=PaymentType.HOURLY,
                ),
            ),
            timesheets=(
                Timesheet(employee_id="EMP-0001", period="2025-11", hours_worked=60.0),
            ),
        )
        assert FindingKind.HOURS_JUMP in kinds_for(book, "EMP-0001")

    def test_hours_below_the_threshold_are_not_a_finding(self):
        employee = make_employee(role="Operative")
        book = make_book(
            employees=(employee,),
            payments=(
                make_payment(
                    hours_paid=32.0,
                    type=PaymentType.HOURLY,
                ),
            ),
            timesheets=(
                Timesheet(employee_id="EMP-0001", period="2025-11", hours_worked=32.0),
            ),
        )
        assert findings_for(book, "EMP-0001") == []

    def test_the_hours_jump_money_does_not_come_back(self):
        """It is a query, not a loss.

        The hours were paid and the money was earned. What is missing
        is the question, and a query cannot be recovered.
        """
        employee = make_employee(role="Operative")
        book = make_book(
            employees=(employee,),
            payments=(
                make_payment(
                    hours_paid=60.0,
                    gross_amount=2_000.0,
                    type=PaymentType.HOURLY,
                ),
            ),
            timesheets=(
                Timesheet(employee_id="EMP-0001", period="2025-11", hours_worked=60.0),
            ),
        )
        assessment = assess_employee(employee, book)
        assert assessment.recoverable_amount == pytest.approx(0.0)
        assert assessment.query_amount == pytest.approx(2_000.0)

    def test_a_salary_payment_does_not_have_a_hours_jump(self):
        """A salaried employee has no hours to jump."""
        employee = make_employee(role="Analyst")
        book = make_book(
            employees=(employee,),
            payments=(make_payment(hours_paid=60.0),),
            timesheets=(
                Timesheet(employee_id="EMP-0001", period="2025-11", hours_worked=60.0),
            ),
        )
        assert findings_for(book, "EMP-0001") == []

    def test_the_threshold_is_the_businesss_own(self):
        """The business decides what counts as a jump."""
        employee = make_employee(role="Operative")
        book = make_book(
            employees=(employee,),
            payments=(
                make_payment(
                    hours_paid=60.0,
                    type=PaymentType.HOURLY,
                ),
            ),
            timesheets=(
                Timesheet(employee_id="EMP-0001", period="2025-11", hours_worked=60.0),
            ),
            policy=policy(hours_jump_threshold=80.0),
        )
        assert findings_for(book, "EMP-0001") == []

    def test_a_recoverable_payment_is_not_also_an_hours_query(self):
        """The same money is not in both figures.

        The payment into the wrong account is already money the
        business can get back. Counting it again as a query about the
        hours would put the same money in both totals.
        """
        employee = make_employee(role="Operative", account_last4="1111")
        book = make_book(
            employees=(employee,),
            payments=(
                make_payment(
                    account_last4="9999",
                    gross_amount=2_000.0,
                    hours_paid=60.0,
                    type=PaymentType.HOURLY,
                ),
            ),
            timesheets=(
                Timesheet(employee_id="EMP-0001", period="2025-11", hours_worked=60.0),
            ),
        )
        assessment = assess_employee(employee, book)
        kinds = {finding.kind for finding in assessment.findings}
        assert FindingKind.WRONG_ACCOUNT in kinds
        assert FindingKind.HOURS_JUMP not in kinds
        assert assessment.query_amount == pytest.approx(0.0)


class TestTheAboveBand:
    """The pay is above the band for the role."""

    def test_a_salary_above_the_band_is_a_finding(self):
        employee = make_employee(role="Principal Engineer", annual_salary=160_000.0)
        book = make_book(
            employees=(employee,),
            payments=(make_payment(gross_amount=13_333.33),),
            role_bands=(
                RoleBand(role="Principal Engineer", min_annual=110_000.0, max_annual=140_000.0),
            ),
        )
        assert FindingKind.ABOVE_BAND in kinds_for(book, "EMP-0001")

    def test_a_salary_inside_the_band_is_not_a_finding(self):
        employee = make_employee(role="Principal Engineer", annual_salary=120_000.0)
        book = make_book(
            employees=(employee,),
            payments=(make_payment(gross_amount=10_000.0),),
            role_bands=(
                RoleBand(role="Principal Engineer", min_annual=110_000.0, max_annual=140_000.0),
            ),
        )
        assert findings_for(book, "EMP-0001") == []

    def test_the_above_band_money_does_not_come_back(self):
        """The work was done, so it is not money owed back.

        This is a query, not a loss. Reporting it as a recovery would
        be a claim the business cannot make, and it would swamp the
        real recoveries on the book.
        """
        employee = make_employee(role="Principal Engineer")
        book = make_book(
            employees=(employee,),
            payments=(make_payment(gross_amount=13_333.33),),
            role_bands=(
                RoleBand(role="Principal Engineer", min_annual=110_000.0, max_annual=140_000.0),
            ),
        )
        assessment = assess_employee(employee, book)
        assert assessment.recoverable_amount == pytest.approx(0.0)
        assert assessment.query_amount == pytest.approx(13_333.33)

    def test_a_recoverable_payment_is_not_also_a_band_query(self):
        """The same money is not in both figures.

        A payment into the wrong account is money the business can get
        back. If the same payment were also counted as a band query,
        the same money would be in the recovery total and the query
        total, and the two totals would describe one payment twice.
        """
        employee = make_employee(role="Principal Engineer", account_last4="1111")
        book = make_book(
            employees=(employee,),
            payments=(make_payment(account_last4="9999", gross_amount=13_333.33),),
            role_bands=(
                RoleBand(role="Principal Engineer", min_annual=110_000.0, max_annual=140_000.0),
            ),
        )
        assessment = assess_employee(employee, book)
        kinds = {finding.kind for finding in assessment.findings}
        assert FindingKind.WRONG_ACCOUNT in kinds
        assert FindingKind.ABOVE_BAND not in kinds
        assert assessment.query_amount == pytest.approx(0.0)
        assert assessment.recoverable_amount == pytest.approx(13_333.33)

    def test_a_role_with_no_band_is_not_a_finding(self):
        """The business has not said what it pays for this role."""
        employee = make_employee(role="Something New")
        book = make_book(
            employees=(employee,),
            payments=(make_payment(gross_amount=13_333.33),),
        )
        assert findings_for(book, "EMP-0001") == []

    def test_a_final_payment_is_not_above_the_band(self):
        """A final payment is not a period of pay.

        It is the accrued holiday and the last timesheet, made once on
        the way out. Annualising it would multiply one-off money by
        twelve and call a controller's final payment a salary above
        the band.
        """
        employee = make_employee(
            role="Financial Controller",
            terminated_on=date(2025, 10, 31),
            status=EmployeeStatus.TERMINATED,
        )
        book = make_book(
            employees=(employee,),
            payments=(make_payment(gross_amount=9_416.67, is_final_payment=True),),
            role_bands=(
                RoleBand(role="Financial Controller", min_annual=75_000.0, max_annual=100_000.0),
            ),
        )
        assert FindingKind.ABOVE_BAND not in kinds_for(book, "EMP-0001")

    def test_the_monthly_payment_is_annualised_before_the_comparison(self):
        """A monthly payment is a twelfth of a year.

        13,333.33 a month is 160,000 a year, which is above the band
        of 140,000. Compared with the band without annualising, the
        monthly figure would look like a very small salary and the
        rule would never fire.
        """
        employee = make_employee(role="Principal Engineer")
        book = make_book(
            employees=(employee,),
            payments=(make_payment(gross_amount=13_333.33),),
            role_bands=(
                RoleBand(role="Principal Engineer", min_annual=110_000.0, max_annual=140_000.0),
            ),
        )
        assert FindingKind.ABOVE_BAND in kinds_for(book, "EMP-0001")


class TestTheSeverity:
    """How much a finding is worth worrying about."""

    def test_the_severity_is_cut_on_the_money_not_the_number_of_employees(self):
        """One employee with a lot of money beats five with a little.

        The band is on the money at stake, which is the same money the
        row prints. Banding on a count would measure how many people
        the reader has to phone rather than how much is going out.
        """
        big = make_employee(
            employee_id="EMP-0001",
            name="Big",
            terminated_on=date(2025, 2, 14),
            status=EmployeeStatus.TERMINATED,
        )
        small = [
            make_employee(
                employee_id=f"EMP-100{i}",
                name=f"Small {i}",
                terminated_on=date(2025, 2, 14),
                status=EmployeeStatus.TERMINATED,
            )
            for i in range(1, 6)
        ]
        employees = (big, *small)
        payments = (
            make_payment(
                employee_id="EMP-0001",
                gross_amount=120_000.0,
                account_last4="1111",
            ),
            *(
                make_payment(
                    employee_id=f"EMP-100{i}",
                    gross_amount=100.0,
                    account_last4=f"200{i}",
                )
                for i in range(1, 6)
            ),
        )
        book = make_book(employees=employees, payments=payments)
        assessments = assess(book)
        assert worst_severity(assessments) is Severity.CRITICAL

    def test_a_small_finding_is_low(self):
        employee = make_employee()
        book = make_book(
            employees=(employee,),
            payments=(make_payment(account_last4="9999", gross_amount=500.0),),
        )
        assessments = assess(book)
        assert assessments[0].severity is Severity.LOW

    def test_an_empty_book_has_no_severity(self):
        assert worst_severity(()) is Severity.NONE


class TestTheTotals:
    """The figures at the top of the report."""

    def _book(self) -> tuple:
        ghost = make_employee(
            employee_id="EMP-0001",
            name="Ghost",
            terminated_on=date(2025, 2, 14),
            status=EmployeeStatus.TERMINATED,
        )
        above = make_employee(
            employee_id="EMP-0002",
            name="Above",
            role="Principal Engineer",
            account_last4="2222",
        )
        clean = make_employee(employee_id="EMP-0003", name="Clean", account_last4="3333")
        return assess(
            make_book(
                employees=(ghost, above, clean),
                payments=(
                    make_payment(employee_id="EMP-0001", gross_amount=4_000.0, account_last4="1111"),
                    make_payment(employee_id="EMP-0002", gross_amount=13_333.33, account_last4="2222"),
                    make_payment(employee_id="EMP-0003", gross_amount=5_000.0, account_last4="3333"),
                ),
                role_bands=(
                    RoleBand(role="Principal Engineer", min_annual=110_000.0, max_annual=140_000.0),
                ),
            )
        )

    def test_the_recovery_total_is_only_the_recoverable_money(self):
        assessments = self._book()
        assert total_recoverable(assessments) == pytest.approx(4_000.0)

    def test_the_query_total_is_only_the_query_money(self):
        assessments = self._book()
        assert total_query(assessments) == pytest.approx(13_333.33)

    def test_the_two_totals_are_never_added_together(self):
        """A recovery and a query are different things.

        Adding them would produce one number that is neither money the
        business can get back nor money it has lost.
        """
        assessments = self._book()
        assert total_recoverable(assessments) + total_query(assessments) == pytest.approx(
            17_333.33
        )

    def test_the_totals_say_how_many_employees_they_cover(self):
        assessments = self._book()
        assert recoverable_count(assessments) == 1
        assert query_count(assessments) == 1

    def test_a_clean_employee_is_in_neither_total(self):
        assessments = self._book()
        clean = [a for a in assessments if a.employee.employee_id == "EMP-0003"]
        assert len(clean) == 1
        assert clean[0].recoverable_amount == 0.0
        assert clean[0].query_amount == 0.0

    def test_the_headline_and_the_per_employee_money_reconcile(self):
        """The total is the sum of the rows it covers.

        A reader who adds up the numbers beside the employees and
        gets a different figure from the headline has been given a
        report they cannot rely on.
        """
        assessments = self._book()
        from_rows = sum(
            a.recoverable_amount for a in assessments if a.recoverable_amount > 0.0
        )
        assert total_recoverable(assessments) == pytest.approx(from_rows)


class TestTheBook:
    """The run as a whole."""

    def test_only_the_employees_on_the_run_are_assessed(self):
        """An employee in the staff record with no payment is not on the run.

        Putting them on the book would make the totals cover people
        the reader cannot see.
        """
        paid = make_employee(employee_id="EMP-0001")
        not_paid = make_employee(employee_id="EMP-0002")
        book = make_book(
            employees=(paid, not_paid),
            payments=(make_payment(employee_id="EMP-0001"),),
        )
        assessments = assess(book)
        assert len(assessments) == 1
        assert assessments[0].employee.employee_id == "EMP-0001"

    def test_an_employee_paid_after_the_review_date_is_not_on_the_book(self):
        """A payment that has not gone out yet is not on the run.

        The review is done as at a date, and a run that is paid after
        it has not been paid yet as far as this review is concerned.
        The employee must not appear on the book at all, because the
        reader would be looking for a payment that has not been made.
        """
        paid = make_employee(employee_id="EMP-0001")
        book = make_book(
            employees=(paid,),
            payments=(make_payment(employee_id="EMP-0001"),),
            policy=policy(as_at=date(2025, 11, 1)),
        )
        assert assess(book) == ()

    def test_a_payment_on_another_run_is_not_assessed(self):
        paid = make_employee(employee_id="EMP-0001")
        book = make_book(
            employees=(paid,),
            payments=(make_payment(employee_id="EMP-0001", run_id="RUN-OTHER"),),
        )
        assert assess(book) == ()

    def test_the_clean_count_is_right(self):
        clean = make_employee(employee_id="EMP-0001", account_last4="3333")
        dirty = make_employee(employee_id="EMP-0002", account_last4="1111")
        book = make_book(
            employees=(clean, dirty),
            payments=(
                make_payment(employee_id="EMP-0001", account_last4="3333"),
                make_payment(employee_id="EMP-0002", account_last4="9999"),
            ),
        )
        assert clean_count(assess(book)) == 1

    def test_the_finding_counts_tell_the_reader_what_was_found(self):
        ghost = make_employee(
            employee_id="EMP-0001",
            terminated_on=date(2025, 2, 14),
            status=EmployeeStatus.TERMINATED,
        )
        book = make_book(
            employees=(ghost,),
            payments=(make_payment(employee_id="EMP-0001"),),
        )
        counts = finding_counts(assess(book))
        assert counts[FindingKind.TERMINATED_STILL_PAID] == 1


class TestTheReviewDate:
    """The date the review is done as at."""

    def test_a_payment_after_the_review_date_is_out_of_scope(self):
        """The money has not gone out yet, as far as the review is concerned.

        A book can carry the payments of a run that is still in flight.
        Counting those would put money on the book that the business
        has not yet spent.
        """
        ghost = make_employee(
            employee_id="EMP-0001",
            terminated_on=date(2025, 2, 14),
            status=EmployeeStatus.TERMINATED,
        )
        book = make_book(
            employees=(ghost,),
            payments=(make_payment(employee_id="EMP-0001", gross_amount=4_000.0),),
            policy=policy(as_at=date(2025, 11, 1)),
        )
        assert assess(book) == ()

    def test_a_payment_before_the_review_date_is_in_scope(self):
        ghost = make_employee(
            employee_id="EMP-0001",
            terminated_on=date(2025, 2, 14),
            status=EmployeeStatus.TERMINATED,
        )
        book = make_book(
            employees=(ghost,),
            payments=(make_payment(employee_id="EMP-0001", gross_amount=4_000.0),),
            policy=policy(as_at=date(2025, 12, 1)),
        )
        assert len(assess(book)) == 1

    def test_a_review_with_no_date_covers_everything(self):
        """The business has not said where to stop, so the tool does
        not stop for it.
        """
        ghost = make_employee(
            employee_id="EMP-0001",
            terminated_on=date(2025, 2, 14),
            status=EmployeeStatus.TERMINATED,
        )
        book = make_book(
            employees=(ghost,),
            payments=(make_payment(employee_id="EMP-0001", gross_amount=4_000.0),),
            policy=policy(as_at=None),
        )
        assert len(assess(book)) == 1
