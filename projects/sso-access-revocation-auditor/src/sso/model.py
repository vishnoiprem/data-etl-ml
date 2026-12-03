"""The inputs: the leavers, the accounts, the access records, and what
the business knows.

When somebody leaves a company, their access to email, payroll, cloud
consoles, code repositories, customer databases and finance systems has
to be turned off. Most companies have a process for this. The process
fails in a small number of recognisable ways, and every one of them
leaves a live account belonging to somebody who no longer works here.

A live account belonging to a leaver is a breach waiting to happen. What
it is worth depends on two things: what the account could reach, and how
long it has been sitting there. A privileged account that has been live
for a month is worth worrying about in a way a standard account that
was closed the same afternoon is not.

This module holds the shapes of the data and the business's own
assumptions about it. The judgement is in the engine.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class SystemRole(str, Enum):
    """How much the person's job lets them reach.

    The role is on the employee record, not on the account. An account
    can be more powerful than the job needs (which is itself worth
    knowing) but the role says what the business intended.
    """

    #: Can reach everything, including the billing and the keys.
    ADMIN = "admin"

    #: Can reach the systems that hold other people's data or money.
    PRIVILEGED = "privileged"

    #: Can reach the finance and payroll systems.
    FINANCE = "finance"

    #: Can reach the ordinary business systems.
    STANDARD = "standard"


class TerminationType(str, Enum):
    """How the person left."""

    #: They handed in their notice and went.
    RESIGNATION = "resignation"

    #: They were let go.
    REDUNDANCY = "redundancy"

    #: Their contract ran out.
    END_OF_CONTRACT = "end_of_contract"


class PrivilegeLevel(str, Enum):
    """How much the account itself can do.

    This is read from the identity provider's records, so it can differ
    from the employee's role: an account left with admin rights after
    the person was moved to a standard job is worth more attention than
    the job would suggest.
    """

    #: The account can administer the system.
    ADMIN = "admin"

    #: The account can reach other people's data.
    PRIVILEGED = "privileged"

    #: The account can reach finance and payroll.
    FINANCE = "finance"

    #: The account does ordinary work.
    STANDARD = "standard"


class DeviceType(str, Enum):
    """What kind of device the account is registered against."""

    #: A company laptop or phone. The company can wipe it.
    CORPORATE = "corporate"

    #: The leaver's own phone or laptop. The company cannot wipe it,
    #: and cannot stop a password reset landing on it.
    PERSONAL = "personal"

    #: Nobody knows. The identity provider does not say.
    UNKNOWN = "unknown"


class AccessEventKind(str, Enum):
    """What the leaver did while they still had access."""

    #: They signed in.
    LOGIN = "login"

    #: They took data out of a system.
    DATA_EXPORT = "data_export"

    #: They gave somebody else access.
    PERMISSION_GRANT = "permission_grant"


class FindingKind(str, Enum):
    """What is wrong.

    These are not all the same kind of thing, and the reader has to be
    able to tell them apart. A shared account with nobody's name on it
    is an ownership problem, not a leaver problem. An account that was
    closed but still has a personal email on it is a different problem
    again from one that was never closed at all.
    """

    #: The account should have been closed and never was.
    STILL_OPEN = "still_open"

    #: The account was closed, but after the deadline it should have
    #: been closed by.
    LATE_REVOCATION = "late_revocation"

    #: A finance leaver's account was still live past the payroll
    #: cutoff, which is a later and separate deadline.
    PAYROLL_CUTOFF_BREACH = "payroll_cutoff_breach"

    #: The account was closed, but a personal email is still on it, so
    #: a password reset still lands somewhere the company cannot reach.
    PERSONAL_EMAIL_ON_FILE = "personal_email_on_file"

    #: The account is a shared or generic one, and nobody owns it.
    ORPHAN_SHARED_ACCOUNT = "orphan_shared_account"

    #: A contractor's account should have lapsed at the end of the
    #: contract and has not.
    CONTRACT_NOT_LAPSED = "contract_not_lapsed"


class Verdict(str, Enum):
    """What the business should do about a leaver.

    The verdict is the thing the reader acts on, so it says what to do
    and not merely what is wrong.
    """

    #: Everything is closed and in time. Nothing to do.
    CLEAN = "clean"

    #: Turn the access off now.
    DISABLE_ACCOUNT = "disable_account"

    #: The access is off, but it was off too late.
    INVESTIGATE_LATE = "investigate_late"

    #: The account is closed but the reset route is still open.
    CLEAR_PERSONAL_ROUTE = "clear_personal_route"

    #: A shared account with nobody's name on it.
    ASSIGN_AN_OWNER = "assign_an_owner"


class Severity(str, Enum):
    """How much a leaver's remaining access is worth worrying about."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class Employee:
    """One person, as the HR system knows them."""

    #: The business's own reference for the person.
    employee_id: str

    #: The person's name.
    name: str

    #: The job they did.
    role: str

    #: The department they were in.
    department: str

    #: Whether they were a contractor rather than an employee.
    is_contractor: bool = False

    #: How much their job let them reach.
    system_role: SystemRole = SystemRole.STANDARD


@dataclass(frozen=True, slots=True)
class Leaver:
    """One person who has left, as the HR leaver list knows them."""

    #: The person this is about.
    employee_id: str

    #: The last day they were meant to be here.
    last_working_day: date

    #: How they left.
    termination_type: TerminationType = TerminationType.RESIGNATION

    #: Whether they were in a finance role, which puts them in the
    #: payroll run and gives them a later, separate deadline.
    was_finance_role: bool = False

    #: Whether they held privileged access.
    was_privileged: bool = False


@dataclass(frozen=True, slots=True)
class Account:
    """One account in the identity provider's records.

    An account belongs to an employee, or it is a shared one. A shared
    account has no employee on it, which is why :attr:`employee_id` may
    be ``None``.
    """

    #: The identity provider's reference for the account.
    account_id: str

    #: The person who owns it, or ``None`` for a shared account.
    employee_id: str | None = None

    #: Which system it is on.
    system: str = "email"

    #: How much the account itself can do.
    privilege_level: PrivilegeLevel = PrivilegeLevel.STANDARD

    #: When the account was created.
    created_on: date | None = None

    #: When the account was closed, if it has been.
    revoked_on: date | None = None

    #: How the second factor is delivered.
    mfa_method: str = "app"

    #: What kind of device it is registered against.
    device_type: DeviceType = DeviceType.CORPORATE

    #: A personal email address on the account, which the company
    #: cannot disable and cannot stop a reset landing on.
    personal_contact_on_file: str | None = None

    #: Whether this is a shared or generic account, such as
    #: ``finance@`` or ``admin@``.
    is_shared: bool = False


@dataclass(frozen=True, slots=True)
class AccessEvent:
    """Something a leaver did while they still had access.

    The events are what separate "this should have been closed" from
    "this was used". An account that sat open for a month and was never
    touched is an exposure. An account that was used the day after the
    last working day to export a customer database is an incident.
    """

    #: The account the event happened on.
    account_id: str

    #: The day it happened.
    date: date

    #: What happened.
    kind: AccessEventKind = AccessEventKind.LOGIN

    #: How much weight the event carries. A data export weighs more
    #: than a sign-in.
    severity_weight: float = 1.0


@dataclass(frozen=True, slots=True)
class Policy:
    """The business's own assumptions.

    These are the numbers the business sets, not the numbers anybody
    else sets, and they are the numbers the report is written against.
    Every one of them is used by the engine.
    """

    #: How long the business allows between the last working day and
    #: the account being closed. In hours.
    revocation_sla_hours: int = 24

    #: The later deadline that applies to a finance role, because they
    #: are in the payroll run. In hours after the last working day.
    payroll_cutoff_hours: int = 72

    #: What a privileged or admin account that is still open is worth.
    privileged_exposure_cost: float = 40_000.0

    #: What a standard account that is still open is worth.
    standard_exposure_cost: float = 6_000.0

    #: What it costs the business to deal with an incident where a
    #: leaver's account was actually used after it should have been
    #: closed.
    incident_response_cost: float = 25_000.0

    #: What it costs to clear a personal email off a closed account,
    #: where the reset route is still open.
    personal_route_cost: float = 1_500.0

    #: The value bands the severity is cut at.
    critical_value: float = 50_000.0
    high_value: float = 15_000.0
    medium_value: float = 5_000.0

    #: The date the review is done as at. Every date question in the
    #: tool is asked as at this date, so the report does not change
    #: from one day to the next.
    as_at: date | None = None


@dataclass(frozen=True, slots=True)
class Book:
    """Everything the tool reads."""

    #: The people who left.
    leavers: tuple[Leaver, ...] = ()

    #: The people behind the leavers.
    employees: tuple[Employee, ...] = ()

    #: The accounts in the identity provider's records.
    accounts: tuple[Account, ...] = ()

    #: What the leavers did while they still had access.
    events: tuple[AccessEvent, ...] = ()

    #: The business's own assumptions.
    policy: Policy = field(default_factory=Policy)

    def employee_for(self, employee_id: str) -> Employee | None:
        """The employee with this reference, if the book has them."""
        for employee in self.employees:
            if employee.employee_id == employee_id:
                return employee
        return None

    def accounts_for(self, employee_id: str) -> tuple[Account, ...]:
        """The accounts belonging to this person."""
        return tuple(
            account for account in self.accounts if account.employee_id == employee_id
        )


@dataclass(frozen=True, slots=True)
class Finding:
    """One thing wrong with a leaver's access."""

    #: What is wrong.
    kind: FindingKind

    #: Why this matters, in words.
    reason_text: str

    #: What to do about it.
    action_text: str

    #: The account it is about, where it is about an account.
    account_id: str | None = None

    #: The money this finding is worth.
    cost: float = 0.0

    #: How many days late it is, where it is late.
    days_late: int = 0


@dataclass(frozen=True, slots=True)
class Assessment:
    """Everything the tool worked out about one row of the book.

    A row is either a leaver or an orphaned shared account. They are
    kept as separate rows because they are separate problems: a leaver's
    account has an owner and a deadline, and a shared account with
    nobody's name on it has neither.
    """

    #: The leaver this row is about, where it is about a leaver.
    leaver: Leaver | None

    #: The person, where the book knows them.
    employee: Employee | None

    #: The shared account this row is about, where it is about one.
    account: Account | None = None

    #: Everything wrong with this row.
    findings: tuple[Finding, ...] = ()

    #: Whether the account was used after the last working day.
    had_incident: bool = False

    #: The money the still-open access is expected to cost.
    exposure_cost: float = 0.0

    #: The money the incident response costs, where there is one.
    incident_cost: float = 0.0

    #: The money clearing the leftover reset routes costs.
    personal_route_cost: float = 0.0

    #: What the business should do about this row.
    verdict: Verdict = Verdict.CLEAN

    #: How much money is at stake.
    severity: Severity = Severity.NONE

    @property
    def reference(self) -> str:
        """The row's reference, as it appears in the report."""
        if self.leaver is not None:
            return self.leaver.employee_id
        if self.account is not None:
            return self.account.account_id
        return "unknown"

    @property
    def name(self) -> str:
        """The row's name, for a line of the report."""
        if self.employee is not None:
            return self.employee.name
        if self.account is not None:
            return f"the shared {self.account.system} account"
        return "unknown"

    @property
    def amount_at_stake(self) -> float:
        """What the reader should weigh this row by.

        The money at stake, not the number of accounts and not the
        number of findings. A leaver with three small findings can be
        a bigger problem than a leaver with one large one, so the band
        has to be cut on the money.
        """
        return self.exposure_cost + self.incident_cost + self.personal_route_cost

    @property
    def cost(self) -> float:
        """The total money this row is worth.

        An incident that has already been paid for is not also charged
        as an open exposure. One incident, one set of money.
        """
        return self.amount_at_stake
