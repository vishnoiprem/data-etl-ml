"""
calculate.py -- work out what a deal actually pays.

Four steps:

1. **Find the basis.** What the commission is calculated on. A
   policy that pays on total contract value and a policy that pays on
   first-year revenue give very different numbers on the same deal.
2. **Find the rate.** Which rate applies depends on the plan type
   and, for an accelerator, on how the period is going so far.
3. **Take the tax off.** The gross commission is not the money in
   your account.
4. **Work out the effective rate.** The take-home as a fraction of
   the basis. This is the number that lets you compare two
   commissions, and it is almost never the rate in the contract.
"""

from __future__ import annotations

from .model import (
    CommissionPolicy,
    CommissionPlan,
    CostStructure,
    Deal,
    DealStage,
    Payout,
    PayoutBasis,
)


def payout_basis_amount(deal: Deal, policy: CommissionPolicy) -> float:
    """The number the commission is calculated on."""
    if policy.payout_basis == PayoutBasis.FIRST_YEAR_REVENUE:
        return deal.first_year_revenue
    if policy.payout_basis == PayoutBasis.TOTAL_CONTRACT_VALUE:
        return deal.total_contract_value or deal.first_year_revenue
    if policy.payout_basis == PayoutBasis.GROSS_MARGIN:
        revenue = deal.total_contract_value or deal.first_year_revenue
        return revenue * deal.gross_margin
    if policy.payout_basis == PayoutBasis.NET_REVENUE:
        revenue = deal.total_contract_value or deal.first_year_revenue
        return revenue * deal.gross_margin
    return deal.first_year_revenue


def tier_rate(basis: float, policy: CommissionPolicy) -> float:
    """The rate for a deal, for a tiered plan.

    The tier with the highest threshold that the deal reaches wins.
    """
    if not policy.tiers:
        return policy.base_rate
    rate = policy.base_rate
    for tier in sorted(policy.tiers, key=lambda t: t.threshold):
        if basis >= tier.threshold:
            rate = tier.rate
    return rate


def rate_for(
    deal: Deal,
    policy: CommissionPolicy,
    period_attainment: float = 0.0,
) -> tuple[float, tuple[str, ...]]:
    """The rate that applies to a deal, and any notes about it.

    ``period_attainment`` is how the period is going so far -- the
    quota as a fraction. It only matters for an accelerator plan.
    """
    basis = payout_basis_amount(deal, policy)
    notes: list[str] = []

    if policy.plan_type == CommissionPlan.TIERED:
        return tier_rate(basis, policy), notes

    if policy.plan_type == CommissionPlan.ACCELERATOR:
        if period_attainment >= policy.accelerator_threshold:
            notes.append(
                f"accelerator: period is at {period_attainment:.0%} of target, "
                f"so the {policy.accelerator_rate:.0%} rate applies"
            )
            return policy.accelerator_rate, notes
        notes.append(
            f"no accelerator: period is at {period_attainment:.0%} of target, "
            f"needs {policy.accelerator_threshold:.0%}"
        )
        return policy.base_rate, notes

    if policy.plan_type == CommissionPlan.ON_TARGET:
        if period_attainment >= 1.0:
            notes.append("on-target rate: the quota is met")
            return policy.on_target_rate, notes
        notes.append("base rate: the quota is not yet met")
        return policy.base_rate, notes

    return policy.base_rate, notes


def calculate_payout(
    deal: Deal,
    policy: CommissionPolicy,
    costs: CostStructure | None = None,
    period_attainment: float = 0.0,
) -> Payout | None:
    """What one deal pays.

    Returns ``None`` for a deal that does not qualify. Only a won
    deal pays out; a deal in proposal is not commission.
    """
    if deal.stage != DealStage.WON:
        return None

    basis = payout_basis_amount(deal, policy)
    if basis <= 0:
        return None

    rate, notes = rate_for(deal, policy, period_attainment)
    gross = basis * rate

    tax = 0.0
    if costs is not None:
        tax = gross * costs.tax_rate

    take_home = gross - tax
    effective = take_home / basis if basis else 0.0

    return Payout(
        deal_id=deal.deal_id,
        basis_amount=basis,
        rate=rate,
        gross_commission=gross,
        take_home=take_home,
        effective_rate=effective,
        notes=tuple(notes),
    )


def calculate_all(
    deals: list[Deal],
    policy: CommissionPolicy,
    costs: CostStructure | None = None,
    period_attainment: float = 0.0,
) -> tuple[list[Payout], list[tuple[str, str]]]:
    """What every deal pays, and which ones did not qualify."""
    payouts: list[Payout] = []
    skipped: list[tuple[str, str]] = []

    for deal in deals:
        payout = calculate_payout(deal, policy, costs, period_attainment)
        if payout is None:
            if deal.stage == DealStage.WON:
                skipped.append((deal.deal_id, "no revenue on the deal"))
            else:
                skipped.append((deal.deal_id, f"still at {deal.stage.value}"))
            continue
        payouts.append(payout)

    return payouts, skipped


def effective_hourly_rate(
    gross_commission: float,
    costs: CostStructure,
    billable_hours: float,
    period_months: int = 1,
) -> float:
    """What a commission works out to per hour worked.

    This is the number that decides whether a commission plan is
    fair. A 10% commission that pays $5,000 for a month of evenings
    and weekends is not a good deal, whatever the percentage says.

    The costs taken off are the real ones:

    - Tax, because the gross is not yours.
    - Overhead, because somebody has to run the business.
    - Tooling, because you cannot work without it.
    - Bench cost, because the months you are not billing are
      paid for too.

    Only billable hours count in the denominator, because only
    billable hours can be sold. The non-billable hours are already
    in the overhead.

    ``period_months`` says how many months the commission covers.
    The costs are monthly, so they are multiplied out to cover the
    same period. Without this, an annual commission was divided by
    one month's hours, and the hourly rate came out twelve times too
    small -- a $31 an hour figure for a plan that was really paying
    $370.
    """
    if billable_hours <= 0:
        return 0.0

    net = gross_commission * (1 - costs.tax_rate)

    weeks = 52.0 / 12.0
    monthly_overhead = costs.overhead_per_week * weeks
    monthly_costs = monthly_overhead + costs.tooling_per_month + costs.bench_cost_per_month
    period_costs = monthly_costs * max(1, period_months)

    remaining = net - period_costs
    return remaining / (billable_hours * max(1, period_months))


def billable_hours_available(costs: CostStructure) -> float:
    """How many hours a month can actually be billed.

    Billable hours are what is left after the non-billable work:
    admin, training, internal meetings. Nobody bills 40 hours a
    week, and a rate calculated on 40 is a rate that flatters the
    plan.
    """
    total = costs.billable_hours_per_week + costs.non_billable_hours_per_week
    if total <= 0:
        return 0.0
    billable_share = costs.billable_hours_per_week / total
    weeks = 52.0 / 12.0
    return costs.billable_hours_per_week * billable_share * weeks


def break_even_rate(
    policy: CommissionPolicy,
    costs: CostStructure,
    target_take_home: float,
    expected_revenue: float = 0.0,
    period_months: int = 1,
) -> float:
    """The rate needed on the expected revenue to hit a take-home target.

    This is the rate you would have to negotiate to earn the same
    money on the same revenue, so it is the number to put on the
    table.

    ``expected_revenue`` is what you think you will close in the
    period. The rate needed is:

        gross = target + costs, all grossed up for tax
        rate  = gross / expected_revenue

    The costs are monthly and the target may be for a longer period,
    so they are scaled to match.

    The earlier version of this function divided the needed gross
    commission by the revenue that same gross commission would
    produce at the base rate -- which algebraically collapses back
    to the base rate, whatever the target was. It returned the same
    number every time and looked like it was working.
    """
    if expected_revenue <= 0:
        return 0.0

    weeks = 52.0 / 12.0
    monthly_overhead = costs.overhead_per_week * weeks
    monthly_costs = monthly_overhead + costs.tooling_per_month + costs.bench_cost_per_month
    period_costs = monthly_costs * max(1, period_months)

    # What the commission has to be worth before tax and costs.
    tax_rate = min(max(costs.tax_rate, 0.0), 0.999)
    needed_gross = (target_take_home + period_costs) / (1 - tax_rate)
    if needed_gross <= 0:
        return 0.0

    return needed_gross / expected_revenue
