"""What the finance team actually reads.

A report that says a figure is worth acting on must show the figure.
A report that shows a figure must not contradict itself. These tests
hold the report to both.

Three numbers go on the page for the book, and they are not the same
number, so they must never be printed in the same column:

- **The cash the book sends out over the year.** What leaves the bank.
- **The peak of the working capital.** The most tied up at once.
- **The average of the working capital.** What a balance sheet carries.

And for each order, two more that are not the same number either:

- **What the move is worth for one occurrence.** One invoice moved.
- **What the move is worth a year.** The purchase counted as many
  times as it comes round.
"""

from __future__ import annotations

from .model import Outcome, Plan, Pull

LINE = "=" * 78
RULE = "-" * 76


def _money(value: float) -> str:
    """A money figure, with its sign if it has one."""
    return f"{value:,.2f}"


def _percent(value: float) -> str:
    """A rate per year, as a percentage."""
    return f"{value * 100:.2f}%"


def _outcome_label(outcome: Outcome) -> str:
    """The verdict, in the words that go on the page."""
    if outcome is Outcome.PULL_FORWARD:
        return "PAY EARLY"
    if outcome is Outcome.PUSH_BACK:
        return "PAY LATE"
    if outcome is Outcome.TOO_BIG:
        return "TOO BIG TO MOVE"
    return "LEAVE IT"


def render_plan(plan: Plan) -> str:
    """The whole book, on the page."""
    lines: list[str] = []
    lines.append(LINE)
    lines.append("  THE BOOK OF PURCHASE ORDERS")
    lines.append(LINE)
    lines.append("")

    lines.append("  THE NUMBERS")
    lines.append(f"  {RULE}")
    lines.append(f"  Orders in the book                     {len(plan.pulls):>12}")
    lines.append(f"  The cash it sends out a year            {_money(plan.total_outflow):>12}")
    lines.append(
        f"  The most tied up at once                "
        f"{_money(plan.peak_working_capital):>12}"
    )
    lines.append(
        f"  On                                    "
        f"{plan.peak_date.isoformat():>12}"
    )
    lines.append(
        f"  The average tied up                    "
        f"{_money(plan.average_working_capital):>12}"
    )
    lines.append(
        f"  The heaviest single day                 "
        f"{_money(plan.peak_payment):>12}"
    )
    lines.append(
        f"  On                                    "
        f"{plan.peak_payment_day.isoformat():>12}"
    )
    lines.append(
        f"  The cash the business has in hand       "
        f"{_money(plan.funding.available_cash):>12}"
    )
    lines.append(
        f"  The spare cash at the tightest point    "
        f"{_money(plan.lowest_balance):>12}"
    )
    lines.append(
        f"  On                                    "
        f"{plan.lowest_date.isoformat():>12}"
    )
    lines.append(
        f"  The business's own money costs         "
        f"{_percent(_cost_of_money(plan)):>12}"
    )
    lines.append("")

    lines.append("  THE VERDICT")
    lines.append(f"  {RULE}")
    for line in _wrap(plan.reason, 66):
        lines.append(f"    {line}")
    lines.append("")

    worth = plan.worth_moving
    if worth:
        lines.append("  WHAT TO MOVE")
        lines.append(f"  {RULE}")
        lines.append("  ORDER           SUPPLIER               TERMS        WORTH A YEAR")
        lines.append("  " + "-" * 70)
        for pull in worth:
            lines.append(
                f"  {pull.order.order_id:<14} {pull.order.supplier_name:<21} "
                f"{pull.order.as_text():<13} {_money(pull.annual_value):>12}"
            )
        lines.append("")
        lines.append(
            "    Ordered by what the move is worth a year, counting each purchase"
        )
        lines.append("    as many times as it comes round.")
        lines.append("")

    lines.append("  EVERY ORDER")
    lines.append(f"  {RULE}")
    lines.append(
        "  ORDER           SUPPLIER               TERMS        A YEAR      WORTH A YEAR"
    )
    lines.append("  " + "-" * 74)
    for pull in plan.pulls:
        lines.append(
            f"  {pull.order.order_id:<14} {pull.order.supplier_name:<21} "
            f"{pull.order.as_text():<13} "
            f"{pull.order.recurrence.as_text():<10} "
            f"{_money(pull.annual_value):>12}"
        )
        lines.append(f"      {_short_reason(pull)}")
    lines.append("")
    lines.append(
        "    'Worth a year' is what moving the payment is worth once the purchase"
    )
    lines.append("    is counted as many times as it comes round.")
    lines.append("")
    return "\n".join(lines)


def render_order(pull: Pull) -> str:
    """One order, on the page."""
    order = pull.order
    lines: list[str] = []
    lines.append(LINE)
    lines.append(f"  {_outcome_label(pull.outcome)} -- {order.order_id} {order.supplier_name}")
    lines.append(LINE)
    lines.append("")
    lines.append(
        f"  {order.as_text()} on {order.amount:,.2f}, "
        f"{order.recurrence.as_text()}"
    )
    lines.append("")

    lines.append("  THE NUMBERS")
    lines.append(f"  {RULE}")
    lines.append(f"  The order is worth                     {_money(order.amount):>12}")
    lines.append(f"  It comes round                         {order.recurrence.as_text():>12}")
    lines.append(f"  The cash goes out on                   {pull.current_date.isoformat():>12}")
    lines.append(f"  If it is moved, the cash goes out on    {pull.moved_date.isoformat():>12}")
    lines.append(f"  The days the cash moves                {_days_moved(pull):>12}")
    lines.append(
        f"  What one move is worth                 "
        f"{_money(pull.value_per_occurrence):>12}"
    )
    lines.append(f"  What it is worth a year                {_money(pull.annual_value):>12}")
    lines.append("")

    lines.append("  THE VERDICT")
    lines.append(f"  {RULE}")
    for line in _wrap(pull.reason, 66):
        lines.append(f"    {line}")
    lines.append("")
    return "\n".join(lines)


def _days_moved(pull: Pull) -> str:
    """How far the cash moves, and in which direction.

    The number on its own is a trap: a pull-forward is a positive
    number of days and a push-back is a negative one, and a reader
    seeing "30" cannot tell which way the cash went without being
    told. So the direction is in the words.
    """
    if pull.days_moved > 0:
        return f"{pull.days_moved} earlier"
    if pull.days_moved < 0:
        return f"{-pull.days_moved} later"
    return "not moved"


def _short_reason(pull: Pull) -> str:
    """Why this order is or is not worth moving, in one line."""
    if pull.outcome is Outcome.PULL_FORWARD:
        return (
            f"pay early on {pull.moved_date.isoformat()}, "
            f"worth {_money(pull.annual_value)} a year"
        )
    if pull.outcome is Outcome.PUSH_BACK:
        return (
            f"pay late on {pull.moved_date.isoformat()}, "
            f"worth {_money(pull.annual_value)} a year"
        )
    if pull.order.has_discount:
        return "the discount costs more to capture than it pays"
    if pull.order.max_delay_days > 0:
        return "holding the cash back is worth too little to be worth asking"
    return "nothing to move: no discount, no room to pay late"


def _cost_of_money(plan: Plan) -> float:
    """The rate the business's money costs it."""
    funding = plan.funding
    if funding.available_cash > 0 and funding.cash_yield > 0:
        return funding.cash_yield
    return funding.borrowing_rate


def _wrap(text: str, width: int) -> list[str]:
    """The text, wrapped to the width."""
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        if not current:
            current = word
        elif len(current) + 1 + len(word) <= width:
            current += " " + word
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines
