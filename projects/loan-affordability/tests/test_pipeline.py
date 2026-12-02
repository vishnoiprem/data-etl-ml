"""Tests for the rules and the decision.

Every rule that runs, the verdict it produces, and the advice that
comes with it.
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
    maximum_affordable_amount,
    Verdict,
    assess,
    dti_ceiling_for,
    income_breakdown,
    products_available,
    what_would_change_the_answer,
)


def salary(
    net: float = 3_000,
    stability: IncomeStability = IncomeStability.VERY_STABLE,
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


def code_of(result, code: str):
    """The assessment with this code."""
    for assessment in result.assessments:
        if assessment.code == code:
            return assessment
    raise AssertionError(f"no assessment with code {code}")


# --- The decision --------------------------------------------------------


class TestVerdict:
    def test_a_clean_application_is_approved(self):
        result = assess(app())
        assert result.verdict is Verdict.APPROVE

    def test_an_approval_has_no_blocking_failures(self):
        result = assess(app())
        assert result.blocking_failures == []

    def test_a_stretched_dti_is_declined(self):
        result = assess(
            app(
                debts=(Debt("Car", 1_100, 20_000),),
                incomes=(salary(net=2_000),),
                requested_amount=10_000,
                term_months=12,
                annual_rate=0.20,
            )
        )
        assert result.verdict is Verdict.DECLINE
        assert code_of(result, "DTI").passed is False

    def test_a_decline_carries_the_reasons(self):
        result = assess(
            app(
                debts=(Debt("Car", 1_100, 20_000),),
                incomes=(salary(net=2_000),),
                requested_amount=10_000,
                term_months=12,
                annual_rate=0.20,
            )
        )
        assert result.issues
        assert all(isinstance(issue, str) for issue in result.issues)

    def test_an_application_over_the_referral_line_goes_to_credit(self):
        # The card repayment is 500 against a 3,000 income, which is
        # 17% and so stays under the 20% card limit. The 2,000 loan
        # adds 172 a month, taking the total to 22% -- under the
        # 36% ceiling but over the 30% referral line.
        result = assess(
            app(
                debts=(Debt("Card", 500, 5_000, is_credit_card=True),),
                incomes=(salary(net=3_000),),
                requested_amount=2_000,
                term_months=12,
                annual_rate=0.05,
                savings=20_000,
            )
        )
        assert result.verdict is Verdict.REFER
        assert result.blocking_failures == []

    def test_a_warning_alone_referred_rather_than_approved(self):
        # A settled debt on file is a warning, not a failure. A debt
        # with a balance and no payment is the settled case.
        result = assess(
            app(
                debts=(Debt("Old card", 0, 2_000, is_credit_card=True),),
                incomes=(salary(net=4_000),),
                requested_amount=2_000,
                term_months=24,
                annual_rate=0.05,
                savings=20_000,
            )
        )
        assert result.verdict is Verdict.REFER
        assert code_of(result, "CREDIT_HISTORY").passed is False
        assert result.blocking_failures == []

    def test_the_metrics_are_populated(self):
        result = assess(app())
        assert result.metrics["credited_income"] > 0
        assert result.metrics["total_dti"] > 0
        assert result.monthly_payment > 0
        assert result.stressed_payment > result.monthly_payment


# --- Individual rules ---------------------------------------------------


class TestTermRule:
    def test_a_term_inside_the_product_limit_passes(self):
        result = assess(app(term_months=60))
        assert code_of(result, "TERM").passed is True

    def test_a_term_beyond_the_product_limit_fails(self):
        result = assess(app(term_months=200))
        assert code_of(result, "TERM").passed is False

    def test_a_bridge_loan_has_a_short_term(self):
        result = assess(app(product=ProductType.BRIDGE, term_months=36))
        assert code_of(result, "TERM").passed is False

    def test_the_failure_explains_the_longest_term(self):
        result = assess(app(term_months=200))
        assert "120" in code_of(result, "TERM").detail


class TestIncomeMultipleRule:
    def test_a_loan_within_the_multiple_passes(self):
        result = assess(app(requested_amount=10_000, incomes=(salary(net=3_000),)))
        assert code_of(result, "INCOME_COVER").passed is True

    def test_a_loan_beyond_the_multiple_fails(self):
        # 8 times 36,000 of credited annual income is 288,000.
        result = assess(app(requested_amount=400_000, incomes=(salary(net=3_000),)))
        assert code_of(result, "INCOME_COVER").passed is False

    def test_a_small_loan_is_not_failed_for_being_small(self):
        # This is the direction that was wrong. A borrower asking for
        # less than their income allows is safer, not riskier.
        result = assess(app(requested_amount=1_000, incomes=(salary(net=5_000),)))
        assert code_of(result, "INCOME_COVER").passed is True

    def test_no_credited_income_fails_without_a_huge_number(self):
        result = assess(
            app(
                incomes=(salary(net=3_000, stability=IncomeStability.VARIABLE, years=0.1),)
            )
        )
        assessment = code_of(result, "INCOME_COVER")
        assert assessment.passed is False
        # The old code divided by 1e-9 and printed 20000000000000.0x.
        # Nothing that long should survive into the detail.
        assert "000000" not in assessment.detail
        assert "No income is credited" in assessment.detail


class TestLtiFloor:
    def test_a_loan_below_the_floor_warns_rather_than_fails(self):
        # A small loan costs the lender more to write than it earns,
        # but it is not a risk to the borrower. Failing it declined
        # ordinary small personal loans.
        result = assess(app(requested_amount=1_000, incomes=(salary(net=5_000),)))
        assessment = code_of(result, "LTI")
        assert assessment.passed is False
        assert assessment.severity == "warning"
        assert not assessment.blocking

    def test_a_loan_above_the_ceiling_fails(self):
        result = assess(app(requested_amount=400_000, incomes=(salary(net=3_000),)))
        assessment = code_of(result, "LTI")
        assert assessment.passed is False
        assert assessment.severity == "blocking"

    def test_nothing_requested_does_not_trip_the_floor(self):
        # Zero is below the floor, but there is no loan to measure.
        result = assess(app(requested_amount=0))
        assert code_of(result, "LTI").passed is True


class TestLoanToValueRule:
    def test_a_mortgage_is_measured_against_the_property(self):
        result = assess(
            app(
                product=ProductType.MORTGAGE,
                requested_amount=200_000,
                property_value=300_000,
                term_months=240,
                annual_rate=0.04,
                incomes=(salary(net=6_000),),
            )
        )
        assessment = code_of(result, "LTV")
        assert assessment.code == "LTV"
        assert assessment.passed is True

    def test_a_mortgage_is_not_measured_against_the_income(self):
        # A mortgage at 4x annual income is ordinary. Failing it for
        # being above 0.8x income rejected normal house purchases.
        result = assess(
            app(
                product=ProductType.MORTGAGE,
                requested_amount=200_000,
                property_value=300_000,
                term_months=240,
                annual_rate=0.04,
                incomes=(salary(net=4_000),),
            )
        )
        assert code_of(result, "LTV").passed is True
        # The income rule does not run for a mortgage.
        assert not [a for a in result.assessments if a.code == "LTI"]

    def test_a_mortgage_without_a_valuation_says_so(self):
        result = assess(
            app(
                product=ProductType.MORTGAGE,
                requested_amount=200_000,
                property_value=0,
                term_months=240,
                incomes=(salary(net=6_000),),
            )
        )
        assessment = code_of(result, "LTV")
        assert assessment.passed is False
        assert "valuation" in assessment.detail.lower()

    def test_a_high_loan_to_value_fails(self):
        result = assess(
            app(
                product=ProductType.MORTGAGE,
                requested_amount=300_000,
                property_value=300_000,
                term_months=240,
                annual_rate=0.04,
                incomes=(salary(net=8_000),),
            )
        )
        assert code_of(result, "LTV").passed is False

    def test_a_personal_loan_uses_the_income_rule(self):
        result = assess(app())
        assert code_of(result, "LTI").code == "LTI"


class TestStressRule:
    def test_a_loan_with_room_passes_the_stress(self):
        result = assess(app(requested_amount=2_000, incomes=(salary(net=4_000),)))
        assert code_of(result, "STRESS").passed is True

    def test_a_loan_that_only_works_at_todays_rate_fails_the_stress(self):
        # A 12-month loan of 11,000 at 30% costs 1,072 a month on a
        # 3,000 income, which is 35.7%. Adding two points makes it
        # 1,083, which is 36.1% and crosses the ceiling, so the loan
        # only works if rates hold.
        result = assess(
            app(
                requested_amount=11_000,
                term_months=12,
                annual_rate=0.30,
                incomes=(salary(net=3_000),),
            )
        )
        assert code_of(result, "STRESS").passed is False

    def test_the_advice_does_not_mention_interest_only(self):
        # There is no interest-only option in this product, so
        # suggesting one was giving fictional advice.
        result = assess(
            app(
                requested_amount=10_000,
                term_months=12,
                annual_rate=0.30,
                incomes=(salary(net=3_000),),
            )
        )
        assert "interest-only" not in code_of(result, "STRESS").detail.lower()


class TestSavingsRule:
    def test_enough_savings_passes(self):
        result = assess(app(savings=10_000))
        assert code_of(result, "SAVINGS").passed is True

    def test_no_savings_fails(self):
        result = assess(app(savings=0))
        assert code_of(result, "SAVINGS").passed is False

    def test_no_essential_costs_means_no_buffer_requirement(self):
        # There is nothing to spend, so the ratio was infinity and the
        # rule printed "cover inf months". Now it passes and says why.
        # It must not invent a savings figure the policy never asked
        # for.
        result = assess(app(savings=0, expenses=(), monthly_rent_or_mortgage=0))
        assessment = code_of(result, "SAVINGS")
        assert assessment.passed is True
        assert "inf" not in assessment.detail.lower()
        assert "no essential costs" in assessment.detail.lower()

    def test_the_failure_says_how_much_is_needed(self):
        result = assess(app(savings=0))
        assert "deposit of about" in code_of(result, "SAVINGS").detail

    def test_the_requirement_is_a_month_of_essentials_not_a_flat_amount(self):
        # The requirement is one month of essential costs, not a flat
        # number. A borrower holding more than the flat figure but less
        # than a month's essentials has not met the policy.
        result = assess(app(savings=500))
        assert code_of(result, "SAVINGS").passed is False
        assert "(800)" in code_of(result, "SAVINGS").detail

    def test_a_borrower_holding_a_month_of_essentials_passes(self):
        result = assess(app(savings=800))
        assert code_of(result, "SAVINGS").passed is True


class TestTheSecurityBand:
    def test_an_unsecured_loan_is_held_to_a_tighter_band(self):
        # The rule used to measure the same ratio against the same
        # ceiling as the debt-to-income rule, so it could never fail
        # when that one passed.
        result = assess(app(product=ProductType.PERSONAL))
        detail = code_of(result, "SECURITY").detail
        assert "32.4%" in detail
        assert "36.0%" not in detail

    def test_a_secured_loan_may_use_the_whole_product_band(self):
        result = assess(app(product=ProductType.BUSINESS))
        assert "40.0%" in code_of(result, "SECURITY").detail

    def test_the_two_rules_can_disagree(self):
        # The debt service is 34.7% of income: inside the lender's 36%
        # limit, outside the 32.4% unsecured band. Only the band can
        # fail this one.
        debts = (Debt("Car", 1_000, 20_000),)
        result = assess(
            app(
                product=ProductType.PERSONAL,
                debts=debts,
                requested_amount=2_000,
            )
        )
        assert code_of(result, "DTI").passed is True
        assert code_of(result, "SECURITY").passed is False

    def test_the_band_is_a_policy_decision(self):
        policy = Policy(name="Generous on unsecured", unsecured_share=1.0)
        result = assess(app(product=ProductType.PERSONAL), policy)
        assert "36.0%" in code_of(result, "SECURITY").detail

    def test_an_out_of_range_share_is_rejected(self):
        with pytest.raises(ValueError, match="unsecured share"):
            Policy(unsecured_share=1.5)


class TestTermAndExistingDebtRule:
    def test_a_short_term_on_top_of_heavy_debt_warns(self):
        result = assess(
            app(
                term_months=24,
                debts=(Debt("Car", 1_400, 20_000),),
            )
        )
        assert code_of(result, "TERM_DEBT").passed is False

    def test_a_long_term_does_not_warn(self):
        result = assess(
            app(
                term_months=60,
                debts=(Debt("Car", 1_400, 20_000),),
            )
        )
        assert code_of(result, "TERM_DEBT").passed is True

    def test_a_short_term_with_no_existing_debt_does_not_warn(self):
        result = assess(app(term_months=24, debts=()))
        assert code_of(result, "TERM_DEBT").passed is True

    def test_the_rule_uses_the_product_ceiling(self):
        # A bridge loan is judged to a 30% ceiling, not the lender's
        # general 36%. The rule used to compare against the policy
        # limit, so a bridge could pass a warning it should have failed.
        #
        # The debt is set so the total debt service is 34.7% of income:
        # over the bridge's 30% ceiling, under the policy's 36%. Only
        # the product ceiling can fail this one.
        debts = (Debt("Car", 950, 20_000),)
        result = assess(
            app(
                product=ProductType.BRIDGE,
                term_months=24,
                debts=debts,
                requested_amount=2_000,
            )
        )
        assert code_of(result, "TERM_DEBT").passed is False


class TestCreditCardRule:
    def test_heavy_card_use_warns(self):
        result = assess(
            app(
                debts=(Debt("Card", 900, 10_000, is_credit_card=True),),
                incomes=(salary(net=3_000),),
            )
        )
        assessment = code_of(result, "CREDIT_CARD")
        assert assessment.passed is False
        assert assessment.severity == "warning"
        assert not assessment.blocking

    def test_light_card_use_passes(self):
        result = assess(
            app(
                debts=(Debt("Card", 100, 1_000, is_credit_card=True),),
                incomes=(salary(net=3_000),),
            )
        )
        assert code_of(result, "CREDIT_CARD").passed is True


class TestDependentsRule:
    def test_dependents_with_room_passes(self):
        result = assess(app(dependents=2, incomes=(salary(net=6_000),)))
        assert code_of(result, "DEPENDENTS").passed is True

    def test_dependents_who_consume_the_income_warn(self):
        result = assess(
            app(
                dependents=3,
                expenses=(Expense("Childcare", 2_500, is_essential=True),),
                incomes=(salary(net=3_000),),
            )
        )
        assessment = code_of(result, "DEPENDENTS")
        assert assessment.passed is False
        assert assessment.severity == "warning"


class TestCreditHistoryRule:
    def test_a_settled_debt_warns(self):
        # A balance with no payment against it is the settled case.
        result = assess(
            app(debts=(Debt("Old card", 0, 2_000, is_credit_card=True),))
        )
        assessment = code_of(result, "CREDIT_HISTORY")
        assert assessment.passed is False
        assert assessment.severity == "warning"

    def test_a_current_debt_does_not_warn(self):
        result = assess(app(debts=(Debt("Car", 300, 8_000),)))
        assert code_of(result, "CREDIT_HISTORY").passed is True


# --- The ceilings --------------------------------------------------------


class TestDtiCeilings:
    def test_a_mortgage_is_judged_to_the_lenders_own_limit(self):
        # The mortgage used to return its product ceiling outright, so
        # the lender's limit was read by nothing at all for a mortgage.
        application = app(product=ProductType.MORTGAGE)
        assert dti_ceiling_for(application, Policy()) == Policy().max_dti

    def test_a_tight_policy_binds_a_mortgage(self):
        # A lender who says 30% must not be approving mortgages at 45%.
        application = app(product=ProductType.MORTGAGE)
        policy = Policy(name="Conservative", max_dti=0.30)
        assert dti_ceiling_for(application, policy) == 0.30

    def test_a_lender_can_lend_further_on_a_mortgage(self):
        # Mortgages are normally judged to a looser ratio than an
        # unsecured loan, because the property stands behind the debt.
        # That difference has to be a setting, not a special case
        # buried in the maths.
        application = app(product=ProductType.MORTGAGE)
        policy = Policy(name="Mortgage lending", max_mortgage_dti=0.45)
        assert dti_ceiling_for(application, policy) == 0.45

    def test_the_mortgage_ceiling_does_not_loosen_the_other_products(self):
        application = app(product=ProductType.PERSONAL)
        policy = Policy(name="Mortgage lending", max_mortgage_dti=0.45)
        assert dti_ceiling_for(application, policy) == Policy().max_dti

    def test_the_product_ceiling_still_caps_the_lenders_limit(self):
        # A limit the lender set above what the product can carry is
        # capped by the product.
        application = app(product=ProductType.BRIDGE)
        policy = Policy(name="Generous", max_dti=0.60)
        assert dti_ceiling_for(application, policy) == 0.30

    def test_a_personal_loan_gets_the_policy_ceiling(self):
        application = app(product=ProductType.PERSONAL)
        assert dti_ceiling_for(application, Policy()) == Policy().max_dti

    def test_a_bridge_loan_is_judged_tightly(self):
        application = app(product=ProductType.BRIDGE)
        assert dti_ceiling_for(application, Policy()) == 0.30


class TestOneCeilingPerProduct:
    """One product is governed by one band.

    The rules used to measure different things against different
    ceilings, so two rules could disagree about the same application.
    """

    def test_the_repayment_rule_uses_the_product_ceiling(self):
        # The repayment ceiling was a hardcoded 0.35 for every product.
        # A bridge, whose band is 0.30, was judged to a looser limit on
        # its own repayment than on its total debt service.
        application = app(product=ProductType.BRIDGE)
        result = assess(application, Policy())
        detail = code_of(result, "REPAYMENT").detail
        assert "30.0%" in detail
        assert "35.0%" not in detail

    def test_the_dti_rule_and_the_repayment_rule_agree_on_the_ceiling(self):
        for product in ProductType:
            application = app(product=product)
            policy = Policy()
            ceiling = dti_ceiling_for(application, policy)
            result = assess(application, policy)
            assert code_of(result, "DTI").detail.endswith(
                f"The ceiling is {ceiling * 100:.1f}%."
            ), product
            assert code_of(result, "REPAYMENT").detail.endswith(
                f"is {ceiling * 100:.1f}%."
            ), product

    def test_the_stress_rule_uses_the_same_ceiling_as_the_dti_rule(self):
        # The two rules used different ceilings, so they could
        # disagree about the same application.
        application = app(
            product=ProductType.MORTGAGE,
            requested_amount=150_000,
            property_value=400_000,
            term_months=240,
            annual_rate=0.04,
            incomes=(salary(net=6_000),),
        )
        result = assess(application)
        dti = code_of(result, "DTI")
        stress = code_of(result, "STRESS")
        assert dti.passed and stress.passed


# --- The advice ----------------------------------------------------------


class TestWhatWouldChangeTheAnswer:
    def test_an_approval_has_no_steps(self):
        assert what_would_change_the_answer(app()) == []

    def test_a_decline_says_what_would_change_it(self):
        application = app(
            debts=(Debt("Car", 1_100, 20_000),),
            incomes=(salary(net=2_000),),
            requested_amount=10_000,
            term_months=12,
            annual_rate=0.20,
        )
        steps = what_would_change_the_answer(application)
        assert steps

    def test_the_steps_are_not_duplicated(self):
        application = app(
            debts=(Debt("Car", 1_100, 20_000),),
            incomes=(salary(net=2_000),),
            requested_amount=10_000,
            term_months=12,
            annual_rate=0.20,
        )
        steps = what_would_change_the_answer(application)
        assert len(steps) == len(set(steps))

    def test_it_does_not_say_reduce_to_zero(self):
        # With no disposable income the affordable amount is zero, and
        # "reduce the request to about 0" is not advice.
        application = app(
            debts=(Debt("Car", 1_900, 20_000),),
            incomes=(salary(net=2_000),),
            requested_amount=10_000,
            term_months=12,
            annual_rate=0.20,
        )
        steps = what_would_change_the_answer(application)
        assert not any("about 0" in step for step in steps)


class TestIncomeBreakdown:
    def test_each_stream_is_shown_with_its_share(self):
        application = app(
            incomes=(
                salary(net=4_000, stability=IncomeStability.VERY_STABLE),
                salary(net=2_000, stability=IncomeStability.VOLATILE, years=5),
            )
        )
        rows = income_breakdown(application, Policy())
        assert len(rows) == 2
        assert rows[0]["credited"] == pytest.approx(4_000)
        assert rows[1]["credited"] == pytest.approx(1_000)
        assert rows[1]["share"] == pytest.approx(0.5)

    def test_the_rows_name_the_source(self):
        rows = income_breakdown(app(), Policy())
        assert rows[0]["source"] == "Payroll"


def _parse_offers(offers: list[str]) -> list[tuple[str, float, int]]:
    """Read the offer lines back into (product, amount, term).

    The lines read "mortgage: up to 222,928 over 288 months".
    """
    parsed = []
    for item in offers:
        product, _, rest = item.partition(":")
        amount_text, _, term_text = rest.partition("over")
        digits = "".join(ch for ch in amount_text if ch.isdigit() or ch == ".")
        amount = float(digits)
        term = int("".join(ch for ch in term_text if ch.isdigit()))
        parsed.append((product.strip(), amount, term))
    return parsed


class TestProductsAvailable:
    def test_a_pensioner_is_not_offered_a_bridge_loan(self):
        application = app(
            incomes=(
                Income(
                    source="Pension",
                    monthly_gross=2_400,
                    monthly_net=2_400,
                    employment=EmploymentType.RETIRED,
                    stability=IncomeStability.VERY_STABLE,
                    years_in_role=12,
                ),
            ),
            age=71,
        )
        available = products_available(application, Policy())
        assert not any(item.startswith("bridge") for item in available)
        assert not any(item.startswith("business") for item in available)

    def test_a_mortgage_for_someone_past_retirement_is_dropped(self):
        application = app(
            incomes=(
                Income(
                    source="Pension",
                    monthly_gross=2_400,
                    monthly_net=2_400,
                    employment=EmploymentType.RETIRED,
                    stability=IncomeStability.VERY_STABLE,
                    years_in_role=12,
                ),
            ),
            age=71,
        )
        available = products_available(application, Policy())
        assert not any(item.startswith("mortgage") for item in available)

    def test_a_mortgage_for_a_working_age_borrower_is_offered(self):
        application = app(age=35)
        available = products_available(application, Policy())
        assert any(item.startswith("mortgage") for item in available)

    def test_nothing_is_offered_when_nothing_is_affordable(self):
        application = app(
            debts=(Debt("Car", 5_000, 40_000),),
            incomes=(salary(net=1_000),),
        )
        assert products_available(application, Policy()) == []

    def test_each_product_is_priced_on_its_own_term(self):
        # A longer term spreads the same payment over more months, so
        # more can be borrowed. One number for the whole shelf says
        # the term makes no difference, and it is the thing that
        # decides the answer.
        application = app(age=35)
        offers = _parse_offers(products_available(application, Policy()))

        assert len(offers) > 1
        caps = {product: amount for product, amount, _ in offers}
        assert len(set(caps.values())) > 1, caps

    def test_a_longer_term_carries_more(self):
        application = app(age=35)
        offers = _parse_offers(products_available(application, Policy()))
        by_term = {term: amount for _, amount, term in offers}

        terms = sorted(by_term)
        for shorter, longer in zip(terms, terms[1:]):
            assert by_term[longer] >= by_term[shorter], by_term

    def test_the_offer_is_affordable_on_the_term_it_was_quoted_for(self):
        # The number has to survive the round trip: what is offered on
        # a term must actually be serviceable at that term.
        application = app(age=35)
        offers = _parse_offers(products_available(application, Policy()))
        for product, amount, term in offers:
            offered = maximum_affordable_amount(
                application,
                Policy(),
                product=ProductType(product),
                term_months=term,
            )
            assert offered == pytest.approx(amount, rel=0.01), (product, amount, term)


# --- The policy ----------------------------------------------------------


class TestPolicy:
    def test_an_invalid_dti_ceiling_is_rejected(self):
        with pytest.raises(ValueError, match="max DTI"):
            Policy(max_dti=0)

    def test_an_invalid_lti_ceiling_is_rejected(self):
        with pytest.raises(ValueError, match="max LTI"):
            Policy(max_lti=1.5)

    def test_a_min_lti_above_the_max_is_rejected(self):
        with pytest.raises(ValueError, match="min LTI"):
            Policy(min_lti=0.9, max_lti=0.8)

    def test_a_negative_savings_requirement_is_rejected(self):
        with pytest.raises(ValueError, match="savings"):
            Policy(min_savings_months=-1)

    def test_a_negative_stress_is_rejected(self):
        with pytest.raises(ValueError, match="stress"):
            Policy(rate_stress_bps=-1)

    def test_a_non_positive_income_multiple_is_rejected(self):
        with pytest.raises(ValueError, match="income multiple"):
            Policy(max_income_multiple=0)

    def test_a_tighter_policy_can_be_built(self):
        policy = Policy(name="Tight", max_dti=0.30, max_lti=0.50)
        result = assess(app(), policy)
        assert result.verdict is Verdict.APPROVE
