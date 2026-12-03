#!/usr/bin/env python3
"""The demo.

The HR leaver list, the identity provider's access records, and the
report on them. The README quotes this output word for word.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from sso import (  # noqa: E402
    AccessEvent,
    AccessEventKind,
    Account,
    Book,
    DeviceType,
    Employee,
    Leaver,
    Policy,
    PrivilegeLevel,
    SystemRole,
    TerminationType,
    assess,
    render_report,
)


def build_book() -> Book:
    """The book the demo reports on."""
    policy = Policy(
        revocation_sla_hours=24,
        payroll_cutoff_hours=72,
        privileged_exposure_cost=40_000.0,
        standard_exposure_cost=6_000.0,
        incident_response_cost=25_000.0,
        personal_route_cost=1_500.0,
        critical_value=50_000.0,
        high_value=15_000.0,
        medium_value=5_000.0,
        as_at=date(2026, 11, 30),
    )

    employees = (
        # Clean. Everything was closed on the day they left.
        Employee(
            employee_id="EMP-1041",
            name="Nadia Oyelaran",
            role="Office manager",
            department="Operations",
            system_role=SystemRole.STANDARD,
        ),
        # A big privileged account, still open, and used.
        Employee(
            employee_id="EMP-1077",
            name="Tomas Beck",
            role="Platform engineer",
            department="Engineering",
            system_role=SystemRole.PRIVILEGED,
        ),
        # A finance leaver caught by the payroll cutoff.
        Employee(
            employee_id="EMP-1120",
            name="Priya Raman",
            role="Payroll analyst",
            department="Finance",
            system_role=SystemRole.FINANCE,
        ),
        # A contractor whose contract has run out.
        Employee(
            employee_id="EMP-1188",
            name="Alex Ferreira",
            role="Data contractor",
            department="Engineering",
            is_contractor=True,
            system_role=SystemRole.STANDARD,
        ),
        # Revoked late, and outside the service level.
        Employee(
            employee_id="EMP-1203",
            name="Sara Lindqvist",
            role="Customer support lead",
            department="Customer support",
            system_role=SystemRole.STANDARD,
        ),
        # Revoked inside the service level, and a personal email left on.
        Employee(
            employee_id="EMP-1256",
            name="Ben Achterberg",
            role="Sales engineer",
            department="Sales",
            system_role=SystemRole.STANDARD,
        ),
        # Small exposure, an ordinary late revocation.
        Employee(
            employee_id="EMP-1311",
            name="Yuki Tanaka",
            role="Coordinator",
            department="Marketing",
            system_role=SystemRole.STANDARD,
        ),
        # A permanent employee on the same timeline as the contractor,
            # so the two can be compared.
        Employee(
            employee_id="EMP-1340",
            name="Marcus Obi",
            role="Support analyst",
            department="Customer support",
            system_role=SystemRole.STANDARD,
        ),
        # The HR leaver list says this person was in finance, but the
        # employee record says they were not. The tool takes the
        # safer one.
        Employee(
            employee_id="EMP-1402",
            name="Rosa Delgado",
            role="Procurement officer",
            department="Operations",
            system_role=SystemRole.STANDARD,
        ),
        # The HR leaver list says this person held privileged access,
        # but the account record calls the account standard.
        Employee(
            employee_id="EMP-1455",
            name="Henrik Lund",
            role="Infrastructure lead",
            department="Engineering",
            system_role=SystemRole.PRIVILEGED,
        ),
        # A finance leaver whose payroll account was closed, but only
        # after the payroll run had gone.
        Employee(
            employee_id="EMP-1502",
            name="Owen Marsh",
            role="Financial controller",
            department="Finance",
            system_role=SystemRole.FINANCE,
        ),
    )

    leavers = (
        Leaver(
            employee_id="EMP-1041",
            last_working_day=date(2026, 11, 20),
            termination_type=TerminationType.RESIGNATION,
        ),
        Leaver(
            employee_id="EMP-1077",
            last_working_day=date(2026, 10, 28),
            termination_type=TerminationType.RESIGNATION,
            was_privileged=True,
        ),
        Leaver(
            employee_id="EMP-1120",
            last_working_day=date(2026, 11, 4),
            termination_type=TerminationType.REDUNDANCY,
            was_finance_role=True,
        ),
        Leaver(
            employee_id="EMP-1188",
            last_working_day=date(2026, 9, 30),
            termination_type=TerminationType.END_OF_CONTRACT,
        ),
        Leaver(
            employee_id="EMP-1203",
            last_working_day=date(2026, 11, 2),
            termination_type=TerminationType.RESIGNATION,
        ),
        Leaver(
            employee_id="EMP-1256",
            last_working_day=date(2026, 11, 21),
            termination_type=TerminationType.RESIGNATION,
        ),
        Leaver(
            employee_id="EMP-1311",
            last_working_day=date(2026, 11, 27),
            termination_type=TerminationType.RESIGNATION,
        ),
        Leaver(
            employee_id="EMP-1340",
            last_working_day=date(2026, 9, 30),
            termination_type=TerminationType.RESIGNATION,
        ),
        # The two records disagree about whether Rosa was in finance.
        # The leaver list says she was.
        Leaver(
            employee_id="EMP-1402",
            last_working_day=date(2026, 11, 10),
            termination_type=TerminationType.RESIGNATION,
            was_finance_role=True,
        ),
        # The two records disagree about how much Henrik could reach.
        Leaver(
            employee_id="EMP-1455",
            last_working_day=date(2026, 11, 18),
            termination_type=TerminationType.RESIGNATION,
            was_privileged=True,
        ),
        # Owen. The payroll cutoff was on the seventeenth and the
        # account was not closed until the nineteenth, so it was live
        # when the payroll went.
        Leaver(
            employee_id="EMP-1502",
            last_working_day=date(2026, 11, 14),
            termination_type=TerminationType.RESIGNATION,
            was_finance_role=True,
        ),
    )

    accounts = (
        # Nadia. Closed on her last working day. Nothing wrong.
        Account(
            account_id="acc-nadia-email",
            employee_id="EMP-1041",
            system="email",
            privilege_level=PrivilegeLevel.STANDARD,
            created_on=date(2023, 3, 6),
            revoked_on=date(2026, 11, 20),
            mfa_method="app",
            device_type=DeviceType.CORPORATE,
        ),
        Account(
            account_id="acc-nadia-intranet",
            employee_id="EMP-1041",
            system="intranet",
            privilege_level=PrivilegeLevel.STANDARD,
            created_on=date(2023, 3, 6),
            revoked_on=date(2026, 11, 20),
            mfa_method="app",
            device_type=DeviceType.CORPORATE,
        ),
        # Tomas. The cloud console, still live, and used the day after
        # he left.
        Account(
            account_id="acc-tomas-cloud",
            employee_id="EMP-1077",
            system="cloud console",
            privilege_level=PrivilegeLevel.PRIVILEGED,
            created_on=date(2021, 7, 19),
            revoked_on=None,
            mfa_method="app",
            device_type=DeviceType.CORPORATE,
        ),
        Account(
            account_id="acc-tomas-repo",
            employee_id="EMP-1077",
            system="code repository",
            privilege_level=PrivilegeLevel.PRIVILEGED,
            created_on=date(2021, 7, 19),
            revoked_on=None,
            mfa_method="app",
            device_type=DeviceType.CORPORATE,
        ),
        # Priya. The payroll system, still live past the payroll
        # cutoff.
        Account(
            account_id="acc-priya-payroll",
            employee_id="EMP-1120",
            system="payroll",
            privilege_level=PrivilegeLevel.FINANCE,
            created_on=date(2022, 11, 14),
            revoked_on=None,
            mfa_method="sms",
            device_type=DeviceType.CORPORATE,
        ),
        Account(
            account_id="acc-priya-email",
            employee_id="EMP-1120",
            system="email",
            privilege_level=PrivilegeLevel.STANDARD,
            created_on=date(2022, 11, 14),
            revoked_on=date(2026, 11, 6),
            mfa_method="sms",
            device_type=DeviceType.CORPORATE,
        ),
        # Alex the contractor. The repository access should have
        # lapsed at the end of the contract.
        Account(
            account_id="acc-alex-repo",
            employee_id="EMP-1188",
            system="code repository",
            privilege_level=PrivilegeLevel.STANDARD,
            created_on=date(2026, 4, 1),
            revoked_on=None,
            mfa_method="app",
            device_type=DeviceType.PERSONAL,
        ),
        # Sara. Closed six days late.
        Account(
            account_id="acc-sara-crm",
            employee_id="EMP-1203",
            system="customer database",
            privilege_level=PrivilegeLevel.PRIVILEGED,
            created_on=date(2020, 2, 3),
            revoked_on=date(2026, 11, 9),
            mfa_method="app",
            device_type=DeviceType.CORPORATE,
        ),
        # Ben. Closed on time, but his personal email is still on the
        # account.
        Account(
            account_id="acc-ben-vpn",
            employee_id="EMP-1256",
            system="remote access",
            privilege_level=PrivilegeLevel.STANDARD,
            created_on=date(2022, 6, 27),
            revoked_on=date(2026, 11, 21),
            mfa_method="email",
            device_type=DeviceType.PERSONAL,
            personal_contact_on_file="ben.achterberg@fastmail.com",
        ),
        # Yuki. Closed two days late, small account.
        Account(
            account_id="acc-yuki-marketing",
            employee_id="EMP-1311",
            system="marketing platform",
            privilege_level=PrivilegeLevel.STANDARD,
            created_on=date(2024, 5, 20),
            revoked_on=date(2026, 11, 29),
            mfa_method="app",
            device_type=DeviceType.CORPORATE,
        ),
        # Marcus. A permanent employee with exactly the same timeline
        # as Alex the contractor.
        Account(
            account_id="acc-marcus-support",
            employee_id="EMP-1340",
            system="customer database",
            privilege_level=PrivilegeLevel.STANDARD,
            created_on=date(2023, 9, 11),
            revoked_on=date(2026, 9, 30),
            mfa_method="app",
            device_type=DeviceType.CORPORATE,
        ),
        # Rosa. The email account was closed on the eleventh, a day
        # late, so the ordinary rule caught it. The payroll account is
        # still live and the leaver list says she was in finance, so
        # the payroll deadline applies even though her job record
        # says procurement.
        Account(
            account_id="acc-rosa-email",
            employee_id="EMP-1402",
            system="email",
            privilege_level=PrivilegeLevel.STANDARD,
            created_on=date(2021, 5, 17),
            revoked_on=date(2026, 11, 12),
            mfa_method="app",
            device_type=DeviceType.CORPORATE,
        ),
        Account(
            account_id="acc-rosa-payroll",
            employee_id="EMP-1402",
            system="payroll",
            privilege_level=PrivilegeLevel.STANDARD,
            created_on=date(2021, 5, 17),
            revoked_on=None,
            mfa_method="sms",
            device_type=DeviceType.CORPORATE,
        ),
        # Henrik. The account record says the account is standard, but
        # the leaver list says he held privileged access, so the
        # account is priced as if he could reach other people's data.
        Account(
            account_id="acc-henrik-infra",
            employee_id="EMP-1455",
            system="infrastructure console",
            privilege_level=PrivilegeLevel.STANDARD,
            created_on=date(2020, 10, 5),
            revoked_on=None,
            mfa_method="app",
            device_type=DeviceType.CORPORATE,
        ),
        # A shared account with nobody's name on it, still live.
        Account(
            account_id="svc-finance-inbox",
            employee_id=None,
            system="email",
            privilege_level=PrivilegeLevel.FINANCE,
            created_on=date(2019, 1, 8),
            revoked_on=None,
            mfa_method="app",
            device_type=DeviceType.CORPORATE,
            is_shared=True,
        ),
        # Owen. Closed on the nineteenth. The payroll cutoff was on the
        # seventeenth, so the account was live when the payroll ran.
        Account(
            account_id="acc-owen-payroll",
            employee_id="EMP-1502",
            system="payroll",
            privilege_level=PrivilegeLevel.FINANCE,
            created_on=date(2020, 8, 3),
            revoked_on=date(2026, 11, 19),
            mfa_method="sms",
            device_type=DeviceType.CORPORATE,
        ),
    )

    events = (
        # Tomas signed in the day after his last working day. That is
        # an incident, not only an exposure.
        AccessEvent(
            account_id="acc-tomas-cloud",
            date=date(2026, 10, 29),
            kind=AccessEventKind.LOGIN,
            severity_weight=1.0,
        ),
        # And exported the customer list from the same account two
        # weeks later.
        AccessEvent(
            account_id="acc-tomas-cloud",
            date=date(2026, 11, 12),
            kind=AccessEventKind.DATA_EXPORT,
            severity_weight=3.0,
        ),
        # An event on the last working day itself. This is the person
        # doing their job on their last day, and it is not a breach.
        AccessEvent(
            account_id="acc-alex-repo",
            date=date(2026, 9, 30),
            kind=AccessEventKind.LOGIN,
            severity_weight=1.0,
        ),
        # Sara logged in the day after she left. It is a late
        # revocation, and the account was used in the gap.
        AccessEvent(
            account_id="acc-sara-crm",
            date=date(2026, 11, 3),
            kind=AccessEventKind.LOGIN,
            severity_weight=1.0,
        ),
    )

    return Book(
        leavers=leavers,
        employees=employees,
        accounts=accounts,
        events=events,
        policy=policy,
    )


def main() -> int:
    """Print the report."""
    book = build_book()
    assessments = assess(book)
    print(render_report(assessments, book.policy))
    return 0


if __name__ == "__main__":
    sys.exit(main())
