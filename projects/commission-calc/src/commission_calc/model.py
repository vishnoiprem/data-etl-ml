"""
model.py -- commissions, rates, and what a deal is actually worth.

The model for working out what a commission really pays.

The idea that drives the whole thing: a commission is a rate
*applied to a number*, and both the rate and the number are usually
quoted in a way that flatters the calculation. A 10% commission on a
$50,000 deal sounds like $5,000. It is not, once tax, tooling,
non-billable time and the cost of the bench are taken out.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from enum import Enum


class DealStage(str, Enum):
    """Where a deal is in the pipeline."""

    PROSPECT = "prospect"
    QUALIFIED = "qualified"
    DEMO = "demo"
    PROPOSAL = "proposal"
    NEGOTIATION = "negotiation"
    WON = "won"
    LOST = "lost"


class CommissionPlan(str, Enum):
    """How a commission is structured."""

    FLAT_RATE = "flat_rate"
    ON_TARGET = "on_target"
    ACCELERATOR = "accelerator"
    TIERED = "tiered"
    SPIFF = "spiff"


class PayoutBasis(str, Enum):
    """What the commission is calculated on."""

    FIRST_YEAR_REVENUE = "first_year_revenue"
    TOTAL_CONTRACT_VALUE = "total_contract_value"
    GROSS_MARGIN = "gross_margin"
    NET_REVENUE = "net_revenue"


@dataclass(frozen=True)
class CommissionTier:
    """One tier of a tiered plan.

    Attributes:
        threshold: The deal value at which this tier starts.
        rate: The commission rate for deals at or above the
            threshold.
    """

    threshold: float
    rate: float


@dataclass(frozen=True)
class CommissionPolicy:
    """The rules of a commission plan.

    Attributes:
        name: What the plan is called.
        plan_type: How it is structured.
        payout_basis: What it is calculated on.
        base_rate: The ordinary rate.
        on_target_rate: The rate once the quota is met.
        accelerator_threshold: The quota multiple at which the
            accelerator starts.
        accelerator_rate: The rate once the accelerator starts.
        tiers: The tiers, for a tiered plan.
        target: The quota, in payout-basis currency.
        period_months: How long the period is.
    """

    name: str
    plan_type: CommissionPlan = CommissionPlan.FLAT_RATE
    payout_basis: PayoutBasis = PayoutBasis.FIRST_YEAR_REVENUE
    base_rate: float = 0.0
    on_target_rate: float = 0.0
    accelerator_threshold: float = 1.0
    accelerator_rate: float = 0.0
    tiers: tuple[CommissionTier, ...] = ()
    target: float = 0.0
    period_months: int = 12

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("name cannot be empty")
        if self.period_months <= 0:
            raise ValueError("period_months must be positive")
        for tier in self.tiers:
            if not 0 <= tier.rate <= 1:
                raise ValueError("tier rate must be between 0 and 1")


@dataclass(frozen=True)
class Deal:
    """One deal.

    Attributes:
        deal_id: A stable identifier.
        name: What it is.
        company: Who it is with.
        stage: Where it is.
        first_year_revenue: What they will pay in year one.
        total_contract_value: What they will pay over the whole term.
        gross_margin: The margin on the deal, as a fraction.
        contract_months: How long the contract runs.
        expected_close_on: When it is expected to close.
        source: Where the deal came from.
        is_expansion: Whether it is an expansion of an existing
            customer.
    """

    deal_id: str
    name: str
    company: str = ""
    stage: DealStage = DealStage.PROSPECT
    first_year_revenue: float = 0.0
    total_contract_value: float = 0.0
    gross_margin: float = 0.8
    contract_months: int = 12
    expected_close_on: dt.date | None = None
    source: str = ""
    is_expansion: bool = False

    def __post_init__(self) -> None:
        if not self.deal_id.strip():
            raise ValueError("deal_id cannot be empty")
        if self.first_year_revenue < 0:
            raise ValueError("first_year_revenue cannot be negative")
        if not 0 <= self.gross_margin <= 1:
            raise ValueError("gross_margin must be between 0 and 1")


@dataclass(frozen=True)
class CostStructure:
    """What it costs the business to make the sale.

    Attributes:
        tax_rate: The tax rate applied to commission.
        non_billable_hours_per_week: Hours a week spent on
            non-billable work -- admin, training, internal meetings.
        billable_hours_per_week: Hours a week available for
            billable work.
        overhead_per_week: What the business costs to run per week.
        tooling_per_month: Software and tools per month.
        bench_cost_per_month: What it costs to keep someone on the
            bench who is not billing.
        cost_rate_per_hour: What one billable hour of *delivery*
            costs. This is the engineering cost of building the
            thing, and it is a different thing from what the
            salesperson costs to employ. Comparing a commission to
            it is a category error: the commission pays for selling,
            not for building.
        seller_cost_per_hour: What one hour of the seller's time
            costs the business, fully loaded. This is the right
            number to compare a commission against.
    """

    tax_rate: float = 0.0
    non_billable_hours_per_week: float = 0.0
    billable_hours_per_week: float = 40.0
    overhead_per_week: float = 0.0
    tooling_per_month: float = 0.0
    bench_cost_per_month: float = 0.0
    cost_rate_per_hour: float = 0.0
    seller_cost_per_hour: float = 0.0


@dataclass(frozen=True)
class Payout:
    """What one deal pays.

    Attributes:
        deal_id: Which deal.
        basis_amount: The number the commission was calculated on.
        rate: The rate that was applied.
        gross_commission: Before tax and costs.
        take_home: After tax.
        effective_rate: The take-home as a fraction of the basis.
        notes: Anything worth saying about this payout.
    """

    deal_id: str
    basis_amount: float = 0.0
    rate: float = 0.0
    gross_commission: float = 0.0
    take_home: float = 0.0
    effective_rate: float = 0.0
    notes: tuple[str, ...] = ()

    def as_dict(self) -> dict:
        """A JSON-friendly representation."""
        return {
            "deal_id": self.deal_id,
            "basis_amount": round(self.basis_amount, 2),
            "rate": round(self.rate, 4),
            "gross_commission": round(self.gross_commission, 2),
            "take_home": round(self.take_home, 2),
            "effective_rate": round(self.effective_rate, 4),
            "notes": list(self.notes),
        }


@dataclass
class CommissionResult:
    """The whole calculation.

    Attributes:
        payouts: One per qualifying deal.
        total_gross: Total before tax.
        total_take_home: Total after tax.
        effective_rate: The take-home as a fraction of the payout
            basis.
        target: The quota.
        attainment: What share of the quota was reached.
        issues: Things worth flagging.
        skipped: The deals that did not produce a payout, and why.
    """

    payouts: list[Payout] = field(default_factory=list)
    total_gross: float = 0.0
    total_take_home: float = 0.0
    effective_rate: float = 0.0
    target: float = 0.0
    attainment: float = 0.0
    issues: list[str] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)
