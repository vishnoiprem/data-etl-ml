"""
commission_calc -- what a commission is really worth.

The pipeline:

    deals + policy + costs -> payouts -> effective rate, hourly rate

The gross commission is the number everybody quotes. The take-home
is the number that decides whether the plan is fair, and the two are
rarely close.
"""

from .calculate import (
    billable_hours_available,
    break_even_rate,
    calculate_all,
    calculate_payout,
    effective_hourly_rate,
    payout_basis_amount,
    rate_for,
    tier_rate,
)
from .model import (
    CommissionPolicy,
    CommissionPlan,
    CommissionResult,
    CommissionTier,
    CostStructure,
    Deal,
    DealStage,
    Payout,
    PayoutBasis,
)
from .pipeline import run
from .report import render_report, render_summary

__version__ = "0.1.0"

__all__ = [
    "CommissionPolicy",
    "CommissionPlan",
    "CommissionResult",
    "CommissionTier",
    "CostStructure",
    "Deal",
    "DealStage",
    "Payout",
    "PayoutBasis",
    "billable_hours_available",
    "break_even_rate",
    "calculate_all",
    "calculate_payout",
    "effective_hourly_rate",
    "payout_basis_amount",
    "rate_for",
    "render_report",
    "render_summary",
    "run",
    "tier_rate",
]
