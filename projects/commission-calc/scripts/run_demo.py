#!/usr/bin/env python3
"""
run_demo.py -- work out what a commission plan is really worth.

Run it:

    python scripts/run_demo.py
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from commission_calc import (  # noqa: E402
    CommissionPolicy,
    CommissionPlan,
    CommissionTier,
    CostStructure,
    Deal,
    DealStage,
    PayoutBasis,
    billable_hours_available,
    break_even_rate,
    render_report,
    render_summary,
    run,
)

#: The demo is one quarter of selling, so the plan is a quarterly
#: plan. A 12-month plan over a quarter's deals would show the
#: annual costs against the quarterly commission, and the hourly
#: rate would come out negative for no good reason.
POLICY = CommissionPolicy(
    name="FY26 Q4 Sales",
    plan_type=CommissionPlan.FLAT_RATE,
    payout_basis=PayoutBasis.FIRST_YEAR_REVENUE,
    base_rate=0.10,
    target=25_000,
    period_months=3,
)

#: The costs of running the sales side. The overhead is a shared
#: pool spread across the team, so it is per person per week. It is
#: the largest single deduction and the one most often left out of a
#: commission conversation.
COSTS = CostStructure(
    tax_rate=0.30,
    non_billable_hours_per_week=12,
    billable_hours_per_week=28,
    overhead_per_week=420,
    tooling_per_month=180,
    bench_cost_per_month=1_400,
    cost_rate_per_hour=85,
    seller_cost_per_hour=95,
)

DEALS = [
    Deal(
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
    ),
    Deal(
        deal_id="D-102",
        name="Contoso platform",
        company="Contoso",
        stage=DealStage.WON,
        first_year_revenue=65_000,
        total_contract_value=130_000,
        gross_margin=0.82,
        contract_months=24,
        expected_close_on=dt.date(2026, 11, 14),
        source="outbound",
    ),
    Deal(
        deal_id="D-103",
        name="Fabrikam renewal",
        company="Fabrikam",
        stage=DealStage.WON,
        first_year_revenue=30_000,
        total_contract_value=30_000,
        gross_margin=0.75,
        contract_months=12,
        expected_close_on=dt.date(2026, 11, 20),
        is_expansion=True,
    ),
    Deal(
        deal_id="D-104",
        name="Adventure Works pilot",
        company="Adventure Works",
        stage=DealStage.NEGOTIATION,
        first_year_revenue=90_000,
        total_contract_value=180_000,
        gross_margin=0.80,
    ),
    Deal(
        deal_id="D-105",
        name="Tailspin rollout",
        company="Tailspin",
        stage=DealStage.LOST,
        first_year_revenue=55_000,
        total_contract_value=110_000,
    ),
]


def main() -> int:
    result = run(DEALS, POLICY, COSTS, period_attainment=0.86)
    print(render_report(result, POLICY, COSTS, DEALS))
    print(render_summary(result))

    print()
    print("THE SAME QUOTA ON A TIERED PLAN")
    print("=" * 78)
    tiered = CommissionPolicy(
        name="FY26 Q4 Sales (tiered)",
        plan_type=CommissionPlan.TIERED,
        payout_basis=PayoutBasis.FIRST_YEAR_REVENUE,
        base_rate=0.06,
        tiers=(
            CommissionTier(threshold=0, rate=0.06),
            CommissionTier(threshold=50_000, rate=0.09),
            CommissionTier(threshold=100_000, rate=0.12),
        ),
        target=25_000,
        period_months=3,
    )
    tiered_result = run(DEALS, tiered, COSTS, period_attainment=0.86)
    print(render_report(tiered_result, tiered, COSTS, DEALS))

    # The question the whole thing exists to answer: what rate
    # would you need on the revenue you expect to close to earn the
    # same money after tax and costs?
    print()
    print("WHAT RATE WOULD YOU NEED")
    print("=" * 78)
    expected = sum(d.first_year_revenue for d in DEALS if d.stage == DealStage.WON)
    hours = billable_hours_available(COSTS)
    target = round(hours * 3 * 60)  # $60 an hour for three months of selling
    needed = break_even_rate(
        POLICY,
        COSTS,
        target_take_home=target,
        expected_revenue=expected,
        period_months=3,
    )
    print(f"  Expected revenue      ${expected:>12,.0f}")
    print(f"  Take-home wanted      ${target:>12,.0f}")
    print(f"  Rate needed           {needed:>12.1%}")
    print(f"  Rate on the plan      {POLICY.base_rate:>12.1%}")
    if needed > POLICY.base_rate:
        print()
        print(f"  The plan pays {POLICY.base_rate:.1%}. Earning ${target:,.0f} on this")
        print(f"  revenue needs {needed:.1%}. The gap is the negotiation.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
