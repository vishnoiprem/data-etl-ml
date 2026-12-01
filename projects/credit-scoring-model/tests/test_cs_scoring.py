"""The scoring engine: factors, grades, decisions and facilities."""

from __future__ import annotations

import pytest

from credit_scoring_model import (
    Borrower,
    Financials,
    Industry,
    Policy,
    RiskBand,
    RiskGrade,
    SectorRisk,
    score_borrower,
    score_factors,
)
from credit_scoring_model.scoring import (
    GRADE_BOUNDS,
    SECTOR_RISK,
    band_for,
    grade_for,
    maximum_facility,
    probability_of_default,
    score_of,
)


def a_borrower(**kwargs) -> Borrower:
    defaults = dict(company_id="SME-001", trading_name="Test Company")
    defaults.update(kwargs)
    return Borrower(**defaults)


def a_strong_borrower(**kwargs) -> Borrower:
    defaults = dict(
        company_id="SME-001",
        trading_name="Strong Company",
        industry=Industry.TECHNOLOGY,
        years_trading_numeric=15.0,
        has_audited_accounts=True,
        has_cash_flow_statements=True,
        has_management_accounts=True,
        has_trade_references=True,
        is_related_to_existing_lender=True,
        financials=Financials(
            revenue=1_000_000,
            profit=200_000,
            total_assets=800_000,
            total_debt=100_000,
            cash=100_000,
            interest_charged=20_000,
            depreciation=40_000,
        ),
        requested_amount=100_000,
    )
    defaults.update(kwargs)
    return Borrower(**defaults)


class TestFactors:
    def test_a_strong_borrower_scores_well_on_every_factor(self):
        factors = {f.factor: f for f in score_factors(a_strong_borrower())}
        assert factors["leverage"].points == 90
        assert factors["coverage"].points == 90
        assert factors["margin"].points == 80
        assert factors["trading_history"].points == 90
        assert factors["documentation"].points == 70
        assert factors["sector"].points == 80

    def test_the_score_is_the_sum_of_the_factor_points(self):
        factors = score_factors(a_strong_borrower())
        assert score_of(factors) == sum(f.points for f in factors)

    def test_leverage_is_banded_on_the_debt_ratio(self):
        borrower = a_borrower(
            financials=Financials(total_assets=100_000, total_debt=80_000)
        )
        factors = {f.factor: f for f in score_factors(borrower)}
        assert factors["leverage"].points == 10
        assert factors["leverage"].value == pytest.approx(0.8)

    def test_leverage_above_one_is_worth_nothing(self):
        borrower = a_borrower(
            financials=Financials(total_assets=100_000, total_debt=140_000)
        )
        factors = {f.factor: f for f in score_factors(borrower)}
        assert factors["leverage"].points == 0

    def test_a_business_making_nothing_earns_nothing_on_margin(self):
        # A margin of exactly zero is no margin, not a small one. The
        # zero band has to be reachable.
        borrower = a_borrower(financials=Financials(revenue=100_000, profit=0))
        factors = {f.factor: f for f in score_factors(borrower)}
        assert factors["margin"].points == 0
        assert "not making a profit" in factors["margin"].description

    def test_a_tiny_margin_still_scores(self):
        borrower = a_borrower(financials=Financials(revenue=100_000, profit=1_000))
        factors = {f.factor: f for f in score_factors(borrower)}
        assert factors["margin"].points == 10

    def test_documentation_counts_the_documents_present(self):
        borrower = a_borrower(
            has_audited_accounts=True,
            has_cash_flow_statements=False,
            has_management_accounts=False,
            has_trade_references=True,
        )
        factors = {f.factor: f for f in score_factors(borrower)}
        assert factors["documentation"].points == 30
        assert factors["documentation"].value == 2.0

    def test_sector_is_looked_up_by_name_not_by_value(self):
        borrower = a_borrower(industry=Industry.CONSTRUCTION)
        factors = {f.factor: f for f in score_factors(borrower)}
        assert factors["sector"].band == "high"
        assert factors["sector"].points == 10

    def test_every_industry_has_a_sector_risk(self):
        for industry in Industry:
            assert industry in SECTOR_RISK

    def test_the_trading_history_band_matches_the_years(self):
        borrower = a_borrower(years_trading_numeric=7.0)
        factors = {f.factor: f for f in score_factors(borrower)}
        assert factors["trading_history"].points == 75


class TestGrades:
    def test_the_bounds_are_ordered_from_best_to_worst(self):
        thresholds = [threshold for threshold, _ in GRADE_BOUNDS]
        assert thresholds == sorted(thresholds, reverse=True)

    def test_a_score_maps_to_its_grade(self):
        assert grade_for(500) is RiskGrade.A
        assert grade_for(465) is RiskGrade.B
        assert grade_for(320) is RiskGrade.C
        assert grade_for(250) is RiskGrade.D
        assert grade_for(180) is RiskGrade.E
        assert grade_for(0) is RiskGrade.F

    def test_a_score_below_the_lowest_bound_is_an_f(self):
        assert grade_for(-10) is RiskGrade.F


class TestProbabilityOfDefault:
    def test_the_calibration_score_sits_at_five_percent(self):
        assert probability_of_default(400) == pytest.approx(0.05)

    def test_the_probability_falls_as_the_score_rises(self):
        scores = [0, 100, 200, 300, 400, 500]
        probabilities = [probability_of_default(s) for s in scores]
        assert probabilities == sorted(probabilities, reverse=True)

    def test_a_good_borrower_is_under_two_percent(self):
        assert probability_of_default(465) < 0.02

    def test_a_weak_borrower_is_above_twenty_percent(self):
        assert probability_of_default(250) > 0.20

    def test_the_worst_score_is_almost_certain(self):
        assert probability_of_default(0) > 0.90

    def test_the_probability_stays_inside_its_bounds(self):
        for score in range(-100, 700, 7):
            assert 0.0 < probability_of_default(score) < 1.0


class TestDecision:
    def test_a_low_score_is_declined(self):
        assert band_for(150, RiskGrade.F, Policy()) is RiskBand.DECLINE

    def test_a_weak_c_grade_is_referred(self):
        assert band_for(330, RiskGrade.C, Policy()) is RiskBand.REFER

    def test_a_high_score_is_accepted(self):
        assert band_for(450, RiskGrade.B, Policy()) is RiskBand.ACCEPT

    def test_a_d_grade_gets_conditions_rather_than_a_referral(self):
        # A D is a weak business the bank can still lend to with
        # security. Referring it wastes the committee's time.
        assert band_for(280, RiskGrade.D, Policy()) is RiskBand.ACCEPT_WITH_CONDITIONS

    def test_every_outcome_is_reachable(self):
        # The thresholds have to sit in different grades, or one of
        # the four outcomes can never happen.
        policy = Policy()
        seen = {
            band_for(score, grade_for(score), policy)
            for score in range(0, 520)
        }
        assert seen == {
            RiskBand.DECLINE,
            RiskBand.REFER,
            RiskBand.ACCEPT_WITH_CONDITIONS,
            RiskBand.ACCEPT,
        }

    def test_the_referral_threshold_sits_inside_the_c_grade(self):
        policy = Policy()
        assert grade_for(policy.refer_score - 1) is RiskGrade.C
        assert grade_for(policy.refer_score + 1) is RiskGrade.C


class TestTheSecurityThreshold:
    """The policy decides where security starts, not the model."""

    def test_the_policy_threshold_changes_the_decision(self):
        # A D grade is the weakest grade the bank lends to with
        # security. A bank that wants security only on the very worst
        # grades sets its threshold at E, and a D then goes to a credit
        # officer instead of getting conditions.
        policy = Policy(security_required_above=RiskGrade.E)
        assert band_for(290, RiskGrade.D, policy) is RiskBand.REFER

    def test_the_default_threshold_keeps_the_d_grade_as_it_was(self):
        assert band_for(290, RiskGrade.D, Policy()) is RiskBand.ACCEPT_WITH_CONDITIONS

    def test_the_threshold_is_read_in_both_directions(self):
        # Tightening the threshold has to make security more common,
        # not less. A policy set at C secures a C as well as a D.
        policy = Policy(security_required_above=RiskGrade.C)
        assert band_for(330, RiskGrade.C, policy) is RiskBand.ACCEPT_WITH_CONDITIONS

    def test_the_threshold_decides_the_security_condition_too(self):
        # The condition has to agree with the decision. A D under an E
        # policy is referred, so it must not arrive at the committee
        # carrying a demand for a first charge.
        borrower = a_borrower(
            industry=Industry.CONSTRUCTION,
            financials=Financials(
                revenue=1_000_000,
                profit=80_000,
                total_assets=1_000_000,
                total_debt=700_000,
                interest_charged=60_000,
                depreciation=40_000,
            ),
            years_trading_numeric=4.0,
        )
        policy = Policy(security_required_above=RiskGrade.E)
        result = score_borrower(borrower, policy)
        assert result.grade is RiskGrade.D
        assert not any("first charge" in c for c in result.conditions)

    def test_the_threshold_decides_the_advance_rate_too(self):
        # Secured lending is a smaller share of the balance sheet. If
        # the threshold moves, the ceiling moves with it.
        borrower = a_borrower(
            financials=Financials(revenue=10_000_000, total_assets=100_000)
        )
        policy = Policy(
            max_advance_rate=0.25,
            max_exposure_multiple=10.0,
            security_required_above=RiskGrade.E,
        )
        unsecured = maximum_facility(borrower, RiskGrade.B, policy)
        secured = maximum_facility(borrower, RiskGrade.D, policy)
        assert secured == pytest.approx(unsecured)

    def test_the_grade_knows_its_own_threshold(self):
        # "Above" means "at or worse than". A policy set at D secures a
        # D; a policy set at E does not, because a D is better than an
        # E.
        assert RiskGrade.D.requires_security_above(RiskGrade.D)
        assert not RiskGrade.D.requires_security_above(RiskGrade.E)
        assert RiskGrade.D.requires_security_above(RiskGrade.C)
        assert RiskGrade.F.requires_security_above(RiskGrade.F)

    def test_the_default_property_is_the_d_threshold(self):
        assert RiskGrade.D.requires_security
        assert not RiskGrade.C.requires_security
        assert RiskGrade.F.requires_security


class TestTheRepaymentCeiling:
    """A facility has to be repaid out of the turnover."""

    def test_a_short_term_facility_is_capped_by_what_can_be_serviced(self):
        # A business turning over 500,000 can be lent 250,000 over five
        # years, but not the same 250,000 over six months. The
        # repayments on it are five times heavier.
        borrower = a_borrower(
            financials=Financials(revenue=500_000, total_assets=10_000_000),
            requested_term_months=6,
        )
        policy = Policy(
            max_advance_rate=0.25,
            max_exposure_multiple=10.0,
            max_repayment_ratio=0.35,
        )
        # 500,000 x 0.35 x (6 / 12) = 87,500
        assert maximum_facility(borrower, RiskGrade.B, policy) == pytest.approx(
            87_500
        )

    def test_the_term_is_what_makes_the_ceiling_move(self):
        # The same business, the same policy, the same request. Only
        # the term changes.
        financials = Financials(revenue=500_000, total_assets=10_000_000)
        policy = Policy(
            max_advance_rate=0.25,
            max_exposure_multiple=10.0,
            max_repayment_ratio=0.35,
        )
        short = maximum_facility(
            a_borrower(financials=financials, requested_term_months=6),
            RiskGrade.B,
            policy,
        )
        long = maximum_facility(
            a_borrower(financials=financials, requested_term_months=60),
            RiskGrade.B,
            policy,
        )
        assert short < long

    def test_a_long_term_facility_is_not_capped_by_the_repayment_ratio(self):
        # Over sixty months the repayments are light enough that the
        # turnover ceiling is the one that binds.
        borrower = a_borrower(
            financials=Financials(revenue=500_000, total_assets=10_000_000),
            requested_term_months=60,
        )
        policy = Policy(
            max_advance_rate=0.25,
            max_exposure_multiple=10.0,
            max_repayment_ratio=0.35,
        )
        assert maximum_facility(borrower, RiskGrade.B, policy) == pytest.approx(
            125_000
        )

    def test_the_repayment_ratio_is_read_from_the_policy(self):
        # A lender that insists on a lighter burden allows more.
        financials = Financials(revenue=500_000, total_assets=10_000_000)
        borrower = a_borrower(financials=financials, requested_term_months=12)
        light = maximum_facility(
            borrower,
            RiskGrade.B,
            Policy(
                max_advance_rate=0.25,
                max_exposure_multiple=10.0,
                max_repayment_ratio=0.35,
            ),
        )
        heavy = maximum_facility(
            borrower,
            RiskGrade.B,
            Policy(
                max_advance_rate=0.25,
                max_exposure_multiple=10.0,
                max_repayment_ratio=0.10,
            ),
        )
        assert light > heavy

    def test_a_business_with_no_turnover_gets_nothing(self):
        borrower = a_borrower(
            financials=Financials(revenue=0.0, total_assets=1_000_000),
        )
        policy = Policy(max_advance_rate=0.25, max_exposure_multiple=10.0)
        assert maximum_facility(borrower, RiskGrade.B, policy) == 0.0

    def test_the_shortfall_tells_the_officer_what_is_missing(self):
        # A borrower asking for more than the policy supports has to
        # be told by how much.
        borrower = a_borrower(
            industry=Industry.TECHNOLOGY,
            years_trading_numeric=6.0,
            financials=Financials(
                revenue=500_000,
                profit=100_000,
                total_assets=10_000_000,
                total_debt=100_000,
                interest_charged=20_000,
            ),
            requested_term_months=6,
            requested_amount=250_000,
        )
        policy = Policy(
            max_advance_rate=0.25,
            max_exposure_multiple=10.0,
            max_repayment_ratio=0.35,
        )
        result = score_borrower(borrower, policy)
        assert result.band is RiskBand.ACCEPT
        assert result.max_facility == pytest.approx(87_500)
        assert result.facility_shortfall == pytest.approx(162_500)


class TestMaximumFacility:
    def test_the_turnover_ceiling_applies(self):
        borrower = a_borrower(
            financials=Financials(revenue=100_000, total_assets=1_000_000)
        )
        policy = Policy(max_advance_rate=0.25, max_exposure_multiple=10.0)
        assert maximum_facility(borrower, RiskGrade.B, policy) == pytest.approx(
            25_000
        )

    def test_the_exposure_multiple_applies(self):
        borrower = a_borrower(
            financials=Financials(revenue=100_000, total_assets=1_000_000)
        )
        policy = Policy(max_advance_rate=1.0, max_exposure_multiple=0.5)
        assert maximum_facility(borrower, RiskGrade.B, policy) == pytest.approx(
            50_000
        )

    def test_the_exposure_ceiling_counts_what_the_bank_is_already_owed(self):
        # The bank's own exposure counts against the cap.
        borrower = a_borrower(
            financials=Financials(revenue=1_000_000, total_assets=1_000_000),
            existing_bank_exposure=400_000,
        )
        policy = Policy(max_advance_rate=1.0, max_exposure_multiple=0.5)
        assert maximum_facility(borrower, RiskGrade.B, policy) == pytest.approx(
            100_000
        )

    def test_other_lenders_debt_does_not_count_against_the_cap(self):
        # Suppliers and landlords are not this bank's exposure.
        borrower = a_borrower(
            financials=Financials(
                revenue=1_000_000, total_assets=1_000_000, total_debt=900_000
            ),
        )
        policy = Policy(max_advance_rate=1.0, max_exposure_multiple=0.5)
        assert maximum_facility(borrower, RiskGrade.B, policy) == pytest.approx(
            500_000
        )

    def test_a_borrower_with_no_exposure_headroom_is_declined(self):
        # Passing on the score but with no room to lend is a decline,
        # not an accept with conditions and a nil facility.
        borrower = a_borrower(
            financials=Financials(revenue=1_000_000, total_assets=1_000_000),
            existing_bank_exposure=600_000,
        )
        result = score_borrower(borrower)
        assert result.band is RiskBand.DECLINE
        assert result.max_facility == 0.0

    def test_a_decline_for_lack_of_room_does_not_blame_the_score(self):
        # The score is fine; the exposure cap is what stopped it. The
        # reason has to be the real one.
        borrower = a_borrower(
            industry=Industry.TECHNOLOGY,
            years_trading_numeric=8.0,
            financials=Financials(
                revenue=1_000_000,
                profit=150_000,
                total_assets=100_000,
                total_debt=50_000,
                interest_charged=10_000,
            ),
            existing_bank_exposure=600_000,
        )
        result = score_borrower(borrower)
        assert result.band is RiskBand.DECLINE
        assert result.score >= 250
        assert not any("below the minimum" in c for c in result.conditions)
        assert any("no room" in c for c in result.conditions)

    def test_the_asset_ceiling_applies(self):
        borrower = a_borrower(
            financials=Financials(revenue=10_000_000, total_assets=100_000)
        )
        policy = Policy(max_advance_rate=0.25, max_exposure_multiple=10.0)
        assert maximum_facility(borrower, RiskGrade.B, policy) == pytest.approx(
            25_000
        )

    def test_a_secured_grade_gets_a_smaller_ceiling(self):
        borrower = a_borrower(
            financials=Financials(revenue=10_000_000, total_assets=100_000)
        )
        policy = Policy(max_advance_rate=0.25, max_exposure_multiple=10.0)
        unsecured = maximum_facility(borrower, RiskGrade.B, policy)
        secured = maximum_facility(borrower, RiskGrade.D, policy)
        assert secured < unsecured

    def test_a_declined_borrower_gets_no_facility_at_all(self):
        borrower = a_borrower(
            financials=Financials(revenue=1_000_000, total_assets=1_000_000)
        )
        policy = Policy(max_advance_rate=0.25, max_exposure_multiple=10.0)
        assert maximum_facility(borrower, RiskGrade.F, policy, RiskBand.DECLINE) == 0.0


class TestScoreBorrower:
    def test_a_strong_borrower_is_accepted(self):
        result = score_borrower(a_strong_borrower())
        assert result.band is RiskBand.ACCEPT
        assert result.grade is RiskGrade.A
        assert result.score > 450

    def test_the_result_carries_the_factors(self):
        result = score_borrower(a_strong_borrower())
        assert len(result.factors) == 6
        assert result.score == sum(f.points for f in result.factors)

    def test_the_requested_amount_is_carried_through(self):
        result = score_borrower(a_strong_borrower(requested_amount=100_000))
        assert result.requested_amount == 100_000

    def test_a_shortfall_is_the_difference_between_the_request_and_the_limit(self):
        result = score_borrower(a_strong_borrower(requested_amount=5_000_000))
        assert result.facility_shortfall == pytest.approx(
            5_000_000 - result.max_facility
        )

    def test_a_declined_borrower_has_no_shortfall(self):
        # There is nothing to find when the application is not going
        # ahead.
        borrower = a_borrower(
            financials=Financials(revenue=100_000, total_assets=100_000, total_debt=99_000)
        )
        result = score_borrower(borrower)
        assert result.band is RiskBand.DECLINE
        assert result.facility_shortfall == 0.0
        assert result.max_facility == 0.0

    def test_the_sector_is_not_listed_as_a_reason(self):
        # Every borrower is in a sector. Calling it a weakness tells
        # the officer nothing.
        result = score_borrower(a_strong_borrower())
        assert not any("sector" in reason.lower() for reason in result.reasons)

    def test_a_weak_sector_alone_is_not_a_reason(self):
        # A borrower in a high risk sector who is strong on every
        # other factor has no weaknesses. The sector is why the score
        # is lower, not a finding about this borrower.
        #
        # The fixture isolates the rule: the sector is the only factor
        # scoring 45 or below, so if the sector were listed as a
        # reason, it would be the only reason there was.
        borrower = a_borrower(
            industry=Industry.CONSTRUCTION,
            years_trading_numeric=12.0,
            financials=Financials(
                revenue=1_000_000,
                profit=200_000,
                total_assets=800_000,
                total_debt=80_000,
                interest_charged=15_000,
                depreciation=40_000,
            ),
        )
        result = score_borrower(borrower)
        weak_factors = [
            f for f in result.factors if f.points <= 45 and f.factor != "sector"
        ]
        assert weak_factors == []
        assert result.reasons == ()

    def test_a_borrower_below_the_decline_threshold_is_told_so(self):
        # The policy has two thresholds for declining, and they mean
        # different things. A score below the decline threshold is an
        # outright decline; a score between the two is a business that
        # does not reach the minimum.
        policy = Policy(decline_score=180, minimum_score=250)
        assert band_for(170, RiskGrade.F, policy) is RiskBand.DECLINE
        assert band_for(200, RiskGrade.E, policy) is RiskBand.DECLINE

    def test_the_decline_threshold_changes_the_reason_given(self):
        # The same decision, but the officer is told which rule
        # stopped it.
        borrower = a_borrower(
            years_trading_numeric=0.5,
            financials=Financials(
                revenue=100_000,
                total_assets=100_000,
                total_debt=99_000,
                profit=1_000,
                interest_charged=50_000,
            ),
        )
        policy = Policy(decline_score=180, minimum_score=250)
        result = score_borrower(borrower, policy)
        assert result.band is RiskBand.DECLINE
        assert any("outright decline" in c for c in result.conditions)

    def test_the_decline_reason_quotes_the_policys_own_threshold(self):
        # The message has to name the threshold the policy actually
        # sets, because the officer has to be able to look it up.
        borrower = a_borrower(
            years_trading_numeric=0.5,
            financials=Financials(
                revenue=100_000,
                total_assets=100_000,
                total_debt=99_000,
                profit=1_000,
                interest_charged=50_000,
            ),
        )
        policy = Policy(decline_score=200, minimum_score=250)
        result = score_borrower(borrower, policy)
        assert any("below the 200 the policy" in c for c in result.conditions)
        assert not any("below the 180 the policy" in c for c in result.conditions)

    def test_the_decline_threshold_is_read_from_the_policy(self):
        # The policy's own number, not the built-in one. A bank that
        # declines anything under 220 has to decline it.
        policy = Policy(decline_score=220, minimum_score=250)
        assert band_for(210, RiskGrade.E, policy) is RiskBand.DECLINE
        assert band_for(230, RiskGrade.E, policy) is RiskBand.DECLINE

    def test_a_weak_factor_is_listed_as_a_reason(self):
        borrower = a_borrower(
            years_trading_numeric=0.5,
            financials=Financials(revenue=100_000, profit=1_000),
        )
        result = score_borrower(borrower)
        assert result.reasons
        assert "Trading for less than a year" in result.reasons

    def test_a_declined_borrower_is_told_what_would_have_to_change(self):
        borrower = a_borrower(
            previous_defaults=True,
            financials=Financials(
                revenue=100_000,
                total_assets=100_000,
                total_debt=99_000,
                profit=1_000,
                interest_charged=50_000,
            ),
        )
        result = score_borrower(borrower)
        assert result.band is RiskBand.DECLINE
        assert any("declined" in condition for condition in result.conditions)
        assert any("defaults" in condition for condition in result.conditions)

    def test_a_decline_does_not_ask_for_a_search_before_offering_a_facility(self):
        borrower = a_borrower(
            previous_defaults=True,
            financials=Financials(
                revenue=100_000,
                total_assets=100_000,
                total_debt=99_000,
                profit=1_000,
                interest_charged=50_000,
            ),
        )
        result = score_borrower(borrower)
        assert not any(
            "before the facility is offered" in condition
            for condition in result.conditions
        )

    def test_an_accepted_borrower_needs_security_at_grade_d(self):
        borrower = a_borrower(
            industry=Industry.CONSTRUCTION,
            financials=Financials(
                revenue=1_000_000,
                profit=80_000,
                total_assets=1_000_000,
                total_debt=700_000,
                interest_charged=60_000,
                depreciation=40_000,
            ),
            years_trading_numeric=4.0,
        )
        result = score_borrower(borrower)
        assert result.grade is RiskGrade.D
        assert result.band is RiskBand.ACCEPT_WITH_CONDITIONS
        assert any("secured" in condition for condition in result.conditions)

    def test_a_sole_trader_is_asked_for_a_personal_guarantee(self):
        # A sole trader has no shares and no company assets to charge.
        # Asking for a charge over business assets would be nonsense.
        borrower = a_borrower(
            is_sole_trader=True,
            years_trading_numeric=0.5,
            has_audited_accounts=False,
            has_cash_flow_statements=False,
            has_management_accounts=True,
            has_trade_references=False,
            financials=Financials(
                revenue=100_000,
                profit=20_000,
                total_assets=20_000,
                total_debt=6_000,
                interest_charged=1_800,
            ),
        )
        result = score_borrower(borrower)
        assert result.grade is RiskGrade.D
        assert any("personal guarantee" in c for c in result.conditions)
        assert not any("first charge" in c for c in result.conditions)

    def test_a_limited_company_is_asked_for_a_charge_over_its_assets(self):
        borrower = a_borrower(
            is_sole_trader=False,
            industry=Industry.CONSTRUCTION,
            financials=Financials(
                revenue=1_000_000,
                profit=80_000,
                total_assets=1_000_000,
                total_debt=700_000,
                interest_charged=60_000,
                depreciation=40_000,
            ),
            years_trading_numeric=4.0,
        )
        result = score_borrower(borrower)
        assert any("first charge" in c for c in result.conditions)

    def test_a_weak_c_grade_is_referred_to_a_credit_officer(self):
        borrower = a_borrower(
            industry=Industry.TECHNOLOGY,
            financials=Financials(
                revenue=1_000_000,
                profit=70_000,
                total_assets=1_000_000,
                total_debt=500_000,
                interest_charged=25_000,
                depreciation=20_000,
            ),
            years_trading_numeric=4.0,
        )
        result = score_borrower(borrower)
        assert result.grade is RiskGrade.C
        assert result.band is RiskBand.REFER
