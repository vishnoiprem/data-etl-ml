"""Commission plan: what the plan pays, what the seller owes back, and
what the plan actually rewards.

The obvious implementation of a commission plan adds up the deals and
multiplies by the rate. This one reads the whole plan: the draw, the
clawback, the quota, and what the plan rewards as well as what it pays.
"""

from .engine import (
    BandApplication,
    PlanPosition,
    SellerPosition,
    _behaviour,
    _draw_taken,
    _gross_commission,
    _money,
    judge_plan,
    judge_seller,
    realised_cost_of_time,
)
from .model import (
    CENT,
    Clawback,
    ClawbackType,
    CommissionPlan,
    Deal,
    DealStage,
    Guarantee,
    GuaranteeType,
    PlanType,
    RateBand,
    RateCard,
    SellerCost,
)

__all__ = [
    "CENT",
    "BandApplication",
    "Clawback",
    "ClawbackType",
    "CommissionPlan",
    "Deal",
    "DealStage",
    "Guarantee",
    "GuaranteeType",
    "PlanPosition",
    "PlanType",
    "RateBand",
    "RateCard",
    "SellerCost",
    "SellerPosition",
    "_behaviour",
    "_draw_taken",
    "_gross_commission",
    "_money",
    "judge_plan",
    "judge_seller",
    "realised_cost_of_time",
]
