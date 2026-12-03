"""Tests for the data model and the report.

The model validates the inputs at the boundary. The report has to be
readable, because it is the deliverable.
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
    Verdict,
    assess,
    render,
    render_assessment,
    render_summary,
)


def salary(net: float = 3_000) -> Income:
    return Income(
        source="Payroll",
        monthly_gross=net,
        monthly_net=net,
        employment=EmploymentType.SALARIED,
        stability=IncomeStability.VERY_STABLE,
        years_in_role=5,
    )


def app(**kwargs) -> Application:
    defaults = {
        "applicant_id": "T-1",
        "incomes": (salary(),),
        "expenses": (Expense("Rent", 800, is_essential=True),),
        "savings": 5_000,
        "product": ProductType.PERSONAL,
        "requested_amount": 10_000,
        "term_months": 60,
        "annual_rate": 0.08,
    }
    defaults.update(kwargs)
    return Application(**defaults)


# --- The model ----------------------------------------------------------


class TestIncomeValidation:
    def test_net_cannot_exceed_gross(self):
        with pytest.raises(ValueError, match="cannot exceed"):
            Income(source="X", monthly_gross=2_000, monthly_net=2_500)

    def test_negative_gross_is_rejected(self):
        with pytest.raises(ValueError, match="gross income cannot be negative"):
            Income(source="X", monthly_gross=-1, monthly_net=0)

    def test_negative_net_is_rejected(self):
        with pytest.raises(ValueError, match="net income cannot be negative"):
            Income(source="X", monthly_gross=0, monthly_net=-1)

    def test_negative_years_in_role_is_rejected(self):
        with pytest.raises(ValueError, match="years in role cannot be negative"):
            Income(source="X", monthly_gross=100, monthly_net=100, years_in_role=-1)

    def test_the_error_names_the_source(self):
        with pytest.raises(ValueError, match="Freelance"):
            Income(source="Freelance", monthly_gross=100, monthly_net=200)


class TestDebtValidation:
    def test_a_negative_payment_is_rejected(self):
        with pytest.raises(ValueError, match="monthly payment cannot be negative"):
            Debt(name="Car", monthly_payment=-1, balance=100)

    def test_a_negative_balance_is_rejected(self):
        with pytest.raises(ValueError, match="balance cannot be negative"):
            Debt(name="Car", monthly_payment=1, balance=-1)

    def test_a_rate_above_one_is_rejected(self):
        with pytest.raises(ValueError, match="rate must be between 0 and 1"):
            Debt(name="Car", monthly_payment=1, balance=1, rate=1.5)

    def test_a_negative_term_is_rejected(self):
        with pytest.raises(ValueError, match="months remaining cannot be negative"):
            Debt(name="Car", monthly_payment=1, balance=1, months_remaining=-2)

    def test_minus_one_means_unknown(self):
        # The default used to be 0, which read as "settled" and made
        # every live debt look like a default.
        debt = Debt(name="Car", monthly_payment=300, balance=8_000)
        assert debt.months_remaining == -1


class TestExpenseValidation:
    def test_a_negative_amount_is_rejected(self):
        with pytest.raises(ValueError, match="amount cannot be negative"):
            Expense(name="Rent", monthly_amount=-1)


class TestApplicationValidation:
    def test_an_empty_applicant_id_is_rejected(self):
        with pytest.raises(ValueError, match="applicant_id cannot be empty"):
            app(applicant_id="   ")

    def test_an_application_needs_an_income(self):
        with pytest.raises(ValueError, match="at least one income"):
            Application(applicant_id="T-1", incomes=())

    def test_a_negative_request_is_rejected(self):
        with pytest.raises(ValueError, match="requested amount cannot be negative"):
            app(requested_amount=-1)

    def test_a_zero_term_is_rejected(self):
        with pytest.raises(ValueError, match="term must be positive"):
            app(term_months=0)

    def test_a_rate_above_one_is_rejected(self):
        with pytest.raises(ValueError, match="annual rate must be between 0 and 1"):
            app(annual_rate=1.5)

    def test_negative_dependents_are_rejected(self):
        with pytest.raises(ValueError, match="dependents cannot be negative"):
            app(dependents=-1)

    def test_negative_savings_are_rejected(self):
        with pytest.raises(ValueError, match="savings cannot be negative"):
            app(savings=-1)

    def test_a_negative_property_value_is_rejected(self):
        with pytest.raises(ValueError, match="property value cannot be negative"):
            app(property_value=-1)

    def test_negative_property_costs_are_rejected(self):
        with pytest.raises(ValueError, match="monthly property costs cannot be negative"):
            app(monthly_property_costs=-1)

    def test_the_gross_annual_income_is_the_sum_of_the_gross(self):
        application = app(
            incomes=(
                Income(source="A", monthly_gross=3_000, monthly_net=2_500),
                Income(source="B", monthly_gross=1_000, monthly_net=800),
            )
        )
        assert application.gross_annual_income == pytest.approx(48_000)

    def test_the_net_annual_income_is_the_sum_of_the_net(self):
        application = app(
            incomes=(
                Income(source="A", monthly_gross=3_000, monthly_net=2_500),
                Income(source="B", monthly_gross=1_000, monthly_net=800),
            )
        )
        assert application.net_annual_income == pytest.approx(39_600)


class TestPackage:
    def test_every_name_in_all_is_importable(self):
        # A name in __all__ that does not exist is a broken promise to
        # anyone doing \`from loan_affordability import *\`.
        import loan_affordability

        missing = [n for n in loan_affordability.__all__ if not hasattr(loan_affordability, n)]
        assert missing == []

    def test_the_version_is_set(self):
        import loan_affordability

        assert loan_affordability.__version__


class TestVerdictOrdering:
    def test_approve_ranks_before_refer_before_decline(self):
        assert Verdict.APPROVE.rank < Verdict.REFER.rank < Verdict.DECLINE.rank


# --- The report ----------------------------------------------------------


class TestReport:
    def test_the_report_names_the_applicant(self):
        application = app(applicant_id="APP-42")
        result = assess(application)
        text = render(result, application)
        assert "APP-42" in text

    def test_the_report_shows_the_decision(self):
        application = app()
        result = assess(application)
        text = render(result, application)
        assert "APPROVED" in text

    def test_a_decline_shows_the_reasons(self):
        application = app(
            debts=(Debt("Car", 1_900, 20_000),),
            incomes=(salary(net=2_000),),
            requested_amount=10_000,
            term_months=12,
            annual_rate=0.20,
        )
        result = assess(application)
        text = render(result, application)
        assert "DECLINED" in text
        assert "Debt to income" in text

    def test_the_report_shows_the_key_numbers(self):
        application = app()
        result = assess(application)
        text = render(result, application)
        assert "Credited income" in text
        assert "Total debt to income" in text
        assert "Loan to income" in text
        assert "Savings cover" in text

    def test_the_report_shows_the_income_breakdown(self):
        application = app()
        result = assess(application)
        text = render(result, application)
        assert "HOW THE INCOME WAS COUNTED" in text
        assert "Payroll" in text

    def test_the_report_shows_the_maximum_affordable(self):
        application = app()
        result = assess(application)
        text = render(result, application)
        assert "Maximum affordable amount" in text

    def test_a_decline_shows_what_would_change_the_answer(self):
        application = app(
            debts=(Debt("Car", 1_900, 20_000),),
            incomes=(salary(net=2_000),),
            requested_amount=10_000,
            term_months=12,
            annual_rate=0.20,
        )
        result = assess(application)
        text = render(result, application)
        assert "WHAT WOULD CHANGE THE ANSWER" in text

    def test_the_report_does_not_show_a_huge_number(self):
        application = app(
            incomes=(
                Income(
                    source="X",
                    monthly_gross=3_000,
                    monthly_net=3_000,
                    stability=IncomeStability.VARIABLE,
                    years_in_role=0.1,
                ),
            )
        )
        result = assess(application)
        text = render(result, application)
        assert "0000000" not in text

    def test_one_assessment_renders_on_its_own(self):
        application = app()
        result = assess(application)
        assessment = result.assessments[0]
        text = render_assessment(assessment)
        assert assessment.title in text
        assert assessment.detail in text

    def test_the_summary_shows_the_verdict(self):
        application = app()
        result = assess(application)
        assert "OK" in render_summary(result)

    def test_the_summary_counts_the_failures(self):
        application = app(
            debts=(Debt("Car", 1_900, 20_000),),
            incomes=(salary(net=2_000),),
            requested_amount=10_000,
            term_months=12,
            annual_rate=0.20,
        )
        result = assess(application)
        summary = render_summary(result)
        assert "DECLINE" in summary
        assert "blocking" in summary


class TestReportEdgeCases:
    def test_an_application_with_no_request_still_renders(self):
        application = app(requested_amount=0)
        result = assess(application)
        text = render(result, application)
        assert "APPROVED" in text

    def test_a_requestless_application_has_no_payment(self):
        application = app(requested_amount=0)
        result = assess(application)
        assert result.monthly_payment == 0.0

    def test_a_report_with_a_tight_policy_still_renders(self):
        policy = Policy(name="Tight", max_dti=0.20, max_lti=0.30, min_savings_months=6)
        application = app()
        result = assess(application, policy)
        text = render(result, application, policy)
        assert "Tight" in text
