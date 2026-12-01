"""Work out what a licence true-up is worth, and whether to chase it.

A true-up is the moment the bill catches up with reality. The customer
bought a number of seats on a term; a period later they are using a
different number, and somebody has to work out what the difference is
worth and who has to be asked for it.

The model holds what the contract says and what the telemetry says.
The engine decides what the difference is worth and what should
happen to it.
"""

from __future__ import annotations

from .engine import (
    OverageLine,
    PortfolioPosition,
    SeatAnalysis,
    TrueUpPosition,
    analyse_usage,
    judge_account,
    judge_portfolio,
    overage_share,
)
from .model import (
    CENT,
    Account,
    BillingBasis,
    Commitment,
    Policy,
    PriceBand,
    TrueUpKind,
    Usage,
    UsageSource,
)

__all__ = [
    "CENT",
    "Account",
    "BillingBasis",
    "Commitment",
    "OverageLine",
    "Policy",
    "PortfolioPosition",
    "PriceBand",
    "SeatAnalysis",
    "TrueUpKind",
    "TrueUpPosition",
    "Usage",
    "UsageSource",
    "analyse_usage",
    "judge_account",
    "judge_portfolio",
    "overage_share",
]
