"""The inputs: the payroll run, the staff record, and what the business knows.

Payroll is where a fraud that has been running for years hides, because
payroll data is trusted and every payment looks authorised. The
patterns, though, are regular, and regular is what this tool works on:

- An employee who left the company is still on the payroll run, because
  the termination was never processed.
- The same bank account is being paid under two employee records.
- A terminated employee's payment is being continued but flagged as
  "final" so that it is easy to miss.
- A payment is being made to an account that is not the employee's at all.
- An employee's hours jumped sharply and the payroll never queried it.
- A salary is above the band for the role.
- A dormant employee's payment continues with no timesheet.

The tool reads the payroll run and the HR record and says exactly who is
being paid who should not be, and what it costs.

The important part of that sentence is "who should not be". Plenty of
payments on a payroll run are perfectly legitimate, and a tool that
flags all of them is a tool nobody reads. So the model carries the
things that make a judgement possible: the termination date and the
status on the HR record, the account the money actually goes to, the
timesheet behind an hourly payment, and the band the business pays for
the role. Everything the engine says is checked against those.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class EmployeeStatus(str, Enum):
    """Where an employee stands with the business.

    The status is the first thing to look at, because it decides
    whether a payment to this person is expected at all. An employee
    on leave is expected to be paid. An employee who has been
    terminated is not.
    """

    #: Employed and working.
    ACTIVE = "active"

    #: Left the business. A payment to a terminated employee is only
    #: right if it is the final payment for the work they did before
    #: they left.
    TERMINATED = "terminated"

    #: Away from work but still employed, and still paid.
    ON_LEAVE = "on_leave"


class PaymentType(str, Enum):
    """What a payment on the payroll run is for.

    Not every payment on a run is earnings. A reimbursement for a
    business expense is money the business owes the employee back, and
    two employees paid the same expense into the same account is not a
    duplicate. This is why the duplicate check looks only at the
    payment types the business counts as earnings.
    """

    #: The regular pay for the period.
    SALARY = "salary"

    #: Pay for hours worked.
    HOURLY = "hourly"

    #: Pay for hours worked beyond the ordinary week.
    OVERTIME = "overtime"

    #: A one-off payment on top of the regular pay.
    BONUS = "bonus"

    #: Money the business owes back for an expense.
    EXPENSE = "expense"

    #: Commission on sales.
    COMMISSION = "commission"


class FindingKind(str, Enum):
    """The kinds of thing wrong with a payroll run.

    The kinds are not all the same kind of wrong. Some of them are
    money that has been paid to somebody who should not have been paid
    at all, and that money can be recovered. Some of them are a query
    about a payment that may well be right, and no money comes back.
    The tool keeps them apart, because adding them together would
    tell the reader a number they could not act on.
    """

    #: A terminated employee is on the payroll run.
    TERMINATED_STILL_PAID = "terminated_still_paid"

    #: Two employee records are paid into the same account in the same
    #: period.
    DUPLICATE_ACCOUNT = "duplicate_account"

    #: The money goes to an account that is not the employee's.
    WRONG_ACCOUNT = "wrong_account"

    #: A payment continues for a dormant employee with nothing behind it.
    NO_TIMESHEET = "no_timesheet"

    #: The pay is above the band the business pays for the role.
    ABOVE_BAND = "above_band"

    #: The hours jumped sharply and nobody asked why.
    HOURS_JUMP = "hours_jump"


class MoneyTreatment(str, Enum):
    """What the money on a finding means.

    This is the distinction the whole tool turns on. Money paid to
    somebody who should not be on the payroll can be recovered, and the
    recovery is the money at stake. Money paid above the band for a
    role was paid for work that was done, and cannot be recovered: it
    is a query about pay policy, not a loss.
    """

    #: The money can be recovered from whoever was paid.
    RECOVERABLE = "recoverable"

    #: The money was paid for real work and cannot be recovered. It is
    #: a query, not a loss.
    QUERY_ONLY = "query_only"


class Action(str, Enum):
    """What the business should do about a finding."""

    #: Stop the payment going out again.
    STOP_PAYMENT = "stop_payment"

    #: Ask for the money back.
    RECOVER = "recover"

    #: Check the account with the employee before the next run.
    CONFIRM_ACCOUNT = "confirm_account"

    #: Ask the manager why the hours moved.
    QUERY_HOURS = "query_hours"

    #: Look at the band for the role.
    ADJUST_BAND = "adjust_band"

    #: Nothing to do.
    NONE = "none"


class Severity(str, Enum):
    """How much a finding is worth worrying about."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class Employee:
    """One person on the staff record."""

    #: The business's own reference for the employee.
    employee_id: str

    #: The employee's name, as the business knows it.
    name: str

    #: The department the employee works in.
    department: str

    #: The job the employee does.
    role: str

    #: The grade the employee is on.
    band: str

    #: The date the employee joined.
    hire_date: date

    #: The date the employee left, where they have left.
    terminated_on: date | None = None

    #: Where the employee stands with the business.
    status: EmployeeStatus = EmployeeStatus.ACTIVE

    #: How often the employee is paid: "monthly" or "fortnightly".
    pay_schedule: str = "monthly"

    #: The employee's agreed salary for the year.
    annual_salary: float = 0.0

    #: The bank account the employee's pay goes to.
    account_last4: str = ""

    def is_terminated(self) -> bool:
        """Whether the employee has left the business.

        The status is the record; the date is the evidence. Both have
        to agree before the tool will call somebody a ghost, because a
        record that says "terminated" with no date is usually a
        paperwork mistake rather than a person who has left.
        """
        return self.status is EmployeeStatus.TERMINATED and self.terminated_on is not None


@dataclass(frozen=True, slots=True)
class PayrollRun:
    """One run of payroll."""

    #: The business's own reference for the run.
    run_id: str

    #: The period the run covers, as a month.
    period: str

    #: The date the money goes out.
    pay_date: date


@dataclass(frozen=True, slots=True)
class Payment:
    """One payment on a payroll run."""

    #: The run the payment is on.
    run_id: str

    #: The employee the payment is for.
    employee_id: str

    #: The amount before deductions.
    gross_amount: float

    #: The amount that reaches the employee.
    net_amount: float

    #: How the money reaches the employee.
    payment_method: str = "bank_transfer"

    #: The last four digits of the account the money goes to.
    account_last4: str = ""

    #: Whether the payroll is treating this as the last payment for the
    #: employee.
    is_final_payment: bool = False

    #: Whether there is a timesheet behind this payment.
    has_timesheet: bool = True

    #: The hours paid for on this payment.
    hours_paid: float = 0.0

    #: What the payment is for.
    type: PaymentType = PaymentType.SALARY

    #: The period the payment belongs to, as a month.
    #:
    #: The payment carries its own period rather than inheriting it
    #: from the run, because the duplicate check is keyed on the
    #: account *and the period*. Two employees paid into one account
    #: in different periods are two ordinary payments, and the only
    #: way to tell that apart from a duplicate is to know which
    #: period each payment belongs to.
    period: str = ""

    def is_earnings(self, earnings_types: tuple[PaymentType, ...]) -> bool:
        """Whether this payment counts as earnings.

        An expense reimbursement is not earnings: it is money the
        business owes the employee back, and two of them into the same
        account is two employees being reimbursed, not one being paid
        twice.
        """
        return self.type in earnings_types


@dataclass(frozen=True, slots=True)
class BankAccount:
    """One bank account the business pays into."""

    #: The last four digits of the account.
    account_last4: str

    #: The name on the account.
    holder_name: str

    #: Whether the business knows this account is shared.
    shared_account: bool = False

    #: The employee records the business has seen this account on.
    seen_on_employee_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Timesheet:
    """The hours an employee worked in a period."""

    #: The employee the hours belong to.
    employee_id: str

    #: The period the hours are for.
    period: str

    #: The hours worked.
    hours_worked: float


@dataclass(frozen=True, slots=True)
class RoleBand:
    """What the business pays for a role.

    The band is what makes a salary judgement possible. A salary above
    the top of the band is not a loss -- the work was done and the money
    was earned -- but it is a question worth asking.
    """

    #: The job the band is for.
    role: str

    #: The lowest the business pays for the role.
    min_annual: float

    #: The most the business pays for the role.
    max_annual: float


@dataclass(frozen=True, slots=True)
class Policy:
    """The business's own assumptions.

    These are the numbers the business sets, not the numbers the law
    sets, and they are the numbers the report is written against. Every
    one of them changes what the tool says.
    """

    #: The value bands the severity is cut at. The band is cut on the
    #: money at stake: the money that can be recovered, or the money
    #: that has been paid above the band.
    critical_value: float = 100_000.0
    high_value: float = 50_000.0
    medium_value: float = 10_000.0

    #: The jump in hours above which the hours are worth querying.
    hours_jump_threshold: float = 40.0

    #: The payment types that count as earnings for the duplicate
    #: check.
    earnings_types: tuple[PaymentType, ...] = (
        PaymentType.SALARY,
        PaymentType.HOURLY,
        PaymentType.OVERTIME,
        PaymentType.BONUS,
        PaymentType.COMMISSION,
    )

    #: The date the review is done as at.
    as_at: date | None = None


@dataclass(frozen=True, slots=True)
class Book:
    """The payroll run, the staff record, and the policy.

    The book is everything the tool has to work from. The payments
    are what the payroll runs actually did; the employees, the
    accounts, the timesheets and the bands are what the business
    believes to be true about them.
    """

    #: The run being looked at.
    run: PayrollRun

    #: The payments on the run.
    payments: tuple[Payment, ...]

    #: The staff record.
    employees: tuple[Employee, ...]

    #: The other runs the business has paid, if any.
    #:
    #: A payment belongs to a run, and a run has a pay date. The
    #: ghost rule compares the termination date against the pay date
    #: of the run the payment was made on, so the tool has to be able
    #: to find the pay date of any run a payment belongs to, not just
    #: the one under review.
    other_runs: tuple[PayrollRun, ...] = ()

    #: The bank accounts the business pays into.
    accounts: tuple[BankAccount, ...] = ()

    #: The timesheets on file.
    timesheets: tuple[Timesheet, ...] = ()

    #: What the business pays for each role.
    role_bands: tuple[RoleBand, ...] = ()

    #: The business's own assumptions.
    policy: Policy = field(default_factory=Policy)

    def employee_for(self, employee_id: str) -> Employee | None:
        """The employee with this reference, if the business has one."""
        for employee in self.employees:
            if employee.employee_id == employee_id:
                return employee
        return None

    def run_for(self, run_id: str) -> PayrollRun | None:
        """The run with this reference, if the business has one."""
        for run in (self.run, *self.other_runs):
            if run.run_id == run_id:
                return run
        return None

    def account_for(self, account_last4: str) -> BankAccount | None:
        """The bank account with these last four digits, if the business has one."""
        for account in self.accounts:
            if account.account_last4 == account_last4:
                return account
        return None

    def band_for(self, role: str) -> RoleBand | None:
        """The band the business pays for this role, if it has one."""
        for band in self.role_bands:
            if band.role == role:
                return band
        return None

    def timesheet_for(self, employee_id: str, period: str) -> Timesheet | None:
        """The timesheet for this employee in this period, if there is one."""
        for timesheet in self.timesheets:
            if (
                timesheet.employee_id == employee_id
                and timesheet.period == period
            ):
                return timesheet
        return None


@dataclass(frozen=True, slots=True)
class Finding:
    """One thing wrong with the payroll run."""

    #: What is wrong.
    kind: FindingKind

    #: The employee the finding is about.
    employee_id: str

    #: The payment the finding is about.
    payment: Payment

    #: The money at stake. For a recoverable finding this is the money
    #: that can be recovered. For a query it is the amount that was
    #: paid and is not recoverable.
    amount: float

    #: What the money means.
    treatment: MoneyTreatment

    #: Why the tool says this.
    reason_text: str

    #: What the business should do about it.
    action_text: str

    #: What the business should do, in a few words.
    action: Action


@dataclass(frozen=True, slots=True)
class EmployeeAssessment:
    """What the tool worked out about one employee on the run.

    The employee is the unit of the report, because that is how the
    reader thinks: "who is being paid who should not be". One employee
    can carry more than one finding, and they are kept apart: a
    terminated employee with no timesheet has two separate findings
    with two separate amounts, and adding them together would tell the
    reader a number that is neither.
    """

    #: The employee.
    employee: Employee

    #: Everything the tool found about this employee.
    findings: tuple[Finding, ...]

    #: The money that can be recovered from this employee.
    recoverable_amount: float = 0.0

    #: The money that was paid and cannot be recovered.
    query_amount: float = 0.0

    #: How much this employee is worth worrying about.
    severity: Severity = Severity.NONE

    @property
    def amount_at_stake(self) -> float:
        """The one number the reader weighs this employee by.

        For a recoverable finding this is the money that can be
        recovered. For a query it is the amount that was paid and
        cannot be recovered, which is not money owed back but money
        worth asking about.

        The two are different things, so the property is the
        recoverable money when there is any, and the query money
        otherwise. Mixing them would give a reader a number that is
        neither a recovery nor a loss.
        """
        if self.recoverable_amount > 0.0:
            return self.recoverable_amount
        return self.query_amount

    @property
    def is_clean(self) -> bool:
        """Whether there is nothing wrong with this employee."""
        return not self.findings
