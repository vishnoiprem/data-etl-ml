"""Tests for the arithmetic.

The payment maths, the income crediting and the ratio ceilings.
"""

from __future__ import annotations

import pytest

from loan_affordability import (
    Application,
    Debt,
    EmploymentType,
    Expense,
    Income,
    IncomeStability,
    Policy,
    ProductType,
    credited_income,
    credit_card_payments,
    debt_to_income,
    disposable_income,
    essential_expenses,
    loan_to_income,
    maximum_affordable_amount,
    monthly_payment,
    product_max_term,
    repayment_to_income,
    savings_in_months,
    stressed_payment,
    total_credited_income,
    total_debt_to_income,
    total_debt_service,
    total_interest,
    unsecured_or_secured,
)


def salary(
    net: float = 3_000,
    stability: IncomeStability = IncomeStability.STABLE,
    years: float = 5.0,
    employment: EmploymentType = EmploymentType.SALARIED,
    bonus: bool = False,
) -> Income:
    return Income(
        source="Payroll",
        monthly_gross=net,
        monthly_net=net,
        employment=employment,
        stability=stability,
        years_in_role=years,
        is_variable_bonus=bonus,
    )


def app(
    incomes: tuple[Income, ...] | None = None,
    debts: tuple[Debt, ...] = (),
    expenses: tuple[Expense, ...] = (),
    **kwargs,
) -> Application:
    defaults = {
        "applicant_id": "T-1",
        "incomes": incomes or (salary(),),
        "debts": debts,
        "expenses": expenses,
        "product": ProductType.PERSONAL,
        "requested_amount": 10_000,
        "term_months": 60,
        "annual_rate": 0.08,
    }
    defaults.update(kwargs)
    return Application(**defaults)


# --- The payment -------------------------------------------------------


class TestMonthlyPayment:
    def test_a_zero_interest_loan_is_principal_over_term(self):
        assert monthly_payment(12_000, 0.0, 24) == 500.0

    def test_no_principal_is_no_payment(self):
        assert monthly_payment(0, 0.08, 60) == 0.0

    def test_a_zero_term_is_rejected(self):
        with pytest.raises(ValueError, match="term must be positive"):
            monthly_payment(10_000, 0.08, 0)

    def test_a_negative_term_is_rejected(self):
        with pytest.raises(ValueError, match="term must be positive"):
            monthly_payment(10_000, 0.08, -12)

    def test_the_standard_annuity_matches_a_worked_example(self):
        # 10,000 at 8% over 60 months is 202.76 a month. Amortising
        # that payment brings the balance to exactly zero.
        assert monthly_payment(10_000, 0.08, 60) == pytest.approx(202.76, abs=0.01)

    def test_a_higher_rate_costs_more(self):
        low = monthly_payment(10_000, 0.05, 60)
        high = monthly_payment(10_000, 0.12, 60)
        assert high > low

    def test_a_longer_term_costs_less_each_month(self):
        short = monthly_payment(10_000, 0.08, 24)
        long = monthly_payment(10_000, 0.08, 120)
        assert long < short

    def test_the_payment_is_a_third_of_the_principal_at_the_end(self):
        # A 30 year mortgage at 5% costs about 0.537% of the
        # principal a month, so 360 payments is about 1.93x.
        payment = monthly_payment(100_000, 0.05, 360)
        assert payment * 360 == pytest.approx(193_000, rel=0.02)


class TestTotalInterest:
    def test_interest_is_the_difference_between_paid_and_borrowed(self):
        interest = total_interest(10_000, 0.08, 60)
        assert interest == pytest.approx(2_165.84, abs=0.05)

    def test_a_zero_interest_loan_costs_nothing(self):
        assert total_interest(12_000, 0.0, 24) == pytest.approx(0.0)


class TestStressedPayment:
    def test_stressing_the_rate_raises_the_payment(self):
        normal = monthly_payment(10_000, 0.08, 60)
        stressed = stressed_payment(10_000, 0.08, 60, 200)
        assert stressed > normal

    def test_the_stress_is_the_number_of_basis_points(self):
        # 200bps is two percentage points.
        expected = monthly_payment(10_000, 0.10, 60)
        assert stressed_payment(10_000, 0.08, 60, 200) == pytest.approx(expected)

    def test_no_stress_leaves_the_payment_unchanged(self):
        assert stressed_payment(10_000, 0.08, 60, 0) == pytest.approx(
            monthly_payment(10_000, 0.08, 60)
        )


# --- Credited income ----------------------------------------------------


class TestCreditedIncome:
    def test_a_stable_salary_is_counted_at_ninety_five_percent(self):
        income = salary(net=4_000, stability=IncomeStability.STABLE)
        assert credited_income(income, Policy()) == pytest.approx(3_800)

    def test_a_very_stable_salary_is_counted_in_full(self):
        income = salary(net=4_000, stability=IncomeStability.VERY_STABLE)
        assert credited_income(income, Policy()) == pytest.approx(4_000)

    def test_a_volatile_income_is_counted_at_half(self):
        income = salary(net=4_000, stability=IncomeStability.VOLATILE, years=5)
        assert credited_income(income, Policy()) == pytest.approx(2_000)

    def test_a_variable_income_is_counted_at_three_quarters(self):
        income = salary(net=4_000, stability=IncomeStability.VARIABLE, years=5)
        assert credited_income(income, Policy()) == pytest.approx(3_000)

    def test_a_bonus_is_never_counted_at_more_than_half(self):
        income = salary(net=4_000, stability=IncomeStability.VERY_STABLE, years=5, bonus=True)
        assert credited_income(income, Policy()) == pytest.approx(2_000)

    def test_a_bonus_in_a_new_role_is_counted_at_a_quarter(self):
        income = salary(net=4_000, years=1.0, bonus=True)
        assert credited_income(income, Policy()) == pytest.approx(1_000)

    def test_a_bonus_after_three_years_is_counted_at_half(self):
        income = salary(net=4_000, years=3.5, bonus=True)
        assert credited_income(income, Policy()) == pytest.approx(2_000)

    def test_a_variable_income_with_no_track_record_is_not_counted(self):
        # Six months is the threshold, so five months counts nothing.
        income = salary(net=4_000, stability=IncomeStability.VARIABLE, years=5 / 12)
        assert credited_income(income, Policy()) == 0.0

    def test_a_variable_income_with_six_months_is_counted(self):
        # Six months of service is enough to have a track record.
        income = salary(net=4_000, stability=IncomeStability.VARIABLE, years=0.5)
        assert credited_income(income, Policy()) == pytest.approx(3_000)

    def test_a_volatile_income_with_eighteen_months_is_counted(self):
        # This is the case the unit bug got wrong. Eighteen months is
        # more than six months, so the income is credited. The old
        # code compared `years_in_role < 6`, which read the 1.5 as six
        # *years* and credited nothing.
        income = salary(net=4_200, stability=IncomeStability.VOLATILE, years=1.5)
        assert credited_income(income, Policy()) == pytest.approx(2_100)

    def test_a_stable_salary_is_counted_however_new_the_role_is(self):
        # The track record rule only applies to variable income.
        income = salary(net=4_000, stability=IncomeStability.STABLE, years=0.25)
        assert credited_income(income, Policy()) == pytest.approx(3_800)


class TestTotalCreditedIncome:
    def test_streams_are_added_together(self):
        application = app(
            incomes=(
                salary(net=4_000, stability=IncomeStability.VERY_STABLE),
                salary(net=2_000, stability=IncomeStability.VOLATILE, years=5),
            )
        )
        assert total_credited_income(application, Policy()) == pytest.approx(5_000)

    def test_an_application_with_no_credited_income_is_zero(self):
        application = app(
            incomes=(salary(net=4_000, stability=IncomeStability.VARIABLE, years=0.1),)
        )
        assert total_credited_income(application, Policy()) == 0.0


# --- Debt service and expenses -----------------------------------------


class TestDebtService:
    def test_debt_service_is_the_sum_of_the_payments(self):
        application = app(
            debts=(
                Debt("Car", 300, 8_000),
                Debt("Card", 150, 3_000, is_credit_card=True),
            )
        )
        assert total_debt_service(application) == 450

    def test_the_debts_field_is_the_one_that_is_read(self):
        # This reads `application.debts`. The wrong attribute name
        # broke every ratio at once.
        application = app(debts=(Debt("Loan", 200, 4_000),))
        assert total_debt_service(application) == 200


class TestCreditCardPayments:
    def test_only_the_cards_are_counted(self):
        application = app(
            debts=(
                Debt("Car", 300, 8_000),
                Debt("Card", 150, 3_000, is_credit_card=True),
            )
        )
        assert credit_card_payments(application) == 150

    def test_no_cards_is_zero(self):
        application = app(debts=(Debt("Car", 300, 8_000),))
        assert credit_card_payments(application) == 0.0


class TestEssentialExpenses:
    def test_only_essential_expenses_count(self):
        application = app(
            expenses=(
                Expense("Rent", 900, is_essential=True),
                Expense("Streaming", 45, is_essential=False),
            )
        )
        assert essential_expenses(application) == 900

    def test_discretionary_expenses_are_left_out_of_disposable_income(self):
        application = app(
            expenses=(
                Expense("Rent", 900, is_essential=True),
                Expense("Streaming", 45, is_essential=False),
            ),
            monthly_rent_or_mortgage=0,
        )
        credited = total_credited_income(application, Policy())
        assert disposable_income(application, Policy()) == pytest.approx(credited - 900)


# --- The ratios ---------------------------------------------------------


class TestRatios:
    def test_debt_to_income_is_the_existing_repayments(self):
        application = app(
            debts=(Debt("Car", 300, 8_000),),
            incomes=(salary(net=3_000, stability=IncomeStability.VERY_STABLE),),
        )
        # 300 / 3000
        assert debt_to_income(application, Policy()) == pytest.approx(0.10)

    def test_total_debt_to_income_includes_the_new_payment(self):
        application = app(
            debts=(Debt("Car", 300, 8_000),),
            incomes=(salary(net=3_000, stability=IncomeStability.VERY_STABLE),),
        )
        payment = monthly_payment(10_000, 0.08, 60)
        assert total_debt_to_income(application, Policy()) == pytest.approx(
            (300 + payment) / 3_000
        )

    def test_loan_to_income_is_against_annual_income(self):
        application = app(
            incomes=(salary(net=3_000, stability=IncomeStability.VERY_STABLE),),
            requested_amount=10_000,
        )
        assert loan_to_income(application, Policy()) == pytest.approx(10_000 / 36_000)

    def test_repayment_to_income_is_the_new_payment(self):
        application = app(
            incomes=(salary(net=3_000, stability=IncomeStability.VERY_STABLE),),
            requested_amount=10_000,
        )
        assert repayment_to_income(application, Policy()) == pytest.approx(
            monthly_payment(10_000, 0.08, 60) / 3_000
        )

    def test_no_credited_income_gives_a_ratio_far_above_any_ceiling(self):
        # The old sentinel was 1.0, which is exactly 100% and sat
        # comfortably inside a 36% ceiling. An application with no
        # credited income has to fail every ratio, loudly.
        application = app(
            incomes=(salary(net=3_000, stability=IncomeStability.VARIABLE, years=0.1),),
        )
        assert total_debt_to_income(application, Policy()) > 10.0
        assert debt_to_income(application, Policy()) > 10.0
        assert loan_to_income(application, Policy()) > 10.0
        assert repayment_to_income(application, Policy()) > 10.0


class TestSavingsInMonths:
    def test_savings_are_measured_against_the_essentials(self):
        application = app(
            expenses=(Expense("Rent", 1_000, is_essential=True),),
            monthly_rent_or_mortgage=0,
            savings=3_000,
        )
        assert savings_in_months(application, Policy()) == pytest.approx(3.0)

    def test_rent_counts_towards_the_essentials(self):
        application = app(
            expenses=(),
            monthly_rent_or_mortgage=1_000,
            savings=3_000,
        )
        assert savings_in_months(application, Policy()) == pytest.approx(3.0)

    def test_no_costs_means_the_savings_cover_every_month(self):
        application = app(expenses=(), monthly_rent_or_mortgage=0, savings=1_000)
        assert savings_in_months(application, Policy()) == float("inf")


# --- The maximum affordable amount --------------------------------------


class TestMaximumAffordableAmount:
    def test_no_disposable_income_means_nothing_is_affordable(self):
        application = app(
            debts=(Debt("Car", 2_000, 20_000),),
            incomes=(salary(net=2_000, stability=IncomeStability.VERY_STABLE),),
        )
        assert maximum_affordable_amount(application, Policy()) == 0.0

    def test_the_dti_ceiling_can_bind_before_the_disposable_income(self):
        # The disposable income is large, but the existing mortgage
        # eats most of the DTI headroom, so the ceiling binds.
        application = app(
            debts=(Debt("Mortgage", 2_400, 250_000, is_secured=True),),
            incomes=(salary(net=4_000, stability=IncomeStability.VERY_STABLE),),
            requested_amount=50_000,
            term_months=120,
            annual_rate=0.05,
            monthly_rent_or_mortgage=0,
        )
        policy = Policy()
        affordable = maximum_affordable_amount(application, policy)
        # 36% of 4000 is 1440; less 2400 existing is negative, so the
        # DTI headroom is gone entirely.
        assert affordable == 0.0

    def test_a_mortgage_is_capped_against_the_property_not_the_income(self):
        # The income ceiling would cap this at 0.8 * 60,000 = 48,000.
        # A mortgage is measured against the property, so the cap is
        # 95% of the value.
        application = app(
            incomes=(salary(net=5_000, stability=IncomeStability.VERY_STABLE),),
            product=ProductType.MORTGAGE,
            requested_amount=200_000,
            term_months=240,
            annual_rate=0.04,
            property_value=300_000,
            monthly_rent_or_mortgage=0,
        )
        affordable = maximum_affordable_amount(application, Policy())
        # The property allows 285,000. The DTI ceiling allows more
        # than that, so the property is what binds.
        assert affordable == pytest.approx(285_000, rel=0.01)

    def test_the_income_multiple_caps_the_principal(self):
        application = app(
            incomes=(salary(net=1_000, stability=IncomeStability.VERY_STABLE),),
            requested_amount=100_000,
            term_months=12,
            annual_rate=0.01,
            monthly_rent_or_mortgage=0,
        )
        affordable = maximum_affordable_amount(application, Policy())
        # 8 times 12,000 of credited annual income.
        assert affordable <= 96_000


# --- Products -----------------------------------------------------------


class TestProducts:
    def test_a_mortgage_is_secured(self):
        application = app(product=ProductType.MORTGAGE)
        assert unsecured_or_secured(application) == "secured"

    def test_an_auto_loan_is_secured(self):
        application = app(product=ProductType.AUTO)
        assert unsecured_or_secured(application) == "secured"

    def test_a_business_loan_is_secured(self):
        application = app(product=ProductType.BUSINESS)
        assert unsecured_or_secured(application) == "secured"

    def test_a_personal_loan_is_unsecured(self):
        application = app(product=ProductType.PERSONAL)
        assert unsecured_or_secured(application) == "unsecured"

    def test_a_bridge_loan_is_unsecured(self):
        application = app(product=ProductType.BRIDGE)
        assert unsecured_or_secured(application) == "unsecured"

    def test_the_longest_terms(self):
        assert product_max_term(ProductType.MORTGAGE) == 300
        assert product_max_term(ProductType.PERSONAL) == 120
        assert product_max_term(ProductType.AUTO) == 96
        assert product_max_term(ProductType.BUSINESS) == 84
        assert product_max_term(ProductType.BRIDGE) == 24
