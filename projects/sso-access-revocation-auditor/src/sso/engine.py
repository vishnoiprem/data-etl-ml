"""The judgement.

Which accounts a leaver should have lost and still has, which of those
were actually used, and what each one is worth.

The clocks matter more than anything else here, and there are two of
them, and they do not start at the same place. The revocation clock
starts on the **last working day**: that is when the person stopped
having any business being on the account. The payroll cutoff is a
different and later deadline, it applies only to somebody who was in
the finance role, and it is the point by which the account must be
closed so that the next payroll run does not pay them. Applying the
payroll deadline to everybody would say that a leaver who has nothing
to do with payroll was given three days of grace they were never
entitled to, and it would bury the real cases in the noise.

The rows of the book are also not all the same kind of thing. A leaver
has an owner and a deadline. A shared account with nobody's name on it
has neither, and it is a different exception from a leaver's account,
so it gets its own row rather than being attached to whoever happens
to be on the leaver list.
"""

from __future__ import annotations

from datetime import date, timedelta

from sso.model import (
    AccessEvent,
    Account,
    Assessment,
    Book,
    Employee,
    Finding,
    FindingKind,
    Leaver,
    Policy,
    PrivilegeLevel,
    Severity,
    SystemRole,
    Verdict,
)


def _days_between(start: date, end: date) -> int:
    """The number of days from one date to another."""
    return (end - start).days


def _as_at(book: Book) -> date:
    """The date the review is done as at.

    Every date question in the tool is asked as at this date, so the
    report does not change from one run to the next just because the
    clock moved. Where the business has not set one, the latest date
    anywhere in the book is used, which is the latest day the tool
    could have known anything.
    """
    if book.policy.as_at is not None:
        return book.policy.as_at
    dates = [leaver.last_working_day for leaver in book.leavers]
    dates.extend(
        account.revoked_on for account in book.accounts if account.revoked_on
    )
    dates.extend(event.date for event in book.events)
    if not dates:
        raise ValueError("the book has no dates in it, so there is nothing to assess")
    return max(dates)


def _days_allowance(hours: int) -> int:
    """Turn a service level in hours into whole days.

    A partial day of grace is not a thing an auditor can point at, so
    twenty-four hours is one day and one hour is also one day.
    """
    return -(-hours // 24)


def _revocation_due(leaver: Leaver, policy: Policy) -> date:
    """The date the account should have been closed by.

    This is the last working day plus the business's own service level
    allowance. The payroll cutoff is a separate and later deadline, and
    it applies only to a leaver who was in a finance role. It is not
    used here.
    """
    return leaver.last_working_day + timedelta(days=_days_allowance(
        policy.revocation_sla_hours
    ))


def _was_in_finance(leaver: Leaver, employee: Employee | None) -> bool:
    """Whether this leaver was in a finance role.

    Two records carry this: the HR leaver list says the person was in
    finance when they left, and the employee record says what their
    job was. They disagree often enough that the tool cannot tell
    which is right.

    The tool treats somebody as being in finance when *either* record
    says so. That is the same reasoning as the privileged band: the
    cost of being wrong is a leaver who can still reach the payroll
    system after the payroll run, and that is much more expensive than
    a deadline that applied and nothing happened.
    """
    if leaver.was_finance_role:
        return True
    if employee is not None and employee.system_role is SystemRole.FINANCE:
        return True
    return False


def _payroll_cutoff(
    leaver: Leaver,
    employee: Employee | None,
    policy: Policy,
) -> date | None:
    """The later deadline that applies to a finance role.

    Somebody who was in a finance role has to stay off the systems
    until the payroll run has gone, because the payroll run is what
    would pay them. After the cutoff they have to be off, and if they
    are not, that is a separate exception from an ordinary late
    revocation.

    This deadline applies to finance leavers and to nobody else. A
    leaver who had nothing to do with payroll has no payroll deadline,
    and giving them one would let a live account sit quietly for two
    more days for no reason at all.
    """
    if not _was_in_finance(leaver, employee):
        return None
    return leaver.last_working_day + timedelta(
        days=_days_allowance(policy.payroll_cutoff_hours)
    )


def _severity_for(amount: float, policy: Policy) -> Severity:
    """How much a row's remaining access is worth worrying about.

    The band is cut on the **money at stake**, not on the number of
    accounts and not on the number of findings.

    Counting accounts is the tempting thing to do and it is wrong. A
    leaver with six read-only accounts and a leaver with one admin
    account both come out as "six" and "one", and they are not remotely
    the same size of problem: the admin account is the one that can
    reach the customer database, and six read-only accounts are worth
    very little. The band has to say which one the reader should open
    first, and only the money can.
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


def _account_worth(
    account: Account,
    policy: Policy,
    leaver_was_privileged: bool = False,
) -> float:
    """What an account that is still open is worth.

    The band the business puts on the privilege level decides the
    figure. A privileged or admin account can reach other people's
    data, so an open one is worth far more than a standard account
    that can only read one person's own mail.

    Where the HR leaver list says the person held privileged access,
    the account is priced at the privileged band even if the account
    record says standard. The two records disagree often enough that
    the tool cannot tell which is right, and the whole point of the
    report is that the reader cannot be sure. When the leaver list
    says the person could reach other people's data, the account they
    could reach it through is priced as if they could, because the
    cost of being wrong is the price of a breach.
    """
    if leaver_was_privileged:
        return policy.privileged_exposure_cost
    if account.privilege_level in (PrivilegeLevel.ADMIN, PrivilegeLevel.PRIVILEGED):
        return policy.privileged_exposure_cost
    return policy.standard_exposure_cost


def _events_after(
    events: tuple[AccessEvent, ...],
    account: Account,
    last_working_day: date,
) -> tuple[AccessEvent, ...]:
    """The events on an account that happened after the last working day.

    The last working day is the last day the person was entitled to be
    on the account. An event on that day is the person doing their
    job on their last day, and it is not a breach. Only an event
    **after** that day is.

    This is why the comparison is strict. Using a day either side of
    the truth would either call an honest last day's work a breach or
    let a breach on the first day off the books.
    """
    return tuple(
        event
        for event in events
        if event.account_id == account.account_id and event.date > last_working_day
    )


def _who(employee: Employee | None, leaver: Leaver) -> str:
    """The person's name, for a sentence."""
    if employee is not None:
        return employee.name
    return f"Employee {leaver.employee_id}"


def _privilege(account: Account, leaver_was_privileged: bool = False) -> str:
    """The word for how powerful an account is.

    Where the HR leaver list says the person held privileged access,
    the account is called privileged here even if the account record
    says standard, because that is how the account is priced. A
    sentence that called it a standard account beside a privileged
    price would be telling the reader two different things.
    """
    if leaver_was_privileged:
        return "privileged"
    if account.privilege_level is PrivilegeLevel.ADMIN:
        return "administrator"
    if account.privilege_level is PrivilegeLevel.PRIVILEGED:
        return "privileged"
    if account.privilege_level is PrivilegeLevel.FINANCE:
        return "finance"
    return "standard"


def _still_open_finding(
    leaver: Leaver,
    account: Account,
    employee: Employee | None,
    policy: Policy,
) -> Finding:
    """The account was never closed."""
    return Finding(
        kind=FindingKind.STILL_OPEN,
        reason_text=(
            f"{_who(employee, leaver)}'s {account.system} account "
            f"{account.account_id} is still live. The last working day was "
            f"{leaver.last_working_day.isoformat()} and the account should "
            f"have been closed by {_revocation_due(leaver, policy).isoformat()}. "
            f"It is a {_privilege(account, leaver.was_privileged)} account, "
            f"so while it is live somebody can reach what it can reach."
        ),
        action_text=(
            f"Disable the {account.system} account {account.account_id} and "
            f"end any live session on it."
        ),
        account_id=account.account_id,
        cost=_account_worth(account, policy, leaver.was_privileged),
    )


def _late_revocation_finding(
    leaver: Leaver,
    account: Account,
    employee: Employee | None,
    policy: Policy,
    days_late: int,
) -> Finding:
    """The account was closed, but too late."""
    return Finding(
        kind=FindingKind.LATE_REVOCATION,
        reason_text=(
            f"The {account.system} account {account.account_id} was closed on "
            f"{account.revoked_on.isoformat()}, {days_late} days after it "
            f"should have been closed. "
            f"{_who(employee, leaver)}'s last working day was "
            f"{leaver.last_working_day.isoformat()}, and the business allows "
            f"{policy.revocation_sla_hours} hours for it to be turned off. "
            f"For those {days_late} days the account was still usable by "
            f"somebody who had left."
        ),
        action_text=(
            f"Check what was done on {account.account_id} in those "
            f"{days_late} days, and write the reason the account was not "
            f"closed on time."
        ),
        account_id=account.account_id,
        cost=0.0,
        days_late=days_late,
    )


def _payroll_finding(
    leaver: Leaver,
    account: Account,
    employee: Employee | None,
    policy: Policy,
    days_late: int,
) -> Finding:
    """A finance leaver's account was still live past the payroll cutoff.

    This is one finding for two situations, because the situation is
    the same either way: the account was usable when the payroll ran
    and it should not have been. The account is either still live now,
    or it was closed afterwards. The reader needs to know which, so the
    reason says, and the action differs -- one ends with closing the
    account and the other ends with checking what the payroll run did
    while it was still open.
    """
    cutoff = _payroll_cutoff(leaver, employee, policy)
    closed_on = account.revoked_on
    if closed_on is None:
        what_happened = (
            f"The {account.system} account {account.account_id} is still live "
            f"and was live through the run, {days_late} days past the cutoff."
        )
        what_to_do = (
            f"Check the payroll runs since {cutoff.isoformat()} for anything "
            f"paid out through {account.account_id}, and close the account."
        )
        cost = _account_worth(account, policy, leaver.was_privileged)
    else:
        what_happened = (
            f"The {account.system} account {account.account_id} was closed on "
            f"{closed_on.isoformat()}, {days_late} days after the run, so it "
            f"was live when the payroll went."
        )
        what_to_do = (
            f"Check the payroll runs between {cutoff.isoformat()} and "
            f"{closed_on.isoformat()} for anything paid out through "
            f"{account.account_id}, and write the reason the account was not "
            f"closed before the run."
        )
        # The access is already off, so there is no exposure left to
        # price. This is the same treatment an ordinary late revocation
        # gets: the failure happened, the account has been closed, and
        # what is left to do is find out what went wrong, not to
        # disable something that is already disabled. Putting an
        # exposure on it would say the business is still at risk from
        # an account it has already shut.
        cost = 0.0
    return Finding(
        kind=FindingKind.PAYROLL_CUTOFF_BREACH,
        reason_text=(
            f"{_who(employee, leaver)} was in a finance role, so the account "
            f"had to be closed before the payroll run on "
            f"{cutoff.isoformat()}. {what_happened} A leaver who can still "
            f"reach the payroll system after the run is a different case from "
            f"an ordinary late revocation."
        ),
        action_text=what_to_do,
        account_id=account.account_id,
        cost=cost,
        days_late=days_late,
    )


def _personal_email_finding(
    leaver: Leaver,
    account: Account,
    employee: Employee | None,
    policy: Policy,
) -> Finding:
    """The account is closed, but a personal email is still on it."""
    return Finding(
        kind=FindingKind.PERSONAL_EMAIL_ON_FILE,
        reason_text=(
            f"The {account.system} account {account.account_id} is closed, but "
            f"it still has {account.personal_contact_on_file} on file as the "
            f"recovery address, and the second factor goes to "
            f"{account.mfa_method}. Closing the account stops the account "
            f"being used, but it does not stop a password reset being sent "
            f"to a personal address the company cannot take away."
        ),
        action_text=(
            f"Remove {account.personal_contact_on_file} from "
            f"{account.account_id}, replace the recovery address with a "
            f"company one, and rotate the credentials on the account."
        ),
        account_id=account.account_id,
        cost=policy.personal_route_cost,
    )


def _contract_finding(
    leaver: Leaver,
    account: Account,
    employee: Employee | None,
    policy: Policy,
    days_late: int,
) -> Finding:
    """A contractor's account should have lapsed at the end of the contract."""
    return Finding(
        kind=FindingKind.CONTRACT_NOT_LAPSED,
        reason_text=(
            f"{_who(employee, leaver)} was a contractor, so the "
            f"{account.system} account {account.account_id} should have lapsed "
            f"when the contract ended on {leaver.last_working_day.isoformat()}. "
            f"It was still live {days_late} days later. A contractor's "
            f"account is meant to expire on its own; one that does not is a "
            f"contract that has run on without anybody deciding it had."
        ),
        action_text=(
            f"Close the {account.system} account {account.account_id} and set "
            f"the contract end date on it so that it lapses by itself next "
            f"time."
        ),
        account_id=account.account_id,
        cost=_account_worth(account, policy, leaver.was_privileged),
        days_late=days_late,
    )


def _shared_account_finding(account: Account, policy: Policy) -> Finding:
    """A shared account with nobody's name on it."""
    return Finding(
        kind=FindingKind.ORPHAN_SHARED_ACCOUNT,
        reason_text=(
            f"The {account.system} account {account.account_id} is a shared "
            f"account and it is still live. It has no employee on it, so "
            f"nobody is accountable for it and it will not be closed when "
            f"anybody leaves. This is an ownership problem rather than a "
            f"leaver problem, and it is listed separately for that reason."
        ),
        action_text=(
            f"Put a named owner on {account.account_id}, or close it and "
            f"replace it with a named account for whoever does the work."
        ),
        account_id=account.account_id,
        cost=policy.standard_exposure_cost,
    )


def _verdict_for(
    findings: tuple[Finding, ...],
    had_incident: bool,
    accounts: tuple[Account, ...] = (),
) -> Verdict:
    """What the business should do about this row.

    The verdict is chosen by the most serious kind of finding on the
    row, so that a row with an open account and a leftover personal
    route is not told to go and give a shared account an owner.

    A payroll breach is judged on whether the account is still live or
    was closed after the run, because the two call for opposite
    instructions. Telling a reader to disable an account that is
    already closed is no better than telling a reader to look into a
    breach while the account is still open and payable.
    """
    kinds = {finding.kind for finding in findings}
    if FindingKind.STILL_OPEN in kinds:
        return Verdict.DISABLE_ACCOUNT
    if FindingKind.PAYROLL_CUTOFF_BREACH in kinds:
        # Was the account closed, or is it still live?
        closed_ids = {a.account_id for a in accounts if a.revoked_on is not None}
        payroll_finding = next(
            f
            for f in findings
            if f.kind is FindingKind.PAYROLL_CUTOFF_BREACH
        )
        if payroll_finding.account_id in closed_ids:
            return Verdict.INVESTIGATE_LATE
        return Verdict.DISABLE_ACCOUNT
    if FindingKind.CONTRACT_NOT_LAPSED in kinds:
        return Verdict.DISABLE_ACCOUNT
    if FindingKind.ORPHAN_SHARED_ACCOUNT in kinds:
        return Verdict.ASSIGN_AN_OWNER
    if FindingKind.PERSONAL_EMAIL_ON_FILE in kinds:
        return Verdict.CLEAR_PERSONAL_ROUTE
    if FindingKind.LATE_REVOCATION in kinds:
        return Verdict.INVESTIGATE_LATE
    if had_incident:
        return Verdict.INVESTIGATE_LATE
    return Verdict.CLEAN


def assess_leaver(
    leaver: Leaver,
    book: Book,
    today: date,
) -> Assessment:
    """Work out what is wrong with one leaver's access and what to do."""
    policy = book.policy
    employee = book.employee_for(leaver.employee_id)
    findings: list[Finding] = []

    accounts = book.accounts_for(leaver.employee_id)
    due = _revocation_due(leaver, policy)
    cutoff = _payroll_cutoff(leaver, employee, policy)

    for account in accounts:
        if account.revoked_on is None:
            # The account was never closed. There are three cases and
            # they are not the same: a contractor's account was meant
            # to lapse on its own and did not, a finance leaver's
            # account has a later and separate payroll deadline, and
            # everybody else's was meant to be closed by hand.
            if employee is not None and employee.is_contractor:
                days_late = _days_between(leaver.last_working_day, today)
                findings.append(
                    _contract_finding(leaver, account, employee, policy, days_late)
                )
                continue

            if cutoff is not None and today > cutoff:
                days_late = _days_between(cutoff, today)
                findings.append(
                    _payroll_finding(leaver, account, employee, policy, days_late)
                )
                continue

            if today > due:
                findings.append(_still_open_finding(leaver, account, employee, policy))
                continue

            # The account is still live, but the business has not yet
            # run out of time to close it. That is not an exception.
            continue

        # The account has been closed. It can still be wrong in two
        # ways: it was closed too late, and it was closed but left a
        # personal route in behind it.
        closed_on = account.revoked_on

        # Which deadline governs this account?
        #
        # For a finance leaver it is the payroll cutoff and not the
        # ordinary service level, and that is true whether the account
        # was closed or not. The payroll cutoff is the later of the
        # two, so the finance leaver was entitled to keep the account
        # until then; closing it after that date is a payroll breach,
        # not an ordinary late revocation, and the days are counted
        # from the cutoff.
        #
        # The two cases are measured against different dates but they
        # are the same lateness, so only one of them is reported. An
        # account that was closed two days after the payroll cutoff was
        # late against the cutoff and late against the service level,
        # and saying both would count one failure twice.
        if cutoff is not None and closed_on > cutoff:
            days_late = _days_between(cutoff, closed_on)
            findings.append(
                _payroll_finding(leaver, account, employee, policy, days_late)
            )
        else:
            late_by = _days_between(due, closed_on)
            if late_by > 0:
                findings.append(
                    _late_revocation_finding(leaver, account, employee, policy, late_by)
                )

        if account.personal_contact_on_file:
            findings.append(
                _personal_email_finding(leaver, account, employee, policy)
            )

    # Was the access actually used after the last working day? That is
    # the difference between a breach waiting to happen and an incident
    # that has already happened.
    #
    # It does not matter whether the account was closed afterwards. An
    # account that was used on the day after the leaver left and closed
    # a week later is exactly as much of an incident as one that is
    # still live now: the use has happened, and no amount of closing
    # the account afterwards undoes it.
    used_account_ids = {
        account.account_id
        for account in accounts
        if _events_after(book.events, account, leaver.last_working_day)
    }
    had_incident = bool(used_account_ids)

    incident_cost = 0.0
    if had_incident:
        incident_cost = policy.incident_response_cost

    # The open exposure is the money at stake in the accounts that are
    # still live. Where an account was actually used, it has already
    # become an incident and the money for it is the response cost, so
    # it is not also charged as an open exposure: one incident, one
    # set of money. Any *other* account on the same leaver that is
    # still live is still an open exposure and is charged for it.
    exposure_cost = sum(
        finding.cost
        for finding in findings
        if finding.kind
        in (FindingKind.STILL_OPEN, FindingKind.PAYROLL_CUTOFF_BREACH,
            FindingKind.CONTRACT_NOT_LAPSED)
        and finding.account_id not in used_account_ids
    )

    personal_route_cost = sum(
        finding.cost
        for finding in findings
        if finding.kind is FindingKind.PERSONAL_EMAIL_ON_FILE
    )

    findings_tuple = tuple(findings)
    verdict = _verdict_for(findings_tuple, had_incident, tuple(accounts))

    return Assessment(
        leaver=leaver,
        employee=employee,
        findings=findings_tuple,
        had_incident=had_incident,
        exposure_cost=exposure_cost,
        incident_cost=incident_cost,
        personal_route_cost=personal_route_cost,
        verdict=verdict,
        severity=_severity_for(
            exposure_cost + incident_cost + personal_route_cost, policy
        ),
    )


def assess_shared_accounts(book: Book) -> tuple[Assessment, ...]:
    """The shared accounts that are still live and have nobody on them.

    These are their own rows. A shared account is not a leaver's
    account: it has no owner, so it has nobody whose leaving could have
    closed it, and attaching it to a leaver would say that a leaver
    failed to close an account that was never theirs to close.
    """
    rows: list[Assessment] = []
    for account in book.accounts:
        if not account.is_shared:
            continue
        if account.employee_id is not None:
            continue
        if account.revoked_on is not None:
            continue
        finding = _shared_account_finding(account, book.policy)
        exposure_cost = finding.cost
        rows.append(
            Assessment(
                leaver=None,
                employee=None,
                account=account,
                findings=(finding,),
                exposure_cost=exposure_cost,
                verdict=Verdict.ASSIGN_AN_OWNER,
                severity=_severity_for(exposure_cost, book.policy),
            )
        )
    return tuple(rows)


def assess(book: Book) -> tuple[Assessment, ...]:
    """Work out what is wrong with every row in the book."""
    today = _as_at(book)
    leaver_rows = tuple(assess_leaver(leaver, book, today) for leaver in book.leavers)
    return leaver_rows + assess_shared_accounts(book)


def _flagged(assessments: tuple[Assessment, ...]) -> tuple[Assessment, ...]:
    """The rows with something wrong with them.

    A leaver whose accounts are all closed and in time is not an
    exception and must not carry any money.
    """
    return tuple(
        assessment
        for assessment in assessments
        if assessment.findings or assessment.had_incident
    )


def total_exposure(assessments: tuple[Assessment, ...]) -> float:
    """What the still-open accounts on the book are expected to cost.

    This is the money at stake in accounts that are still live and have
    not been used. It is never added to the cost of an incident
    response: an incident is a thing that has happened and been paid
    for, and charging it again as an open exposure would be two bills
    for one event.
    """
    return sum(assessment.exposure_cost for assessment in assessments)


def total_incident_cost(assessments: tuple[Assessment, ...]) -> float:
    """What it costs to respond to the incidents on the book."""
    return sum(assessment.incident_cost for assessment in assessments)


def total_personal_route_cost(assessments: tuple[Assessment, ...]) -> float:
    """What it costs to clear the leftover reset routes."""
    return sum(assessment.personal_route_cost for assessment in assessments)


def total_cost(assessments: tuple[Assessment, ...]) -> float:
    """Everything the book costs, in one figure."""
    return sum(assessment.amount_at_stake for assessment in assessments)


def flagged_row_count(assessments: tuple[Assessment, ...]) -> int:
    """How many rows the totals are about."""
    return len(_flagged(assessments))


def worst_severity(assessments: tuple[Assessment, ...]) -> Severity:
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


def finding_counts(assessments: tuple[Assessment, ...]) -> dict[FindingKind, int]:
    """How many of each kind of finding there are on the book."""
    counts: dict[FindingKind, int] = {}
    for assessment in assessments:
        for finding in assessment.findings:
            counts[finding.kind] = counts.get(finding.kind, 0) + 1
    return counts


def incident_row_count(assessments: tuple[Assessment, ...]) -> int:
    """How many rows' accounts were actually used after the leaver left."""
    return sum(1 for assessment in assessments if assessment.had_incident)
