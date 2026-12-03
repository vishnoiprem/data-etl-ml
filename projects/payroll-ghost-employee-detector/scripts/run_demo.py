#!/usr/bin/env python3
"""The demo.

One payroll run, the staff record behind it, and the report on them.
The README quotes this output word for word.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from pay import (  # noqa: E402
    BankAccount,
    Book,
    Employee,
    EmployeeStatus,
    Payment,
    PaymentType,
    PayrollRun,
    Policy,
    RoleBand,
    Timesheet,
    assess,
    render_report,
)


def build_book() -> Book:
    """The payroll run the demo reports on."""
    policy = Policy(
        critical_value=100_000.0,
        high_value=50_000.0,
        medium_value=10_000.0,
        hours_jump_threshold=40.0,
        as_at=date(2025, 12, 1),
    )

    run = PayrollRun(
        run_id="RUN-2025-11",
        period="2025-11",
        pay_date=date(2025, 11, 28),
    )

    employees = (
        # Clean. Employed, paid on time, into the right account, with
        # a timesheet behind the hours.
        Employee(
            employee_id="EMP-1001",
            name="Priya Raman",
            department="Operations",
            role="Operations Manager",
            band="B4",
            hire_date=date(2021, 3, 1),
            status=EmployeeStatus.ACTIVE,
            pay_schedule="monthly",
            annual_salary=78_000.0,
            account_last4="4417",
        ),
        # A leaver whose termination was never processed. She left in
        # February and the payroll has paid her every month since.
        Employee(
            employee_id="EMP-1042",
            name="Daniel Okafor",
            department="Warehouse",
            role="Warehouse Supervisor",
            band="B3",
            hire_date=date(2019, 6, 10),
            terminated_on=date(2025, 2, 14),
            status=EmployeeStatus.TERMINATED,
            pay_schedule="monthly",
            annual_salary=52_000.0,
            account_last4="8820",
        ),
        # A leaver with a legitimate final payment: the accrued
        # holiday and the last timesheet, marked final. This is money
        # the business owes her and must not be charged as a recovery.
        Employee(
            employee_id="EMP-1078",
            name="Mei Ling Chow",
            department="Finance",
            role="Financial Controller",
            band="B5",
            hire_date=date(2018, 1, 8),
            terminated_on=date(2025, 10, 31),
            status=EmployeeStatus.TERMINATED,
            pay_schedule="monthly",
            annual_salary=88_000.0,
            account_last4="2291",
        ),
        # Two employees paid into the same account in the same period.
        # One of the two employee records is not a real person, or the
        # same person is on the payroll twice.
        Employee(
            employee_id="EMP-1105",
            name="Samuel Adeyemi",
            department="Sales",
            role="Account Manager",
            band="B3",
            hire_date=date(2022, 9, 5),
            status=EmployeeStatus.ACTIVE,
            pay_schedule="monthly",
            annual_salary=60_000.0,
            account_last4="6634",
        ),
        Employee(
            employee_id="EMP-1106",
            name="Nadia Farouk",
            department="Sales",
            role="Account Manager",
            band="B3",
            hire_date=date(2023, 4, 17),
            status=EmployeeStatus.ACTIVE,
            pay_schedule="monthly",
            annual_salary=60_000.0,
            account_last4="6634",
        ),
        # A couple on a joint account. They are paid in different
        # periods, so this is not a duplicate, and the business already
        # knows the account is shared.
        Employee(
            employee_id="EMP-1150",
            name="Tomas Ferreira",
            department="Engineering",
            role="Systems Engineer",
            band="B4",
            hire_date=date(2020, 11, 2),
            status=EmployeeStatus.ACTIVE,
            pay_schedule="monthly",
            annual_salary=84_000.0,
            account_last4="5178",
        ),
        Employee(
            employee_id="EMP-1151",
            name="Ana Ferreira",
            department="Engineering",
            role="Data Engineer",
            band="B4",
            hire_date=date(2021, 5, 24),
            status=EmployeeStatus.ACTIVE,
            pay_schedule="monthly",
            annual_salary=82_000.0,
            account_last4="5178",
        ),
        # On a long-running leave. Still employed, still paid, and
        # entirely normal.
        Employee(
            employee_id="EMP-1188",
            name="Lars Bergqvist",
            department="Engineering",
            role="Platform Engineer",
            band="B4",
            hire_date=date(2019, 2, 11),
            status=EmployeeStatus.ON_LEAVE,
            pay_schedule="monthly",
            annual_salary=86_000.0,
            account_last4="7702",
        ),
        # Hourly, and no timesheet on file for the period.
        Employee(
            employee_id="EMP-1211",
            name="Grace Mwangi",
            department="Warehouse",
            role="Warehouse Operative",
            band="W2",
            hire_date=date(2024, 7, 1),
            status=EmployeeStatus.ACTIVE,
            pay_schedule="fortnightly",
            annual_salary=34_000.0,
            account_last4="3309",
        ),
        # Paid above the band for the role. The work was done, so the
        # money is not recoverable; it is a query about pay policy.
        Employee(
            employee_id="EMP-1240",
            name="Julian Ashworth",
            department="Engineering",
            role="Principal Engineer",
            band="B6",
            hire_date=date(2017, 8, 14),
            status=EmployeeStatus.ACTIVE,
            pay_schedule="monthly",
            annual_salary=160_000.0,
            account_last4="9046",
        ),
        # Small. A part-timer, nothing wrong.
        Employee(
            employee_id="EMP-1290",
            name="Bao Tran",
            department="Canteen",
            role="Canteen Assistant",
            band="W1",
            hire_date=date(2025, 3, 3),
            status=EmployeeStatus.ACTIVE,
            pay_schedule="monthly",
            annual_salary=11_000.0,
            account_last4="1553",
        ),
        # Paid into an account that is not on the staff record.
        Employee(
            employee_id="EMP-1317",
            name="Robert Kaminski",
            department="Sales",
            role="Sales Manager",
            band="B4",
            hire_date=date(2021, 10, 18),
            status=EmployeeStatus.ACTIVE,
            pay_schedule="monthly",
            annual_salary=72_000.0,
            account_last4="2210",
        ),
        # A mother and daughter who share an account the business
        # already knows about. Both paid in the same period, so only
        # what the business knows about the account saves this.
        Employee(
            employee_id="EMP-1345",
            name="Ingrid Halvorsen",
            department="Finance",
            role="Payroll Officer",
            band="B3",
            hire_date=date(2022, 2, 14),
            status=EmployeeStatus.ACTIVE,
            pay_schedule="monthly",
            annual_salary=48_000.0,
            account_last4="9945",
        ),
        Employee(
            employee_id="EMP-1346",
            name="Solveig Halvorsen",
            department="Customer Support",
            role="Support Advisor",
            band="W3",
            hire_date=date(2024, 6, 3),
            status=EmployeeStatus.ACTIVE,
            pay_schedule="monthly",
            annual_salary=36_000.0,
            account_last4="9945",
        ),
    )

    payments = (
        Payment(
            run_id=run.run_id,
            period=run.period,
            employee_id="EMP-1001",
            gross_amount=6_500.0,
            net_amount=4_940.0,
            account_last4="4417",
        ),
        # The ghost. Nine months of pay after she left.
        Payment(
            run_id=run.run_id,
            period=run.period,
            employee_id="EMP-1042",
            gross_amount=4_333.33,
            net_amount=3_293.33,
            account_last4="8820",
        ),
        # The legitimate final payment.
        Payment(
            run_id=run.run_id,
            period=run.period,
            employee_id="EMP-1078",
            gross_amount=9_416.67,
            net_amount=7_156.67,
            account_last4="2291",
            is_final_payment=True,
        ),
        # The duplicate, both in this period.
        Payment(
            run_id=run.run_id,
            period=run.period,
            employee_id="EMP-1105",
            gross_amount=5_000.0,
            net_amount=3_800.0,
            account_last4="6634",
        ),
        Payment(
            run_id=run.run_id,
            period=run.period,
            employee_id="EMP-1106",
            gross_amount=5_000.0,
            net_amount=3_800.0,
            account_last4="6634",
        ),
        # The couple on a joint account. The same account, but Tomas
        # was paid in October and Ana in November, so this is not a
        # duplicate -- they are two ordinary payments.
        Payment(
            run_id=run.run_id,
            period="2025-10",
            employee_id="EMP-1150",
            gross_amount=7_000.0,
            net_amount=5_320.0,
            account_last4="5178",
        ),
        Payment(
            run_id=run.run_id,
            period=run.period,
            employee_id="EMP-1151",
            gross_amount=6_833.33,
            net_amount=5_193.33,
            account_last4="5178",
        ),
        # On leave, and still paid. Entirely normal.
        Payment(
            run_id=run.run_id,
            period=run.period,
            employee_id="EMP-1188",
            gross_amount=7_166.67,
            net_amount=5_446.67,
            account_last4="7702",
        ),
        # Hourly, no timesheet.
        Payment(
            run_id=run.run_id,
            period=run.period,
            employee_id="EMP-1211",
            gross_amount=1_200.0,
            net_amount=1_044.0,
            account_last4="3309",
            has_timesheet=False,
            hours_paid=80.0,
            type=PaymentType.HOURLY,
        ),
        # Above the band.
        Payment(
            run_id=run.run_id,
            period=run.period,
            employee_id="EMP-1240",
            gross_amount=13_333.33,
            net_amount=9_066.66,
            account_last4="9046",
        ),
        # Small, and clean.
        Payment(
            run_id=run.run_id,
            period=run.period,
            employee_id="EMP-1290",
            gross_amount=916.67,
            net_amount=800.00,
            account_last4="1553",
        ),
        # Into the wrong account.
        Payment(
            run_id=run.run_id,
            period=run.period,
            employee_id="EMP-1317",
            gross_amount=6_000.0,
            net_amount=4_560.0,
            account_last4="7781",
        ),
        # An expense reimbursement into a shared account. Money the
        # business owes back, not earnings, so it is not a duplicate
        # even though two employees paid it into one account.
        Payment(
            run_id=run.run_id,
            period=run.period,
            employee_id="EMP-1150",
            gross_amount=320.0,
            net_amount=320.0,
            account_last4="5178",
            type=PaymentType.EXPENSE,
        ),
        # The mother and daughter, both paid into the known-shared
        # account in the same period.
        Payment(
            run_id=run.run_id,
            period=run.period,
            employee_id="EMP-1345",
            gross_amount=4_000.0,
            net_amount=3_040.0,
            account_last4="9945",
        ),
        Payment(
            run_id=run.run_id,
            period=run.period,
            employee_id="EMP-1346",
            gross_amount=3_000.0,
            net_amount=2_280.0,
            account_last4="9945",
        ),
    )

    accounts = (
        BankAccount(
            account_last4="6634",
            holder_name="S. Adeyemi",
        ),
        # The joint account. The business has seen it on two employee
        # records, but nobody has confirmed it is shared, so the tool
        # has to work out for itself that the two payments are in
        # different periods and are not a duplicate.
        BankAccount(
            account_last4="5178",
            holder_name="T. Ferreira and A. Ferreira",
            seen_on_employee_ids=("EMP-1150", "EMP-1151"),
        ),
        # The mother's account. The business knows this one is shared,
        # so it is not worth asking about.
        BankAccount(
            account_last4="9945",
            holder_name="I. Halvorsen",
            shared_account=True,
            seen_on_employee_ids=("EMP-1345", "EMP-1346"),
        ),
    )

    timesheets = (
        Timesheet(employee_id="EMP-1210", period="2025-11", hours_worked=80.0),
        Timesheet(employee_id="EMP-1001", period="2025-11", hours_worked=160.0),
    )

    role_bands = (
        RoleBand(role="Operations Manager", min_annual=60_000.0, max_annual=90_000.0),
        RoleBand(role="Warehouse Supervisor", min_annual=45_000.0, max_annual=60_000.0),
        RoleBand(role="Financial Controller", min_annual=75_000.0, max_annual=100_000.0),
        RoleBand(role="Account Manager", min_annual=45_000.0, max_annual=70_000.0),
        RoleBand(role="Systems Engineer", min_annual=70_000.0, max_annual=95_000.0),
        RoleBand(role="Data Engineer", min_annual=70_000.0, max_annual=95_000.0),
        RoleBand(role="Platform Engineer", min_annual=70_000.0, max_annual=95_000.0),
        RoleBand(role="Principal Engineer", min_annual=110_000.0, max_annual=140_000.0),
        RoleBand(role="Sales Manager", min_annual=60_000.0, max_annual=85_000.0),
    )

    return Book(
        run=run,
        payments=payments,
        employees=employees,
        accounts=accounts,
        timesheets=timesheets,
        role_bands=role_bands,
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
