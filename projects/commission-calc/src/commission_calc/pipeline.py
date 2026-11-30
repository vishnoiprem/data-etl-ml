"""
pipeline.py -- run the whole commission calculation.
"""

from __future__ import annotations

from .calculate import (
    billable_hours_available,
    calculate_all,
    effective_hourly_rate,
    payout_basis_amount,
)
from .model import CommissionPolicy, CommissionResult, CostStructure, Deal, DealStage


def run(
    deals: list[Deal],
    policy: CommissionPolicy,
    costs: CostStructure,
    period_attainment: float = 0.0,
) -> CommissionResult:
    """Work out what every deal pays, and what the plan is really worth."""
    payouts, skipped = calculate_all(deals, policy, costs, period_attainment)

    total_gross = sum(p.gross_commission for p in payouts)
    total_take_home = sum(p.take_home for p in payouts)
    total_basis = sum(p.basis_amount for p in payouts)

    result = CommissionResult(
        payouts=payouts,
        total_gross=total_gross,
        total_take_home=total_take_home,
        effective_rate=total_take_home / total_basis if total_basis else 0.0,
        target=policy.target,
        issues=[],
        skipped=skipped,
    )

    if policy.target > 0:
        result.attainment = total_gross / policy.target
        if result.attainment < 1.0:
            result.issues.append(
                f"quota is {result.attainment:.0%} met "
                f"(${total_gross:,.0f} of ${policy.target:,.0f})"
            )
    else:
        result.issues.append("no quota is set on this plan")

    # A plan whose effective rate is far below the applied rate is
    # worth flagging, because the headline is what people compare.
    # The comparison is against the rate that actually applied, not
    # the base rate -- for a tiered plan the base rate is the floor,
    # and comparing against it produced a negative "drop".
    if payouts:
        applied = sum(p.rate for p in payouts) / len(payouts)
        if applied > 0:
            drop = (applied - result.effective_rate) / applied
            if drop > 0.2:
                result.issues.append(
                    f"the effective rate is {result.effective_rate:.1%} against an "
                    f"applied rate of {applied:.1%} -- a {drop:.0%} drop from tax "
                    f"and costs"
                )

    hours = billable_hours_available(costs)
    if hours > 0 and total_gross > 0:
        rate = effective_hourly_rate(
            total_gross, costs, hours, period_months=policy.period_months
        )
        # The comparison is against the cost of the seller's time,
        # not the delivery cost. The commission pays for selling; the
        # delivery cost is what it costs to build the product, and
        # comparing the two says nothing about whether the plan is
        # fair.
        seller_cost = costs.seller_cost_per_hour or costs.cost_rate_per_hour
        if rate < seller_cost and seller_cost > 0:
            result.issues.append(
                f"the commission works out to {rate:,.0f} an hour against a "
                f"loaded seller cost of ${seller_cost:,.0f}"
            )

    return result
