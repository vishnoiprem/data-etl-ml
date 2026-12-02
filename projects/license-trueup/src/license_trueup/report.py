"""What the business sees: the account, the book, and what needs a decision.

The engine decides; this module shows the decision, the evidence for
it, and the thing that matters most. Nothing here computes anything
that the engine has not already computed.
"""

from __future__ import annotations

from decimal import Decimal

from .engine import PortfolioPosition, TrueUpPosition

#: The width of a table cell.
WIDTH = 22


def _money(amount: Decimal) -> str:
    """An amount of money, with the sign inside the dollar.

    A negative amount is ``-$1,000.00``, not ``$-1,000.00``. The
    second one reads as a typo and the first one reads as a number.
    """
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


def _percent(fraction: Decimal) -> str:
    """A fraction as a percentage."""
    return f"{fraction * 100:.1f}%"


def _cell(text: str, width: int = WIDTH) -> str:
    """A cell of a table, truncated to fit."""
    text = str(text)
    if len(text) <= width:
        return text.ljust(width)
    return text[: width - 1] + "…"


def _label(text: str, width: int = 18) -> str:
    """A left-hand label, padded."""
    return text.ljust(width)


def _bar(value: Decimal, scale: Decimal, width: int = 20) -> str:
    """A bar of ``width`` characters for a value against a scale."""
    if scale <= 0:
        return " " * width
    filled = int(min(value / scale, Decimal("1")) * width)
    return "█" * filled + " " * (width - filled)


def render_account(position: TrueUpPosition) -> str:
    """The true-up on one account."""
    account = position.account
    commitment = account.commitment
    analysis = position.analysis

    lines: list[str] = []
    lines.append(f"ACCOUNT: {account.name}")
    lines.append("=" * 60)
    lines.append("")
    lines.append(f"  {_label('basis')}  {account.billing_basis.value}")
    lines.append(f"  {_label('committed')}  {commitment.seats} seats")
    lines.append(f"  {_label('grace')}  {commitment.grace_seats} seats")
    lines.append(f"  {_label('count source')}  {analysis.source.value}")
    lines.append(f"  {_label('count, raw')}  {analysis.raw_seats}")
    lines.append(f"  {_label('peak concurrent')}  {analysis.peak_seats}")
    lines.append(f"  {_label('count, adjusted')}  {analysis.adjusted_seats}")
    lines.append(f"  {_label('billable seats')}  {position.billable_seats}")
    lines.append(f"  {_label('overage seats')}  {position.overage_seats}")
    lines.append("")

    lines.append("THE OVERAGE")
    lines.append(f"  {_label('gross')}  {_money(position.gross_overage)}")
    lines.append(f"  {_label('churn discount')}  {_money(position.churn_discount)}")
    lines.append(f"  {_label('net value')}  {_money(position.net_value)}")
    lines.append(f"  {_label('overage share')}  {_percent(position.overage_share)}")
    lines.append(f"  {_label('payable')}  {_money(position.payable)}")
    lines.append(f"  {_label('window')}  {position.days_to_close} day(s) left")
    lines.append("")

    if position.lines:
        lines.append("LINES")
        for line in position.lines:
            lines.append(
                f"    {_cell(line.description, 16)}"
                f"{_cell(str(line.seats) + ' seats', 12)}"
                f"{_cell(_money(line.rate), 14)}"
                f"{_money(line.amount):>14}"
            )
        lines.append("")

    lines.append(f"DECISION: {position.action.upper()}")
    lines.append("")
    lines.append("WHY")
    for reason in position.reasons:
        lines.append(f"  - {reason}")
    lines.append("")
    return "\n".join(lines)


def render_account_list(positions: tuple[TrueUpPosition, ...]) -> str:
    """The book, one line per account."""
    lines: list[str] = []
    lines.append("ACCOUNT LIST")
    lines.append("=" * 60)
    lines.append("")
    header = (
        f"  {_cell('account', 22)}{_cell('action', 14)}"
        f"{_cell('overage', 14)}{_cell('payable', 14)}"
    )
    lines.append(header)
    for position in positions:
        lines.append(
            f"  {_cell(position.account.name, 22)}"
            f"{_cell(position.action, 14)}"
            f"{_cell(_money(position.gross_overage), 14)}"
            f"{_cell(_money(position.payable), 14)}"
        )
    lines.append("")
    return "\n".join(lines)


def render_summary(portfolio: PortfolioPosition) -> str:
    """The whole book, and what needs a decision."""
    lines: list[str] = []
    lines.append("SUMMARY")
    lines.append("=" * 60)
    lines.append("")
    lines.append(f"  {_label('accounts', 20)}  {len(portfolio.positions)}")
    lines.append(f"  {_label('overage, gross', 20)}  {_money(portfolio.total_gross)}")
    lines.append(f"  {_label('to bill', 20)}  {_money(portfolio.total_payable)}")
    lines.append(f"  {_label('absorbed', 20)}  {_money(portfolio.total_absorbed)}")
    lines.append(f"  {_label('not billable', 20)}  {_money(portfolio.total_written_off)}")
    lines.append(f"  {_label('revenue at risk', 20)}  {_money(portfolio.total_churn_discount)}")
    lines.append(f"  {_label('net value', 20)}  {_money(portfolio.total_net_value)}")
    lines.append("")

    problems: list[str] = []
    for position in portfolio.positions:
        if position.action in ("escalate", "renegotiate", "verify", "write-off"):
            problems.append(
                f"{position.account.name}: {position.action} -- "
                f"{position.reasons[-1] if position.reasons else 'no reason given'}"
            )

    if problems:
        lines.append(f"  WARNING: {len(problems)} thing(s) need a decision:")
        for problem in problems:
            lines.append(f"    - {problem}")
    else:
        lines.append("  nothing needs a decision")

    lines.append("")
    return "\n".join(lines)
