#!/usr/bin/env python3
"""Run the demo: five commission plans, each a different trap.

Read the output. The numbers that look right are the ones worth
checking.
"""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from commission_plan import (  # noqa: E402
    Clawback,
    ClawbackType,
    CommissionPlan,
    Deal,
    DealStage,
    Guarantee,
    GuaranteeType,
    PlanType,
    RateBand,
    SellerCost,
    judge_plan,
)
from commission_plan.report import (  # noqa: E402
    render_plan,
    render_seller,
    render_summary,
)

D = Decimal


def deal(
    deal_id: str,
    name: str,
    company: str,
    booked: str,
    basis: str | None = None,
    seller: str = "Ana Ruiz",
    stage: DealStage = DealStage.WON,
    closed: bool = True,
) -> Deal:
    """One deal."""
    return Deal(
        deal_id=deal_id,
        name=name,
        company=company,
        stage=stage,
        booked_value=D(booked),
        basis_value=D(basis if basis is not None else booked),
        salesperson=seller,
        closed=closed,
    )


#: What an hour of each seller's time costs the business.
SELLER_COSTS = {
    "Ana Ruiz": SellerCost(
        hours_per_week=D("40"),
        weeks_in_period=D("13"),
        cost_per_hour=D("70"),
    ),
    "Ben Cole": SellerCost(
        hours_per_week=D("40"),
        weeks_in_period=D("13"),
        cost_per_hour=D("55"),
    ),
    "Cara Diaz": SellerCost(
        hours_per_week=D("40"),
        weeks_in_period=D("13"),
        cost_per_hour=D("62"),
    ),
    "Dan Fox": SellerCost(
        hours_per_week=D("40"),
        weeks_in_period=D("13"),
        cost_per_hour=D("48"),
    ),
    "Eve Grant": SellerCost(
        hours_per_week=D("40"),
        weeks_in_period=D("13"),
        cost_per_hour=D("75"),
    ),
}


# ---------------------------------------------------------------------------
# One. The plain case: a flat rate, no draw, quota met comfortably.
# ---------------------------------------------------------------------------

PLAIN_PLAN = CommissionPlan(
    name="Northgate flat plan",
    plan_type=PlanType.FLAT,
    quota=D("100000"),
    base_rate=D("0.06"),
    period_end="2026-12-31",
)

PLAIN_DEALS = [
    deal("D-1", "Analytics rollout", "Northgate Foods", "340000", seller="Ben Cole"),
    deal("D-2", "Warehouse pilot", "Northgate Foods", "145000", seller="Ben Cole"),
]


# ---------------------------------------------------------------------------
# Two. The draw trap: a salary draw that has to be repaid first.
# ---------------------------------------------------------------------------

DRAW_PLAN = CommissionPlan(
    name="Halcyon draw plan",
    plan_type=PlanType.FLAT,
    quota=D("150000"),
    base_rate=D("0.08"),
    guarantee=Guarantee(
        kind=GuaranteeType.SALARY_DRAW,
        amount=D("20000"),
        repaid=D("5000"),
    ),
    period_end="2026-12-31",
)

DRAW_DEALS = [
    deal("D-3", "Portal build", "Halcyon Foods", "90000", seller="Ana Ruiz"),
    deal("D-4", "Support retainer", "Halcyon Foods", "40000", seller="Ana Ruiz"),
]


# ---------------------------------------------------------------------------
# Three. The tier trap: a tiered plan that pays the top rate on
# everything once the tier is reached.
# ---------------------------------------------------------------------------

TIER_PLAN = CommissionPlan(
    name="Ridgeway tiered plan",
    plan_type=PlanType.TIERED,
    quota=D("100000"),
    base_rate=D("0.04"),
    accelerator_bands=(
        RateBand(threshold=D("1"), rate=D("0.08")),
        RateBand(threshold=D("2"), rate=D("0.12")),
    ),
    period_end="2026-12-31",
)

TIER_DEALS = [
    deal("D-5", "ERP migration", "Ridgeway Dental", "150000", seller="Cara Diaz"),
]


# ---------------------------------------------------------------------------
# Four. The quota trap: quota measured on booked value, commission paid
# on first-year revenue.
# ---------------------------------------------------------------------------

QUOTA_PLAN = CommissionPlan(
    name="Meridian quota plan",
    plan_type=PlanType.ON_TARGET,
    quota=D("200000"),
    base_rate=D("0.05"),
    on_target_rate=D("0.09"),
    period_end="2026-12-31",
)

QUOTA_DEALS = [
    deal("D-6", "Freight platform", "Meridian Freight", "250000", basis="120000", seller="Dan Fox"),
]


# ---------------------------------------------------------------------------
# Five. The clawback trap: a deal unwound after the commission was paid.
# ---------------------------------------------------------------------------

CLAWBACK_PLAN = CommissionPlan(
    name="Cobalt clawback plan",
    plan_type=PlanType.ACCELERATOR,
    quota=D("100000"),
    base_rate=D("0.05"),
    accelerator_bands=(
        RateBand(threshold=D("0"), rate=D("0.05")),
        RateBand(threshold=D("1"), rate=D("0.10")),
        RateBand(threshold=D("2"), rate=D("0.15")),
    ),
    clawback=Clawback(
        kind=ClawbackType.NEXT_PAYOUT,
        amount=D("6000"),
    ),
    period_end="2026-12-31",
)

CLAWBACK_DEALS = [
    deal("D-7", "Rebuild phase one", "Cobalt Health", "180000", seller="Eve Grant"),
    deal("D-8", "Rebuild phase two", "Cobalt Health", "60000", seller="Eve Grant"),
    deal(
        "D-9",
        "Data migration",
        "Cobalt Health",
        "90000",
        seller="Eve Grant",
        closed=False,
    ),
]



def show(title: str, plan: CommissionPlan, deals: list[Deal]) -> object:
    """Print the plan and the seller's position."""
    seller = deals[0].salesperson
    position = judge_plan(plan, deals, SELLER_COSTS[seller])
    print()
    print("=" * 60)
    print(title)
    print("=" * 60)
    print(render_plan(position))
    print()
    print(render_seller(position.positions[0]))
    return position


def main() -> int:
    """Run every scenario."""
    print()
    print("COMMISSION PLAN")
    print("=" * 60)
    print()
    print("Five plans, each a different trap. The plain one is here so")
    print("the other four mean something.")

    plain = show(
        "Northgate Foods -- the plain case",
        PLAIN_PLAN,
        PLAIN_DEALS,
    )
    draw = show(
        "Halcyon Foods -- the draw trap",
        DRAW_PLAN,
        DRAW_DEALS,
    )
    tier = show(
        "Ridgeway Dental -- the tier trap",
        TIER_PLAN,
        TIER_DEALS,
    )
    quota = show(
        "Meridian Freight -- the quota trap",
        QUOTA_PLAN,
        QUOTA_DEALS,
    )
    clawback = show(
        "Cobalt Health -- the clawback trap",
        CLAWBACK_PLAN,
        CLAWBACK_DEALS,
    )

    print()
    print()
    print(render_summary([plain, draw, tier, quota, clawback]))
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
