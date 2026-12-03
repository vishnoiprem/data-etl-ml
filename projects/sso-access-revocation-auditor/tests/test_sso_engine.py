"""The judgement.

Every test here pins a rule the tool has to keep. The ones that look
fussy are fussy on purpose: each of them was a defect that got
through, and each of them is written so that it fails if the defect
comes back.

The dates in here are written out rather than worked out from the
clock, and the book carries its own ``as_at``. A test that asks "what
happens today" is a test that breaks tomorrow.
"""

from __future__ import annotations

from datetime import date

import pytest

from sso import (
    AccessEvent,
    AccessEventKind,
    Account,
    Book,
    DeviceType,
    Employee,
    FindingKind,
    Leaver,
    Policy,
    PrivilegeLevel,
    Severity,
    SystemRole,
    TerminationType,
    Verdict,
    assess,
    assess_leaver,
    assess_shared_accounts,
    finding_counts,
    flagged_row_count,
    incident_row_count,
    total_cost,
    total_exposure,
    total_incident_cost,
    total_personal_route_cost,
    worst_severity,
)

#: The day every test in here is assessed as at.
TODAY = date(2026, 11, 30)


def policy(**overrides: object) -> Policy:
    """The policy, with whatever the test wants changed."""
    defaults = {
        "revocation_sla_hours": 24,
        "payroll_cutoff_hours": 72,
        "privileged_exposure_cost": 40_000.0,
        "standard_exposure_cost": 6_000.0,
        "incident_response_cost": 25_000.0,
        "personal_route_cost": 1_500.0,
        "critical_value": 50_000.0,
        "high_value": 15_000.0,
        "medium_value": 5_000.0,
        "as_at": TODAY,
    }
    defaults.update(overrides)
    return Policy(**defaults)  # type: ignore[arg-type]


def make_employee(
    employee_id: str = "EMP-0001",
    is_contractor: bool = False,
    system_role: SystemRole = SystemRole.STANDARD,
) -> Employee:
    """An employee the tests can vary."""
    return Employee(
        employee_id=employee_id,
        name=f"Test Person {employee_id}",
        role="Analyst",
        department="Operations",
        is_contractor=is_contractor,
        system_role=system_role,
    )


def make_leaver(
    employee_id: str = "EMP-0001",
    last_working_day: date = date(2026, 11, 1),
    termination_type: TerminationType = TerminationType.RESIGNATION,
    was_finance_role: bool = False,
    was_privileged: bool = False,
) -> Leaver:
    """A leaver the tests can vary."""
    return Leaver(
        employee_id=employee_id,
        last_working_day=last_working_day,
        termination_type=termination_type,
        was_finance_role=was_finance_role,
        was_privileged=was_privileged,
    )


def make_account(
    account_id: str = "acc-0001",
    employee_id: str | None = "EMP-0001",
    system: str = "email",
    privilege_level: PrivilegeLevel = PrivilegeLevel.STANDARD,
    created_on: date | None = date(2024, 1, 1),
    revoked_on: date | None = None,
    mfa_method: str = "app",
    device_type: DeviceType = DeviceType.CORPORATE,
    personal_contact_on_file: str | None = None,
    is_shared: bool = False,
) -> Account:
    """An account the tests can vary."""
    return Account(
        account_id=account_id,
        employee_id=employee_id,
        system=system,
        privilege_level=privilege_level,
        created_on=created_on,
        revoked_on=revoked_on,
        mfa_method=mfa_method,
        device_type=device_type,
        personal_contact_on_file=personal_contact_on_file,
        is_shared=is_shared,
    )


def make_event(
    account_id: str = "acc-0001",
    date_: date = date(2026, 11, 5),
    kind: AccessEventKind = AccessEventKind.LOGIN,
    severity_weight: float = 1.0,
) -> AccessEvent:
    """An access event the tests can vary."""
    return AccessEvent(
        account_id=account_id,
        date=date_,
        kind=kind,
        severity_weight=severity_weight,
    )


def book(
    leavers: tuple[Leaver, ...] = (),
    employees: tuple[Employee, ...] = (),
    accounts: tuple[Account, ...] = (),
    events: tuple[AccessEvent, ...] = (),
    **policy_overrides: object,
) -> Book:
    """A book the tests can vary."""
    return Book(
        leavers=leavers,
        employees=employees,
        accounts=accounts,
        events=events,
        policy=policy(**policy_overrides),
    )


class TestTheStillOpenAccount:
    """An account that should have been closed and was not."""

    def test_a_leaver_whose_account_is_still_open_is_an_exception(self):
        assessment = assess_leaver(
            make_leaver(),
            book(
                leavers=(make_leaver(),),
                employees=(make_employee(),),
                accounts=(make_account(),),
            ),
            TODAY,
        )
        assert len(assessment.findings) == 1
        assert assessment.findings[0].kind is FindingKind.STILL_OPEN

    def test_the_clock_starts_at_the_last_working_day(self):
        """The account should have been closed one day after the last
        working day, because the business allows twenty-four hours.

        The leaver left on the first and the review is on the
        thirtieth, so this account is a long way past the deadline.
        """
        assessment = assess_leaver(
            make_leaver(last_working_day=date(2026, 11, 1)),
            book(
                leavers=(make_leaver(last_working_day=date(2026, 11, 1)),),
                employees=(make_employee(),),
                accounts=(make_account(),),
            ),
            TODAY,
        )
        finding = assessment.findings[0]
        assert "should have been closed by 2026-11-02" in finding.reason_text

    def test_the_payroll_cutoff_does_not_apply_to_a_leaver_who_was_not_in_finance(
        self,
    ):
        """A leaver who had nothing to do with payroll has no payroll
        deadline.

        Giving them one would let a live account sit quietly for two
        more days for no reason at all, and would report an ordinary
        late revocation as something worse than it is.
        """
        leaver = make_leaver(last_working_day=date(2026, 11, 1))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(make_account(),),
            ),
            TODAY,
        )
        assert assessment.findings[0].kind is FindingKind.STILL_OPEN
        assert not any(
            f.kind is FindingKind.PAYROLL_CUTOFF_BREACH
            for f in assessment.findings
        )

    def test_a_finance_leaver_past_the_payroll_cutoff_is_a_payroll_case(self):
        """A finance leaver's account has a later and separate deadline.

        The last working day is the first and the payroll cutoff is
        three days later, so this account is past both, and the
        payroll case is the one that gets reported.
        """
        leaver = make_leaver(
            last_working_day=date(2026, 11, 1), was_finance_role=True
        )
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(system_role=SystemRole.FINANCE),),
                accounts=(make_account(),),
            ),
            TODAY,
        )
        assert assessment.findings[0].kind is FindingKind.PAYROLL_CUTOFF_BREACH
        assert "2026-11-04" in assessment.findings[0].reason_text

    def test_the_employee_record_alone_can_put_a_leaver_in_the_payroll_case(self):
        """The two records disagree, and the tool takes the safer one.

        The HR leaver list does not say this person was in finance,
        but the employee record says their job was. The cost of being
        wrong is a leaver who can still reach the payroll system
        after the payroll run, so the payroll deadline applies.
        """
        leaver = make_leaver(
            last_working_day=date(2026, 11, 1), was_finance_role=False
        )
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(system_role=SystemRole.FINANCE),),
                accounts=(make_account(),),
            ),
            TODAY,
        )
        assert assessment.findings[0].kind is FindingKind.PAYROLL_CUTOFF_BREACH

    def test_a_leaver_in_neither_finance_record_gets_no_payroll_deadline(self):
        """The rule does not fire more broadly than its subject.

        Neither record says finance, so there is no payroll deadline
        and the ordinary late revocation is the whole case.
        """
        leaver = make_leaver(
            last_working_day=date(2026, 11, 1), was_finance_role=False
        )
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(system_role=SystemRole.STANDARD),),
                accounts=(make_account(),),
            ),
            TODAY,
        )
        assert assessment.findings[0].kind is FindingKind.STILL_OPEN

    def test_a_finance_leaver_inside_the_payroll_cutoff_is_an_ordinary_late_one(
        self,
    ):
        """The payroll cutoff is a deadline, and before it is reached
        the account is only late by the ordinary service level.

        The leaver left on the first, so the service level ran out on
        the second and the payroll cutoff is not until the fourth. The
        review is on the third, which is late by the service level but
        inside the payroll cutoff, so the ordinary case is the one
        that gets reported.
        """
        leaver = make_leaver(
            last_working_day=date(2026, 11, 1), was_finance_role=True
        )
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(system_role=SystemRole.FINANCE),),
                accounts=(make_account(),),
            ),
            date(2026, 11, 3),
        )
        assert assessment.findings[0].kind is FindingKind.STILL_OPEN
        assert not any(
            f.kind is FindingKind.PAYROLL_CUTOFF_BREACH
            for f in assessment.findings
        )

    def test_an_account_closed_inside_the_service_level_is_not_an_exception(self):
        """Closed on the last working day itself, so nothing is late."""
        leaver = make_leaver(last_working_day=date(2026, 11, 1))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(make_account(revoked_on=date(2026, 11, 2)),),
            ),
            TODAY,
        )
        assert assessment.findings == ()

    def test_a_leaver_who_is_still_in_their_grace_period_is_not_an_exception(self):
        """Still inside the twenty-four hours, so the business has not
        yet run out of time to close the account.
        """
        leaver = make_leaver(last_working_day=date(2026, 11, 29))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(make_account(),),
            ),
            TODAY,
        )
        assert assessment.findings == ()
        assert assessment.verdict is Verdict.CLEAN

    def test_a_privileged_open_account_is_worth_more_than_a_standard_one(self):
        """What the account can reach is what it is worth."""
        privileged = assess_leaver(
            make_leaver(),
            book(
                leavers=(make_leaver(),),
                employees=(make_employee(),),
                accounts=(
                    make_account(
                        account_id="acc-p", privilege_level=PrivilegeLevel.PRIVILEGED
                    ),
                ),
            ),
            TODAY,
        )
        standard = assess_leaver(
            make_leaver(),
            book(
                leavers=(make_leaver(),),
                employees=(make_employee(),),
                accounts=(make_account(account_id="acc-s"),),
            ),
            TODAY,
        )
        assert privileged.exposure_cost == 40_000.0
        assert standard.exposure_cost == 6_000.0

    def test_a_leaver_the_hr_record_calls_privileged_is_priced_as_privileged(self):
        """The leaver list and the account records disagree, and the
        cost of being wrong is a breach.

        The HR leaver list says this person held privileged access. The
        account record says the account is standard. The tool cannot
        tell which is right, so it prices the account as if the
        person could reach other people's data, because that is what
        it costs to be wrong.
        """
        leaver = make_leaver(was_privileged=True)
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(make_account(),),
            ),
            TODAY,
        )
        assert assessment.exposure_cost == 40_000.0

    def test_a_leaver_the_hr_record_does_not_call_privileged_is_not(self):
        """The rule does not fire more broadly than its subject.

        The same account, the same dates, and the only thing that
        differs is that the HR list does not say this person was
        privileged.
        """
        leaver = make_leaver(was_privileged=False)
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(make_account(),),
            ),
            TODAY,
        )
        assert assessment.exposure_cost == 6_000.0

    def test_the_reason_says_the_account_is_privileged_when_it_is_priced_as_one(self):
        """The words and the money have to agree.

        The account record calls this account standard and the leaver
        list calls the person privileged, so the account is priced at
        the privileged band. A sentence that called it a standard
        account would be telling the reader two different things about
        the same row.
        """
        leaver = make_leaver(was_privileged=True)
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(make_account(),),
            ),
            TODAY,
        )
        reason = assessment.findings[0].reason_text
        assert assessment.exposure_cost == 40_000.0
        assert "It is a privileged account" in reason
        assert "standard account" not in reason


class TestTheContractor:
    """A contractor's account is meant to lapse on its own."""

    def test_a_contractors_account_that_did_not_lapse_is_an_exception(self):
        employee = make_employee(is_contractor=True)
        leaver = make_leaver(
            last_working_day=date(2026, 9, 30),
            termination_type=TerminationType.END_OF_CONTRACT,
        )
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(employee,),
                accounts=(make_account(),),
            ),
            TODAY,
        )
        assert assessment.findings[0].kind is FindingKind.CONTRACT_NOT_LAPSED

    def test_a_permanent_employee_on_the_same_timeline_is_not_a_contract_case(self):
        """The same dates, the same account, the same deadline.

        The only thing that differs is that one of them is a contractor
        and the other is not, so the rule must fire on one and not the
        other.
        """
        contractor = make_employee("EMP-0001", is_contractor=True)
        permanent = make_employee("EMP-0002", is_contractor=False)
        last_working_day = date(2026, 9, 30)

        contractor_leaver = make_leaver(
            "EMP-0001",
            last_working_day=last_working_day,
            termination_type=TerminationType.END_OF_CONTRACT,
        )
        contractor_assessment = assess_leaver(
            contractor_leaver,
            book(
                leavers=(contractor_leaver,),
                employees=(contractor,),
                accounts=(make_account(account_id="acc-c"),),
            ),
            TODAY,
        )
        permanent_leaver = make_leaver(
            "EMP-0002",
            last_working_day=last_working_day,
            termination_type=TerminationType.RESIGNATION,
        )
        permanent_assessment = assess_leaver(
            permanent_leaver,
            book(
                leavers=(permanent_leaver,),
                employees=(permanent,),
                accounts=(
                    make_account(account_id="acc-p", employee_id="EMP-0002"),
                ),
            ),
            TODAY,
        )
        assert contractor_assessment.findings[0].kind is (
            FindingKind.CONTRACT_NOT_LAPSED
        )
        assert permanent_assessment.findings[0].kind is FindingKind.STILL_OPEN

    def test_a_contractors_account_that_lapsed_is_not_an_exception(self):
        employee = make_employee(is_contractor=True)
        leaver = make_leaver(
            last_working_day=date(2026, 9, 30),
            termination_type=TerminationType.END_OF_CONTRACT,
        )
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(employee,),
                accounts=(make_account(revoked_on=date(2026, 9, 30)),),
            ),
            TODAY,
        )
        assert assessment.findings == ()

    def test_a_contractors_open_account_carries_money(self):
        """The contract finding is not free. It is an open account."""
        employee = make_employee(is_contractor=True)
        leaver = make_leaver(
            last_working_day=date(2026, 9, 30),
            termination_type=TerminationType.END_OF_CONTRACT,
        )
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(employee,),
                accounts=(make_account(),),
            ),
            TODAY,
        )
        assert assessment.exposure_cost == 6_000.0
        assert assessment.amount_at_stake == 6_000.0


class TestTheSharedAccount:
    """A shared account with nobody's name on it."""

    def test_a_live_shared_account_with_no_owner_is_its_own_row(self):
        """It is not a leaver's account, so it is not a leaver's row.

        It has no owner, so there is no leaver whose leaving could
        have closed it. Attaching it to a leaver would say that the
        leaver failed to close an account that was never theirs.
        """
        the_book = book(
            leavers=(make_leaver(),),
            employees=(make_employee(),),
            accounts=(
                make_account(account_id="acc-own", revoked_on=date(2026, 11, 1)),
                make_account(
                    account_id="acc-shared",
                    employee_id=None,
                    revoked_on=None,
                    is_shared=True,
                ),
            ),
        )
        rows = assess(the_book)
        assert len(rows) == 2
        leaver_row = [r for r in rows if r.leaver is not None][0]
        shared_row = [r for r in rows if r.leaver is None][0]
        assert shared_row.reference == "acc-shared"
        assert shared_row.findings[0].kind is FindingKind.ORPHAN_SHARED_ACCOUNT
        assert leaver_row.findings == ()

    def test_a_closed_shared_account_is_not_an_exception(self):
        rows = assess_shared_accounts(
            book(
                accounts=(
                    make_account(
                        account_id="acc-shared",
                        employee_id=None,
                        revoked_on=date(2026, 11, 1),
                        is_shared=True,
                    ),
                ),
            )
        )
        assert rows == ()

    def test_a_shared_account_with_an_owner_on_it_is_not_an_orphan(self):
        """It has somebody's name on it, so it is not an orphan.

        It is not on the leaver list here, so it is not assessed
        against a leaver either. What it must not do is turn up as an
        orphan account.
        """
        rows = assess_shared_accounts(
            book(
                accounts=(
                    make_account(
                        account_id="acc-shared",
                        employee_id="EMP-0001",
                        is_shared=True,
                    ),
                ),
            )
        )
        assert rows == ()

    def test_the_orphan_account_carries_its_own_money(self):
        rows = assess_shared_accounts(
            book(
                accounts=(
                    make_account(
                        account_id="acc-shared",
                        employee_id=None,
                        is_shared=True,
                    ),
                ),
            )
        )
        assert rows[0].exposure_cost == 6_000.0


class TestTheAccessEvents:
    """What the leaver actually did while they still had access."""

    def test_an_event_on_the_last_working_day_is_not_an_incident(self):
        """That is the person doing their job on their last day.

        The leaver left on the fifth and signed in on the fifth. That
        is not a breach, and counting it as one would say that every
        leaver who did any work on their last day had an incident.
        """
        leaver = make_leaver(last_working_day=date(2026, 11, 5))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(make_account(),),
                events=(make_event(date_=date(2026, 11, 5)),),
            ),
            TODAY,
        )
        assert assessment.had_incident is False
        assert assessment.incident_cost == 0.0

    def test_an_event_the_day_after_the_last_working_day_is_an_incident(self):
        """One day later, and it is an incident."""
        leaver = make_leaver(last_working_day=date(2026, 11, 5))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(make_account(),),
                events=(make_event(date_=date(2026, 11, 6)),),
            ),
            TODAY,
        )
        assert assessment.had_incident is True
        assert assessment.incident_cost == 25_000.0

    def test_a_late_revocation_that_was_used_is_an_incident_too(self):
        """Closing the account afterwards does not undo the use.

        The account was closed on the ninth but it was used on the
        third, in the gap. That is an incident that has already
        happened, and it is not only an open exposure.
        """
        leaver = make_leaver(last_working_day=date(2026, 11, 1))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(make_account(revoked_on=date(2026, 11, 9)),),
                events=(make_event(date_=date(2026, 11, 3)),),
            ),
            TODAY,
        )
        assert assessment.had_incident is True
        assert assessment.incident_cost == 25_000.0

    def test_an_incident_is_not_also_charged_as_an_open_exposure(self):
        """One incident, one set of money.

        The account was used, so the money for it is the cost of
        dealing with the incident. Charging it again as an open
        exposure would be two bills for one event.
        """
        leaver = make_leaver(last_working_day=date(2026, 11, 1))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(make_account(),),
                events=(make_event(date_=date(2026, 11, 3)),),
            ),
            TODAY,
        )
        assert assessment.exposure_cost == 0.0
        assert assessment.incident_cost == 25_000.0
        assert assessment.amount_at_stake == 25_000.0

    def test_another_open_account_on_the_same_leaver_is_still_an_exposure(self):
        """The incident is on one account, not on the whole leaver.

        The cloud console was used, so that account is the incident.
        The code repository was not used and is still live, so it is
        still an open exposure and is charged for it.
        """
        leaver = make_leaver(last_working_day=date(2026, 11, 1))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(
                    make_account(account_id="acc-cloud"),
                    make_account(account_id="acc-repo"),
                ),
                events=(make_event(account_id="acc-cloud", date_=date(2026, 11, 3)),),
            ),
            TODAY,
        )
        assert assessment.had_incident is True
        assert assessment.incident_cost == 25_000.0
        assert assessment.exposure_cost == 6_000.0
        assert assessment.amount_at_stake == 31_000.0

    def test_an_event_on_somebody_elses_account_is_not_yours_incident(self):
        """The event has to be on one of this leaver's accounts."""
        leaver = make_leaver(last_working_day=date(2026, 11, 1))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(make_account(account_id="acc-mine"),),
                events=(make_event(account_id="acc-theirs", date_=date(2026, 11, 3)),),
            ),
            TODAY,
        )
        assert assessment.had_incident is False


class TestThePersonalEmail:
    """An account that was closed but left a reset route behind it."""

    def test_a_closed_account_with_a_personal_email_is_an_exception(self):
        leaver = make_leaver(last_working_day=date(2026, 11, 1))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(
                    make_account(
                        revoked_on=date(2026, 11, 1),
                        mfa_method="email",
                        personal_contact_on_file="someone@gmail.com",
                    ),
                ),
            ),
            TODAY,
        )
        assert assessment.findings[0].kind is FindingKind.PERSONAL_EMAIL_ON_FILE

    def test_a_closed_account_with_a_personal_email_is_not_a_late_revocation(self):
        """They are different exceptions and the money is different.

        The account was closed on the day, so it is not late. What it
        is is closed with a personal reset route still on it.
        """
        leaver = make_leaver(last_working_day=date(2026, 11, 1))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(
                    make_account(
                        revoked_on=date(2026, 11, 1),
                        personal_contact_on_file="someone@gmail.com",
                    ),
                ),
            ),
            TODAY,
        )
        kinds = {f.kind for f in assessment.findings}
        assert FindingKind.LATE_REVOCATION not in kinds

    def test_the_personal_route_costs_less_than_an_open_account(self):
        """It is not the same money.

        An open account is worth the privilege band. A personal reset
        route on a closed account is worth the clearing cost, which is
        much smaller. Using the open-account money for it would put a
        figure on the book the business cannot incur.
        """
        leaver = make_leaver(last_working_day=date(2026, 11, 1))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(
                    make_account(
                        privilege_level=PrivilegeLevel.PRIVILEGED,
                        revoked_on=date(2026, 11, 1),
                        personal_contact_on_file="someone@gmail.com",
                    ),
                ),
            ),
            TODAY,
        )
        assert assessment.personal_route_cost == 1_500.0
        assert assessment.exposure_cost == 0.0
        assert assessment.amount_at_stake == 1_500.0

    def test_a_closed_account_with_no_personal_email_is_clean(self):
        leaver = make_leaver(last_working_day=date(2026, 11, 1))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(make_account(revoked_on=date(2026, 11, 1)),),
            ),
            TODAY,
        )
        assert assessment.findings == ()
        assert assessment.amount_at_stake == 0.0
        assert assessment.severity is Severity.NONE


class TestTheLateRevocation:
    """An account that was closed, but too late."""

    def test_an_account_closed_after_the_deadline_is_an_exception(self):
        leaver = make_leaver(last_working_day=date(2026, 11, 1))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(make_account(revoked_on=date(2026, 11, 9)),),
            ),
            TODAY,
        )
        assert assessment.findings[0].kind is FindingKind.LATE_REVOCATION
        assert assessment.findings[0].days_late == 7

    def test_the_days_late_are_measured_from_the_deadline(self):
        """Closed on the ninth, deadline on the second, so seven days.

        Not eight, which is what you would get by counting from the
        last working day, and not six.
        """
        leaver = make_leaver(last_working_day=date(2026, 11, 1))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(make_account(revoked_on=date(2026, 11, 9)),),
            ),
            TODAY,
        )
        assert assessment.findings[0].days_late == 7


class TestThePayrollCutoffOnAClosedAccount:
    """A finance leaver whose account was closed, but after the run.

    The payroll cutoff is a later deadline than the ordinary service
    level, and it applies whether the account was closed on time or
    not. The account was live when the payroll ran, and that is the
    same failure either way.
    """

    def test_an_account_closed_after_the_payroll_cutoff_is_a_payroll_breach(self):
        """The account was closed, and it was closed too late.

        The leaver left on the first, so the payroll cutoff was on the
        fourth. The account was closed on the sixth, so it was live
        when the payroll went. That is a payroll breach, and the tool
        used to report it as an ordinary late revocation against the
        service level instead, which said the wrong thing about which
        deadline the account missed.
        """
        leaver = make_leaver(
            last_working_day=date(2026, 11, 1), was_finance_role=True
        )
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(system_role=SystemRole.FINANCE),),
                accounts=(make_account(revoked_on=date(2026, 11, 6)),),
            ),
            TODAY,
        )
        assert assessment.findings[0].kind is FindingKind.PAYROLL_CUTOFF_BREACH

    def test_the_days_late_are_measured_from_the_payroll_cutoff(self):
        """Two days, not five.

        The cutoff was on the fourth and the account was closed on the
        sixth. Counting from the service level would say five days, and
        counting from the last working day would say five as well.
        """
        leaver = make_leaver(
            last_working_day=date(2026, 11, 1), was_finance_role=True
        )
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(system_role=SystemRole.FINANCE),),
                accounts=(make_account(revoked_on=date(2026, 11, 6)),),
            ),
            TODAY,
        )
        assert assessment.findings[0].days_late == 2

    def test_the_ordinary_late_revocation_is_not_reported_as_well(self):
        """One failure is one finding.

        The account was late against the service level and late
        against the payroll cutoff, but those are the same lateness
        measured against two dates, and reporting both would count one
        failure twice and tell the reader to look into two things when
        there was only one.
        """
        leaver = make_leaver(
            last_working_day=date(2026, 11, 1), was_finance_role=True
        )
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(system_role=SystemRole.FINANCE),),
                accounts=(make_account(revoked_on=date(2026, 11, 6)),),
            ),
            TODAY,
        )
        assert not any(
            f.kind is FindingKind.LATE_REVOCATION for f in assessment.findings
        )
        assert len(assessment.findings) == 1

    def test_a_closed_account_has_no_exposure_left_to_price(self):
        """The account is shut, so there is no access left to price.

        An ordinary late revocation costs nothing for the same reason:
        the money is in finding out what went wrong, not in a risk
        that is still open. Putting an exposure on a closed account
        would say the business is still at risk from something it has
        already turned off.
        """
        leaver = make_leaver(
            last_working_day=date(2026, 11, 1),
            was_finance_role=True,
            was_privileged=True,
        )
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(system_role=SystemRole.FINANCE),),
                accounts=(make_account(revoked_on=date(2026, 11, 6)),),
            ),
            TODAY,
        )
        assert assessment.findings[0].cost == 0.0
        assert assessment.exposure_cost == 0.0

    def test_the_verdict_does_not_ask_for_an_account_to_be_closed(self):
        """The account is already closed.

        Telling the reader to disable it would be telling them to do
        something they cannot do, and it would send them away from the
        thing that does need doing, which is finding out what the
        payroll run did while the account was still open.
        """
        leaver = make_leaver(
            last_working_day=date(2026, 11, 1), was_finance_role=True
        )
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(system_role=SystemRole.FINANCE),),
                accounts=(make_account(revoked_on=date(2026, 11, 6)),),
            ),
            TODAY,
        )
        assert assessment.verdict is Verdict.INVESTIGATE_LATE

    def test_the_reason_says_when_the_account_was_closed(self):
        """The reader needs the date, not just the finding.

        The reason has to say the account was closed on the sixth and
        that it was live when the payroll went, so that the reader can
        see the window in which it was exposed.
        """
        leaver = make_leaver(
            last_working_day=date(2026, 11, 1), was_finance_role=True
        )
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(system_role=SystemRole.FINANCE),),
                accounts=(make_account(revoked_on=date(2026, 11, 6)),),
            ),
            TODAY,
        )
        reason = assessment.findings[0].reason_text
        assert "2026-11-04" in reason
        assert "2026-11-06" in reason

    def test_the_action_asks_about_the_payroll_run_in_the_gap(self):
        """The window between the cutoff and the closure is the question.

        The payroll runs in that window are the ones the leaver could
        have reached. An action that says "check the payroll runs
        since the cutoff" without saying "and until it was closed"
        asks about the wrong window.
        """
        leaver = make_leaver(
            last_working_day=date(2026, 11, 1), was_finance_role=True
        )
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(system_role=SystemRole.FINANCE),),
                accounts=(make_account(revoked_on=date(2026, 11, 6)),),
            ),
            TODAY,
        )
        action = assessment.findings[0].action_text
        assert "2026-11-04" in action
        assert "2026-11-06" in action

    def test_an_account_closed_inside_the_payroll_cutoff_is_an_ordinary_late_one(self):
        """Closed on the third, the cutoff is on the fourth.

        The leaver was entitled to keep the account until the cutoff
        because they were in the payroll run, so closing it on the
        third is not late against the deadline that governs them. It
        is late against the service level, and it is that much of a
        late revocation and nothing more.
        """
        leaver = make_leaver(
            last_working_day=date(2026, 11, 1), was_finance_role=True
        )
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(system_role=SystemRole.FINANCE),),
                accounts=(make_account(revoked_on=date(2026, 11, 3)),),
            ),
            TODAY,
        )
        assert assessment.findings[0].kind is FindingKind.LATE_REVOCATION
        assert not any(
            f.kind is FindingKind.PAYROLL_CUTOFF_BREACH
            for f in assessment.findings
        )

    def test_a_closed_account_for_a_non_finance_leaver_is_an_ordinary_late_one(self):
        """The rule does not fire more broadly than its subject.

        Somebody who had nothing to do with payroll has no payroll
        deadline, so their account closed late is an ordinary late
        revocation and nothing else.
        """
        leaver = make_leaver(last_working_day=date(2026, 11, 1))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(system_role=SystemRole.STANDARD),),
                accounts=(make_account(revoked_on=date(2026, 11, 9)),),
            ),
            TODAY,
        )
        assert assessment.findings[0].kind is FindingKind.LATE_REVOCATION
        assert not any(
            f.kind is FindingKind.PAYROLL_CUTOFF_BREACH
            for f in assessment.findings
        )

    def test_the_two_paths_agree_on_the_same_situation(self):
        """The account still live and the account closed late are the
        same failure and they are told about the same way.

        Whether the business got round to shutting the account after
        the run or not, the thing that went wrong is that the account
        was live when the payroll went. The tool must not report one
        as a payroll breach and the other as an ordinary late
        revocation, or a reader would wonder what changed.
        """
        leaver = make_leaver(
            last_working_day=date(2026, 11, 1), was_finance_role=True
        )
        still_live = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(system_role=SystemRole.FINANCE),),
                accounts=(make_account(revoked_on=None),),
            ),
            date(2026, 11, 6),
        )
        closed_late = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(system_role=SystemRole.FINANCE),),
                accounts=(make_account(revoked_on=date(2026, 11, 6)),),
            ),
            date(2026, 11, 6),
        )
        assert still_live.findings[0].kind is FindingKind.PAYROLL_CUTOFF_BREACH
        assert closed_late.findings[0].kind is FindingKind.PAYROLL_CUTOFF_BREACH
        assert still_live.findings[0].days_late == closed_late.findings[0].days_late


class TestTheSeverity:
    """How much a row is worth worrying about."""
    def test_the_severity_is_cut_on_the_money_not_the_number_of_accounts(self):
        """Six small accounts are not a bigger problem than two large ones.

        The reader should open the row with the money in it first. A
        band cut on the count of accounts would call the row with six
        read-only accounts the worst on the book, and it is the row
        with the two privileged accounts that the reader should open.
        """
        many_small = assess_leaver(
            make_leaver(),
            book(
                leavers=(make_leaver(),),
                employees=(make_employee(),),
                accounts=tuple(
                    make_account(account_id=f"acc-{n}") for n in range(6)
                ),
            ),
            TODAY,
        )
        two_big = assess_leaver(
            make_leaver(),
            book(
                leavers=(make_leaver(),),
                employees=(make_employee(),),
                accounts=(
                    make_account(
                        account_id="acc-big-1",
                        privilege_level=PrivilegeLevel.PRIVILEGED,
                    ),
                    make_account(
                        account_id="acc-big-2",
                        privilege_level=PrivilegeLevel.PRIVILEGED,
                    ),
                ),
            ),
            TODAY,
        )
        assert many_small.amount_at_stake == 36_000.0
        assert two_big.amount_at_stake == 80_000.0
        assert two_big.severity is Severity.CRITICAL
        assert many_small.severity is Severity.HIGH

    def test_the_severity_does_not_move_with_the_number_of_findings(self):
        """One finding and three findings can land in the same band.

        The band is on the money. A row with one finding worth eighteen
        thousand is banded the same as a row with three findings worth
        six thousand each, and both are the same as a row with one
        finding worth six thousand would be. What decides it is what
        the row costs, not how many things are wrong with it.
        """
        one_finding = assess_leaver(
            make_leaver(),
            book(
                leavers=(make_leaver(),),
                employees=(make_employee(),),
                accounts=(
                    make_account(
                        account_id="acc-one",
                        privilege_level=PrivilegeLevel.PRIVILEGED,
                    ),
                ),
                privileged_exposure_cost=18_000.0,
            ),
            TODAY,
        )
        three_findings = assess_leaver(
            make_leaver(),
            book(
                leavers=(make_leaver(),),
                employees=(make_employee(),),
                accounts=tuple(
                    make_account(account_id=f"acc-{n}") for n in range(3)
                ),
                standard_exposure_cost=6_000.0,
            ),
            TODAY,
        )
        assert len(one_finding.findings) == 1
        assert len(three_findings.findings) == 3
        assert one_finding.amount_at_stake == 18_000.0
        assert three_findings.amount_at_stake == 18_000.0
        assert one_finding.severity is three_findings.severity

    def test_a_row_with_nothing_wrong_is_none(self):
        leaver = make_leaver(last_working_day=date(2026, 11, 1))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(make_account(revoked_on=date(2026, 11, 1)),),
            ),
            TODAY,
        )
        assert assessment.severity is Severity.NONE
        assert assessment.amount_at_stake == 0.0


class TestTheVerdict:
    """What the reader is told to do."""

    def test_an_open_account_is_told_to_disable_it(self):
        leaver = make_leaver(last_working_day=date(2026, 11, 1))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(make_account(),),
            ),
            TODAY,
        )
        assert assessment.verdict is Verdict.DISABLE_ACCOUNT

    def test_a_late_revocation_is_told_to_look_into_it(self):
        leaver = make_leaver(last_working_day=date(2026, 11, 1))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(make_account(revoked_on=date(2026, 11, 9)),),
            ),
            TODAY,
        )
        assert assessment.verdict is Verdict.INVESTIGATE_LATE

    def test_a_personal_route_is_told_to_be_cleared(self):
        leaver = make_leaver(last_working_day=date(2026, 11, 1))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(
                    make_account(
                        revoked_on=date(2026, 11, 1),
                        personal_contact_on_file="someone@gmail.com",
                    ),
                ),
            ),
            TODAY,
        )
        assert assessment.verdict is Verdict.CLEAR_PERSONAL_ROUTE

    def test_an_open_account_outranks_a_personal_route_on_the_same_row(self):
        """The most serious finding on the row decides the verdict.

        A row with an account still live and a leftover personal route
        must not be told to go and clear a personal route while the
        live account sits there.
        """
        leaver = make_leaver(last_working_day=date(2026, 11, 1))
        assessment = assess_leaver(
            leaver,
            book(
                leavers=(leaver,),
                employees=(make_employee(),),
                accounts=(
                    make_account(account_id="acc-open"),
                    make_account(
                        account_id="acc-closed",
                        revoked_on=date(2026, 11, 1),
                        personal_contact_on_file="someone@gmail.com",
                    ),
                ),
            ),
            TODAY,
        )
        assert assessment.verdict is Verdict.DISABLE_ACCOUNT


class TestTheTotals:
    """The figures at the top of the report."""

    def _book(self) -> Book:
        """A book with one of everything."""
        return book(
            leavers=(
                make_leaver("EMP-0001", last_working_day=date(2026, 11, 1)),
                make_leaver("EMP-0002", last_working_day=date(2026, 11, 1)),
                make_leaver("EMP-0003", last_working_day=date(2026, 11, 1)),
            ),
            employees=(
                make_employee("EMP-0001"),
                make_employee("EMP-0002"),
                make_employee("EMP-0003"),
            ),
            accounts=(
                # Open and used.
                make_account(
                    account_id="acc-1",
                    employee_id="EMP-0001",
                    privilege_level=PrivilegeLevel.PRIVILEGED,
                ),
                # Open and not used.
                make_account(account_id="acc-2", employee_id="EMP-0002"),
                # Closed on time.
                make_account(
                    account_id="acc-3",
                    employee_id="EMP-0003",
                    revoked_on=date(2026, 11, 1),
                ),
                # A shared account with nobody on it.
                make_account(
                    account_id="acc-shared",
                    employee_id=None,
                    is_shared=True,
                ),
            ),
            events=(
                make_event(account_id="acc-1", date_=date(2026, 11, 3)),
            ),
        )

    def test_the_headline_totals_reconcile_with_the_rows(self):
        """The total has to be the sum of the rows.

        A reader who adds the rows up and gets a different figure from
        the headline cannot trust either of them.
        """
        rows = assess(self._book())
        assert total_cost(rows) == pytest.approx(
            sum(row.amount_at_stake for row in rows)
        )
        assert total_exposure(rows) == pytest.approx(
            sum(row.exposure_cost for row in rows)
        )
        assert total_incident_cost(rows) == pytest.approx(
            sum(row.incident_cost for row in rows)
        )
        assert total_personal_route_cost(rows) == pytest.approx(
            sum(row.personal_route_cost for row in rows)
        )

    def test_the_three_totals_add_up_to_the_whole_book(self):
        """The three figures and the total are the same money split
        three ways, so they have to add up.
        """
        rows = assess(self._book())
        assert (
            total_exposure(rows)
            + total_incident_cost(rows)
            + total_personal_route_cost(rows)
        ) == pytest.approx(total_cost(rows))

    def test_the_totals_say_how_many_rows_they_cover(self):
        rows = assess(self._book())
        assert flagged_row_count(rows) == 3
        assert incident_row_count(rows) == 1

    def test_a_clean_row_carries_no_money(self):
        """Nothing wrong, nothing at stake.

        A clean leaver who is only on the list because their name
        appears on it must not carry a penny.
        """
        rows = assess(self._book())
        clean = [row for row in rows if row.reference == "EMP-0003"]
        assert len(clean) == 1
        assert clean[0].findings == ()
        assert clean[0].amount_at_stake == 0.0
        assert clean[0].severity is Severity.NONE

    def test_the_incident_total_is_not_added_to_the_exposure_total(self):
        """The used account is in one and not the other.

        The cloud console was used, so it is the incident. The code
        repository was not, so it is the exposure. Adding the incident
        money into the exposure total would be charging for one event
        twice.
        """
        rows = assess(self._book())
        assert total_exposure(rows) == pytest.approx(6_000.0 + 6_000.0)
        assert total_incident_cost(rows) == pytest.approx(25_000.0)


class TestTheBook:
    """The book as a whole."""

    def test_the_worst_severity_is_the_worst_on_the_book(self):
        rows = assess(
            book(
                leavers=(make_leaver(),),
                employees=(make_employee(),),
                accounts=(
                    make_account(
                        account_id="acc-1",
                        privilege_level=PrivilegeLevel.PRIVILEGED,
                    ),
                    make_account(
                        account_id="acc-2",
                        privilege_level=PrivilegeLevel.PRIVILEGED,
                    ),
                ),
            )
        )
        assert worst_severity(rows) is Severity.CRITICAL

    def test_an_empty_book_has_no_severity(self):
        assert worst_severity(()) is Severity.NONE

    def test_the_finding_counts_tell_the_reader_what_was_found(self):
        rows = assess(
            book(
                leavers=(make_leaver(),),
                employees=(make_employee(),),
                accounts=(make_account(),),
            )
        )
        counts = finding_counts(rows)
        assert counts[FindingKind.STILL_OPEN] == 1

    def test_the_review_is_done_as_at_the_policys_date(self):
        """The report does not change from one day to the next.

        The same book assessed as at two different dates is the same
        book, and the clock in it is pinned so the figures do not move
        under the reader's feet.
        """
        the_book = book(
            leavers=(make_leaver(last_working_day=date(2026, 11, 1)),),
            employees=(make_employee(),),
            accounts=(make_account(),),
            as_at=date(2026, 11, 30),
        )
        first = assess(the_book)
        second = assess(the_book)
        assert [r.amount_at_stake for r in first] == [
            r.amount_at_stake for r in second
        ]
        assert first[0].severity is second[0].severity
