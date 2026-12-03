"""The reports.

Four things a merchant wants to know about their bank account:

- what did it cost
- where did the money go
- would it be cheaper somewhere else
- what would the balance have to be for the account to pay for itself
"""

from __future__ import annotations

from .model import AccountAnalysis

WIDTH = 78


def _money(value: float) -> str:
    """Money with a thousands separator and two decimals."""
    return f"{value:,.2f}"


def _percent(value: float) -> str:
    """A rate as a percentage with two decimals."""
    return f"{value * 100:.2f}%"


def _rule(lines: list[str]) -> None:
    lines.append("  " + "-" * (WIDTH - 2))


def render_summary(analysis: AccountAnalysis) -> str:
    """What the account cost."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append(f"  WHAT THE ACCOUNT COST")
    lines.append("=" * WIDTH)
    lines.append("")
    lines.append(f"  {analysis.account_name}")
    lines.append(
        f"  {analysis.period_start.strftime('%d %b %Y')}"
        f" to {analysis.period_end.strftime('%d %b %Y')}"
        f"   ({analysis.days} days)"
    )
    lines.append("")

    lines.append("  THE NUMBERS")
    _rule(lines)
    lines.append(f"  {'Money in':<28}{_money(analysis.total_in):>22}")
    lines.append(f"  {'Money out':<28}{_money(analysis.total_out):>22}")
    lines.append(f"  {'Interest earned':<28}{_money(analysis.interest_earned):>22}")
    lines.append(f"  {'Fees paid':<28}{_money(analysis.fees_paid):>22}")
    lines.append("")
    lines.append(f"  {'NET COST OVER THE PERIOD':<28}{_money(analysis.net_cost):>22}")
    lines.append(f"  {'NET COST PER YEAR':<28}{_money(analysis.net_annualised_cost):>22}")
    lines.append("")
    lines.append(f"  {'Average balance':<28}{_money(analysis.average_balance):>22}")
    lines.append(f"  {'Lowest balance':<28}{_money(analysis.minimum_balance):>22}")
    lines.append(f"  {'Closing balance':<28}{_money(analysis.closing_balance):>22}")
    lines.append(f"  {'Cost per transaction':<28}{_money(analysis.cost_per_transaction):>22}")
    lines.append(f"  {'Effective cost rate':<28}{_percent(analysis.effective_rate):>22}")
    lines.append("")
    lines.append(
        f"  Tier {analysis.tier}, on {analysis.tier_transactions} transaction(s)."
    )

    lines.append("")
    lines.append("  THE VERDICT")
    _rule(lines)
    lines.extend(_verdict(analysis))

    return "\n".join(line.rstrip() for line in lines) + "\n"


def _verdict(analysis: AccountAnalysis) -> list[str]:
    """A sentence or two saying what the numbers mean."""
    lines: list[str] = []

    if analysis.net_annualised_cost > 0:
        lines.append(
            f"    This account costs {_money(analysis.net_annualised_cost)} a year, "
            "net of interest."
        )
    else:
        lines.append(
            f"    This account earns {_money(-analysis.net_annualised_cost)} a year, "
            "net of interest."
        )

    if analysis.minimum_balance < 0:
        lines.append(
            "    The balance went negative, and the account was overdrawn while it did."
        )

    biggest = max(analysis.fees, key=lambda f: f.amount, default=None)
    if biggest is not None and analysis.fees_paid > 0:
        share = biggest.amount / analysis.fees_paid
        lines.append(
            f"    {biggest.name} is the largest fee at {_money(biggest.amount)}, "
            f"which is {_percent(share)} of everything paid."
        )

    return lines


def render_fees(analysis: AccountAnalysis) -> str:
    """Where the money went, fee by fee."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  WHERE THE MONEY WENT")
    lines.append("=" * WIDTH)
    lines.append("")

    if not analysis.fees:
        lines.append("    No fees were charged.")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    lines.append(f"  {'FEE':<28}{'AMOUNT':>16}{'SHARE':>10}{'COUNT':>9}")
    _rule(lines)

    total = sum(fee.amount for fee in analysis.fees)
    for fee in sorted(analysis.fees, key=lambda f: -f.amount):
        share = fee.amount / total if total else 0.0
        count = f"{fee.count}" if fee.count else ""
        lines.append(
            f"  {fee.name:<28}{_money(fee.amount):>16}{_percent(share):>10}{count:>9}"
        )

    lines.append("")
    lines.append(f"  {'TOTAL':<28}{_money(total):>16}")

    lines.append("")
    lines.append("  WITHOUT THE FEES")
    _rule(lines)
    lines.append(
        f"  The interest alone would have earned "
        f"{_money(analysis.interest_without_fees)} over the period."
    )
    lines.append(
        f"  The fees took {_money(analysis.fees_paid)}, so the account cost "
        f"{_money(analysis.net_cost)} net."
    )
    if analysis.interest_without_fees > analysis.interest_earned:
        lines.append(
            f"  The bank paid {_money(analysis.interest_earned)} on the balance "
            f"that was left"
        )
        lines.append(
            f"  after the fees. With the fees left in, the balance would have "
            f"been"
        )
        lines.append(
            f"  higher, and the interest {_money(analysis.interest_without_fees)}."
        )
    if analysis.fees_paid > analysis.interest_earned:
        lines.append(
            "    The fees are worth more than the interest, so the account is "
            "costing money."
        )
    else:
        lines.append(
            "    The interest is worth more than the fees, so the account is "
            "paying for itself."
        )

    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_alternatives(
    current: AccountAnalysis, alternative: AccountAnalysis, saving: float
) -> str:
    """What the same activity would cost somewhere else."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  THE SAME ACTIVITY ON DIFFERENT TERMS")
    lines.append("=" * WIDTH)
    lines.append("")
    lines.append(
        f"  {'ACCOUNT':<24}{'FEES':>14}{'INTEREST':>14}{'NET A YEAR':>16}"
    )
    _rule(lines)

    for analysis in (current, alternative):
        lines.append(
            f"  {analysis.account_name:<24}"
            f"{_money(analysis.fees_paid):>14}"
            f"{_money(analysis.interest_earned):>14}"
            f"{_money(analysis.net_annualised_cost):>16}"
        )

    lines.append("")
    lines.append("  THE VERDICT")
    _rule(lines)
    if saving > 0:
        lines.append(
            f"    Moving to {alternative.account_name} would save "
            f"{_money(saving)} a year."
        )
    elif saving < 0:
        lines.append(
            f"    Moving to {alternative.account_name} would cost "
            f"{_money(-saving)} a year more."
        )
    else:
        lines.append(
            f"    {alternative.account_name} costs the same. It does not matter "
            "which one is used."
        )

    if current.tier != alternative.tier:
        lines.append(
            f"    The two accounts put the business in different tiers: "
            f"tier {current.tier} and tier {alternative.tier}."
        )

    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_balance(analysis: AccountAnalysis) -> str:
    """What the balance would have to be for the account to pay for itself."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  THE BALANCE THE ACCOUNT NEEDS")
    lines.append("=" * WIDTH)
    lines.append("")

    if analysis.breakeven_balance is None:
        lines.append(
            "    This account's cost does not depend on the balance, so there "
            "is no balance"
        )
        lines.append(
            "    that makes it cheaper. Moving the money does not help."
        )
        return "\n".join(line.rstrip() for line in lines) + "\n"

    lines.append(
        f"    At {_money(analysis.breakeven_balance)} the interest earned "
        "would exactly cover"
    )
    lines.append("    the fees. Above that, the account pays for itself.")
    lines.append("")
    lines.append(f"  {'Average balance held':<28}{_money(analysis.average_balance):>22}")
    lines.append(f"  {'Balance needed':<28}{_money(analysis.breakeven_balance):>22}")
    lines.append("")

    difference = analysis.breakeven_balance - analysis.average_balance
    if difference > 0:
        lines.append(
            f"    The average balance is {_money(difference)} short of the "
            "balance the"
        )
        lines.append(
            "    account needs. Holding that much more would cover the fees."
        )
    else:
        lines.append(
            f"    The average balance is {_money(-difference)} above the balance "
            "the account"
        )
        lines.append("    needs, so it is already paying for itself.")

    return "\n".join(line.rstrip() for line in lines) + "\n"
