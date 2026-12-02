"""The data model: the ratios, the enums and the validation."""

from __future__ import annotations

import pytest

from credit_scoring_model import (
    Borrower,
    Financials,
    Industry,
    Policy,
    RiskGrade,
    Scorecard,
    ScorecardBand,
    SectorRisk,
    YearsTrading,
)
from credit_scoring_model.model import CategoryBand


def a_borrower(**kwargs) -> Borrower:
    defaults = dict(company_id="SME-001", trading_name="Test Company")
    defaults.update(kwargs)
    return Borrower(**defaults)


class TestFinancials:
    def test_gross_margin_is_profit_over_revenue(self):
        financials = Financials(revenue=200_000, profit=40_000)
        assert financials.gross_margin == pytest.approx(0.20)

    def test_gross_margin_of_no_revenue_is_zero(self):
        assert Financials().gross_margin == 0.0

    def test_debt_to_assets(self):
        financials = Financials(total_assets=500_000, total_debt=250_000)
        assert financials.debt_to_assets == pytest.approx(0.5)

    def test_debt_to_assets_of_no_assets_is_zero(self):
        assert Financials(total_debt=100_000).debt_to_assets == 0.0

    def test_interest_cover_adds_back_depreciation(self):
        financials = Financials(
            profit=100_000, depreciation=40_000, interest_charged=20_000
        )
        assert financials.interest_cover == pytest.approx(7.0)

    def test_interest_cover_of_no_interest_is_unlimited(self):
        # A company with no debt is not a company with no cover.
        financials = Financials(profit=50_000, interest_charged=0)
        assert financials.interest_cover == float("inf")

    def test_interest_cover_of_no_earnings_is_zero(self):
        financials = Financials(profit=0, depreciation=0, interest_charged=10_000)
        assert financials.interest_cover == 0.0

    def test_negative_financials_are_rejected(self):
        with pytest.raises(ValueError, match="revenue cannot be negative"):
            Financials(revenue=-1)

    def test_negative_profit_is_rejected(self):
        with pytest.raises(ValueError, match="profit cannot be negative"):
            Financials(profit=-1)


class TestBorrower:
    def test_industry_is_coerced_to_the_enum(self):
        borrower = a_borrower(industry="technology")
        assert borrower.industry is Industry.TECHNOLOGY

    def test_years_trading_is_coerced_to_the_enum(self):
        borrower = a_borrower(years_trading="over_ten")
        assert borrower.years_trading is YearsTrading.OVER_TEN

    def test_empty_company_id_is_rejected(self):
        with pytest.raises(ValueError, match="company_id cannot be empty"):
            a_borrower(company_id="   ")

    def test_empty_trading_name_is_rejected(self):
        with pytest.raises(ValueError, match="trading_name cannot be empty"):
            a_borrower(trading_name="")

    def test_negative_request_is_rejected(self):
        with pytest.raises(ValueError, match="requested amount cannot be negative"):
            a_borrower(requested_amount=-1)

    def test_non_positive_term_is_rejected(self):
        with pytest.raises(ValueError, match="requested term must be positive"):
            a_borrower(requested_term_months=0)


class TestRiskGrade:
    def test_ranks_run_from_a_to_f(self):
        assert RiskGrade.A.rank == 0
        assert RiskGrade.F.rank == 5

    def test_d_and_worse_require_security(self):
        assert RiskGrade.C.requires_security is False
        assert RiskGrade.D.requires_security is True
        assert RiskGrade.F.requires_security is True

    def test_labels_are_upper_case(self):
        assert RiskGrade.B.label == "B"


class TestSectorRisk:
    def test_rank_orders_the_sectors(self):
        assert SectorRisk.LOW.rank == 0
        assert SectorRisk.MEDIUM.rank == 1
        assert SectorRisk.HIGH.rank == 2


class TestScorecardBand:
    def test_a_backwards_band_is_rejected(self):
        with pytest.raises(ValueError, match="runs backwards"):
            ScorecardBand(name="x", low=1.0, high=0.5, points=10, description="d")

    def test_an_empty_band_is_rejected(self):
        # Two identical bounds is a band that cannot be looked up.
        with pytest.raises(ValueError, match="the band is empty"):
            ScorecardBand(name="x", low=1.0, high=1.0, points=10, description="d")


class TestCategoryBand:
    def test_a_category_band_needs_a_description(self):
        with pytest.raises(ValueError, match="every band needs a description"):
            CategoryBand(key="low", points=80, description="")


class TestScorecard:
    def test_a_factor_needs_at_least_one_band(self):
        with pytest.raises(ValueError, match="needs at least one band"):
            Scorecard(bands={"leverage": ()})

    def test_a_numeric_band_needs_a_description(self):
        with pytest.raises(ValueError, match="every band needs a description"):
            Scorecard(
                bands={
                    "leverage": (ScorecardBand("leverage", 0.0, 0.5, 65, ""),)
                }
            )

    def test_a_category_band_needs_a_description(self):
        with pytest.raises(ValueError, match="every band needs a description"):
            Scorecard(categories={"sector": (CategoryBand("low", 80, ""),)})


class TestPolicy:
    def test_decline_score_must_be_below_the_minimum(self):
        with pytest.raises(ValueError, match="decline score must be below"):
            Policy(decline_score=300, minimum_score=250)

    def test_minimum_score_must_not_exceed_the_referral_score(self):
        with pytest.raises(ValueError, match="must not exceed the referral score"):
            Policy(minimum_score=400, refer_score=320)

    def test_advance_rate_must_be_in_range(self):
        with pytest.raises(ValueError, match="advance rate must be"):
            Policy(max_advance_rate=0)
        with pytest.raises(ValueError, match="advance rate must be"):
            Policy(max_advance_rate=1.5)

    def test_exposure_multiple_must_be_positive(self):
        with pytest.raises(ValueError, match="exposure multiple must be positive"):
            Policy(max_exposure_multiple=0)
