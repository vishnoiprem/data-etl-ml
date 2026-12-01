"""Run the loan affordability assessment over a few applicants.

Each scenario is a different kind of borrower, so the report shows the
range: a straightforward approval, a borderline referral, and two
declines -- one with several reasons and one with a single one.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from loan_affordability import (  # noqa: E402
    Application,
    Debt,
    EmploymentType,
    Expense,
    Income,
    IncomeStability,
    Policy,
    ProductType,
    assess,
    render,
    render_summary,
)


def scandi_pensioner() -> Application:
    """A retired couple on a pension, wanting a small home improvement loan."""
    return Application(
        applicant_id="APP-001",
        incomes=(
            Income(
                source="Pension",
                monthly_gross=2400,
                monthly_net=2400,
                employment=EmploymentType.RETIRED,
                stability=IncomeStability.VERY_STABLE,
                years_in_role=12,
            ),
        ),
        debts=(),
        expenses=(
            Expense("Council tax", 145, is_essential=True),
            Expense("Utilities", 180, is_essential=True),
            Expense("Insurance", 60, is_essential=True),
            Expense("Gardening supplies", 25, is_essential=False),
        ),
        monthly_rent_or_mortgage=0,
        savings=9_500,
        dependents=0,
        age=71,
        product=ProductType.PERSONAL,
        requested_amount=12_000,
        term_months=48,
        annual_rate=0.099,
    )


def contractor_app() -> Application:
    """A commission-only contractor with a car loan and cards."""
    return Application(
        applicant_id="APP-002",
        incomes=(
            Income(
                source="Agency contract",
                monthly_gross=6500,
                monthly_net=4200,
                employment=EmploymentType.CONTRACTOR,
                stability=IncomeStability.VOLATILE,
                years_in_role=1.5,
            ),
            Income(
                source="Side work",
                monthly_gross=900,
                monthly_net=750,
                employment=EmploymentType.SELF_EMPLOYED,
                stability=IncomeStability.VARIABLE,
                years_in_role=0.5,
                is_variable_bonus=True,
            ),
        ),
        debts=(
            Debt("Car finance", 420, 9_800, rate=0.089, months_remaining=26),
            Debt("Credit card", 310, 5_400, rate=0.221, months_remaining=14, is_credit_card=True),
            Debt("Student loan", 180, 6_200, rate=0.045, months_remaining=44),
        ),
        expenses=(
            Expense("Childcare", 620, is_essential=True),
            Expense("Utilities", 210, is_essential=True),
            Expense("Subscriptions", 45, is_essential=False),
        ),
        monthly_rent_or_mortgage=1_150,
        savings=1_800,
        dependents=2,
        age=34,
        product=ProductType.PERSONAL,
        requested_amount=20_000,
        term_months=60,
        annual_rate=0.149,
    )


def salaried_mortgage() -> Application:
    """A salaried applicant buying a flat, with an existing mortgage."""
    return Application(
        applicant_id="APP-003",
        incomes=(
            Income(
                source="Engineering payroll",
                monthly_gross=5_200,
                monthly_net=3_650,
                employment=EmploymentType.SALARIED,
                stability=IncomeStability.VERY_STABLE,
                years_in_role=6,
            ),
            Income(
                source="Partner payroll",
                monthly_gross=3_800,
                monthly_net=2_900,
                employment=EmploymentType.SALARIED,
                stability=IncomeStability.STABLE,
                years_in_role=3,
            ),
        ),
        debts=(
            Debt(
                "Existing mortgage",
                1_640,
                214_000,
                rate=0.041,
                months_remaining=212,
                is_secured=True,
            ),
        ),
        expenses=(
            Expense("Council tax", 180, is_essential=True),
            Expense("Utilities", 150, is_essential=True),
            Expense("Contents insurance", 22, is_essential=True),
        ),
        monthly_rent_or_mortgage=0,
        savings=34_000,
        dependents=1,
        age=41,
        product=ProductType.MORTGAGE,
        requested_amount=320_000,
        term_months=240,
        annual_rate=0.043,
        property_value=395_000,
    )


def first_time_buyer() -> Application:
    """A first-time buyer with two salaries who clears every bar.

    No student loan, a comfortable loan-to-value, and enough income
    that the repayments still work if the rate rises.
    """
    return Application(
        applicant_id="APP-005",
        incomes=(
            Income(
                source="Teaching payroll",
                monthly_gross=4_100,
                monthly_net=3_150,
                employment=EmploymentType.SALARIED,
                stability=IncomeStability.VERY_STABLE,
                years_in_role=7,
            ),
            Income(
                source="Partner payroll",
                monthly_gross=2_600,
                monthly_net=2_050,
                employment=EmploymentType.SALARIED,
                stability=IncomeStability.STABLE,
                years_in_role=4,
            ),
        ),
        debts=(),
        expenses=(
            Expense("Council tax", 165, is_essential=True),
            Expense("Utilities", 140, is_essential=True),
            Expense("Buildings and contents insurance", 28, is_essential=True),
        ),
        monthly_rent_or_mortgage=0,
        savings=41_500,
        dependents=0,
        age=33,
        product=ProductType.MORTGAGE,
        requested_amount=250_000,
        term_months=240,
        annual_rate=0.041,
        property_value=295_000,
    )


def just_above_the_line() -> Application:
    """A salaried applicant who lands just over the DTI referral line.

    Everything passes, but the debt service is high enough that it goes
    to a credit officer rather than straight through.
    """
    return Application(
        applicant_id="APP-004",
        incomes=(
            Income(
                source="Sales payroll",
                monthly_gross=3_400,
                monthly_net=2_500,
                employment=EmploymentType.SALARIED,
                stability=IncomeStability.STABLE,
                years_in_role=2,
            ),
        ),
        debts=(
            Debt("Car finance", 240, 11_200, rate=0.074, months_remaining=38),
            Debt("Credit card", 120, 2_100, rate=0.199, months_remaining=11, is_credit_card=True),
        ),
        expenses=(
            Expense("Utilities", 165, is_essential=True),
            Expense("Insurance", 75, is_essential=True),
        ),
        monthly_rent_or_mortgage=975,
        savings=3_200,
        dependents=0,
        age=29,
        product=ProductType.PERSONAL,
        requested_amount=15_000,
        term_months=48,
        annual_rate=0.129,
    )


def main() -> None:
    policy = Policy()
    applications = [
        scandi_pensioner(),
        contractor_app(),
        salaried_mortgage(),
        first_time_buyer(),
        just_above_the_line(),
    ]

    for application in applications:
        result = assess(application, policy)
        print(render(result, application, policy))
        print()

    print("=" * 74)
    print("  SUMMARY")
    print("=" * 74)
    for application in applications:
        result = assess(application, policy)
        print(f"  {application.applicant_id}  {render_summary(result)}")
    print("=" * 74)


if __name__ == "__main__":
    main()
