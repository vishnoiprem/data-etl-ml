"""Shared fixtures for the commission calculator tests."""

from __future__ import annotations

import datetime as dt

import pytest

from commission_calc import (
    CommissionPolicy,
    CommissionPlan,
    CommissionTier,
    CostStructure,
    Deal,
    DealStage,
    PayoutBasis,
)


@pytest.fixture
def flat_policy() -> CommissionPolicy:
    """A plain flat-rate plan on first-year revenue."""
    return CommissionPolicy(
        name="FY26 Q4 Sales",
        plan_type=CommissionPlan.FLAT_RATE,
        payout_basis=PayoutBasis.FIRST_YEAR_REVENUE,
        base_rate=0.10,
        target=25_000,
        period_months=3,
    )


@pytest.fixture
def tcv_policy() -> CommissionPolicy:
    """A plan that pays on the whole contract, not just year one."""
    return CommissionPolicy(
        name="TCV plan",
        plan_type=CommissionPlan.FLAT_RATE,
        payout_basis=PayoutBasis.TOTAL_CONTRACT_VALUE,
        base_rate=0.05,
        target=0.0,
        period_months=3,
    )


@pytest.fixture
def tiered_policy() -> CommissionPolicy:
    """A tiered plan with three steps."""
    return CommissionPolicy(
        name="Tiered",
        plan_type=CommissionPlan.TIERED,
        payout_basis=PayoutBasis.FIRST_YEAR_REVENUE,
        base_rate=0.06,
        tiers=(
            CommissionTier(threshold=0, rate=0.06),
            CommissionTier(threshold=50_000, rate=0.09),
            CommissionTier(threshold=100_000, rate=0.12),
        ),
        target=0.0,
        period_months=3,
    )


@pytest.fixture
def costs() -> CostStructure:
    """A realistic cost structure for a one-person sales side."""
    return CostStructure(
        tax_rate=0.30,
        non_billable_hours_per_week=12,
        billable_hours_per_week=28,
        overhead_per_week=420,
        tooling_per_month=180,
        bench_cost_per_month=1_400,
        cost_rate_per_hour=85,
        seller_cost_per_hour=95,
    )


@pytest.fixture
def won_deal() -> Deal:
    """A won deal."""
    return Deal(
        deal_id="D-101",
        name="Northwind migration",
        company="Northwind",
        stage=DealStage.WON,
        first_year_revenue=120_000,
        total_contract_value=360_000,
        gross_margin=0.78,
        contract_months=36,
        expected_close_on=dt.date(2026, 9, 30),
        source="inbound",
    )


@pytest.fixture
def small_won_deal() -> Deal:
    """A won deal too small to reach the first tier."""
    return Deal(
        deal_id="D-103",
        name="Fabrikam renewal",
        company="Fabrikam",
        stage=DealStage.WON,
        first_year_revenue=30_000,
        total_contract_value=30_000,
        gross_margin=0.75,
        contract_months=12,
        is_expansion=True,
    )


@pytest.fixture
def open_deal() -> Deal:
    """A deal that has not closed."""
    return Deal(
        deal_id="D-104",
        name="Adventure Works pilot",
        company="Adventure Works",
        stage=DealStage.NEGOTIATION,
        first_year_revenue=90_000,
        total_contract_value=180_000,
        gross_margin=0.80,
    )


@pytest.fixture
def lost_deal() -> Deal:
    """A deal that was lost."""
    return Deal(
        deal_id="D-105",
        name="Tailspin rollout",
        company="Tailspin",
        stage=DealStage.LOST,
        first_year_revenue=55_000,
        total_contract_value=110_000,
    )


@pytest.fixture
def deals(won_deal, small_won_deal, open_deal, lost_deal) -> list[Deal]:
    """The whole demo pipeline."""
    return [won_deal, small_won_deal, open_deal, lost_deal]
