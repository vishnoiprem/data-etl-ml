"""
report.py -- render the commission calculation.

The report leads with the take-home, not the gross. A commission
plan is quoted as "10% of the deal", and the report opens with what
that 10% is actually worth.
"""

from __future__ import annotations

from .calculate import billable_hours_available, effective_hourly_rate
from .model import CommissionPolicy, CommissionResult, CostStructure, Deal


def _rule(char: str = "=", width: int = 78) -> str:
    return char * width


def _money(amount: float, width: int = 12) -> str:
    """A currency amount, right-aligned.

    A negative amount is written as -$7, not $-7. The latter does not
    read as a currency amount and people misread it as a typo.

    The minus sign is outside the padded field so that a negative and
    a positive line up in the same column.
    """
    if amount < 0:
        return f"-${abs(amount):>{width - 1},.0f}"
    return f"${amount:>{width},.0f}"


def render_report(
    result: CommissionResult,
    policy: CommissionPolicy,
    costs: CostStructure,
    deals: list[Deal] | None = None,
) -> str:
    """Render the whole calculation."""
    lines: list[str] = []
    deal_by_id = {d.deal_id: d for d in (deals or [])}

    lines.append(_rule())
    lines.append("COMMISSION CALCULATION")
    lines.append(_rule())
    lines.append(f"Plan          : {policy.name} ({policy.plan_type.value})")
    lines.append(f"Pays on       : {policy.payout_basis.value}")
    lines.append(f"Headline rate : {policy.base_rate:.1%}")
    if policy.target:
        lines.append(f"Quota         : ${policy.target:,.0f}")
    lines.append(f"Deals won     : {len(result.payouts)}")
    lines.append("")

    lines.append(_rule("-"))
    lines.append("WHAT YOU TAKE HOME")
    lines.append(_rule("-"))
    lines.append(f"  Gross commission      {_money(result.total_gross)}")
    lines.append(f"  After tax             {_money(result.total_take_home)}")
    lines.append(f"  Effective rate        {result.effective_rate:>12.1%}")

    # The drop is measured against the rate that actually applied.
    # Comparing against the base rate produced a negative drop on a
    # tiered plan -- the base rate is the floor there, so the
    # "drop" came out as a bonus, which is nonsense.
    if result.payouts:
        applied = sum(p.rate for p in result.payouts) / len(result.payouts)
        if applied > 0:
            drop = (applied - result.effective_rate) / applied
            lines.append(f"  Average rate applied  {applied:>12.1%}")
            lines.append(f"  Drop from that rate   {drop:>12.0%}")
    lines.append("")

    hours = billable_hours_available(costs)
    if hours > 0:
        rate = effective_hourly_rate(
            result.total_gross, costs, hours, period_months=policy.period_months
        )
        lines.append(f"WHAT IT IS WORTH PER HOUR (over {policy.period_months} month(s))")
        lines.append(_rule("-"))
        lines.append(f"  Billable hours/month  {hours:>12.1f}")
        lines.append(f"  Billable hours/period {hours * policy.period_months:>12.1f}")
        lines.append(f"  Commission per hour   {_money(rate)}")
        seller_cost = costs.seller_cost_per_hour or costs.cost_rate_per_hour
        if seller_cost > 0:
            lines.append(f"  Loaded seller cost    {_money(seller_cost)}")
            lines.append(f"  Margin per hour       {_money(rate - seller_cost)}")
        if costs.cost_rate_per_hour > 0:
            lines.append(f"  Delivery cost/hour    ${costs.cost_rate_per_hour:>12,.0f}")
        lines.append("")

    if result.payouts:
        lines.append(_rule("-"))
        lines.append("EVERY DEAL")
        lines.append(_rule("-"))
        for payout in result.payouts:
            deal = deal_by_id.get(payout.deal_id)
            name = deal.name if deal else payout.deal_id
            company = deal.company if deal else ""
            lines.append(f"  {name}" + (f" -- {company}" if company else ""))
            lines.append(
                f"      basis ${payout.basis_amount:,.0f} x {payout.rate:.1%} "
                f"= ${payout.gross_commission:,.0f} gross, "
                f"${payout.take_home:,.0f} take-home"
            )
            for note in payout.notes:
                lines.append(f"      note: {note}")
            lines.append("")

    if result.skipped:
        lines.append(_rule("-"))
        lines.append("NOT PAID ON")
        lines.append(_rule("-"))
        for deal_id, reason in result.skipped:
            lines.append(f"  {deal_id}: {reason}")
        lines.append("")

    lines.append(_rule("-"))
    lines.append("ISSUES")
    lines.append(_rule("-"))
    if result.issues:
        for issue in result.issues:
            lines.append(f"  - {issue}")
    else:
        lines.append("  none")
    lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def render_summary(result: CommissionResult) -> str:
    """One line, for a log."""
    return (
        f"{len(result.payouts)} deal(s), ${result.total_gross:,.0f} gross, "
        f"${result.total_take_home:,.0f} take-home, "
        f"effective {result.effective_rate:.1%}"
    )
