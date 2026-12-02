"""
report.py -- what the seller actually sees.

A number that is right in the model and unreadable in the output is
still a failure. These render the decision, the evidence for it, and
the warning that matters most.

Three things are rendered, in the order the seller needs them: the
list of quotes, the decision on one quote, and the summary across
them all.
"""

from __future__ import annotations

from decimal import Decimal

from .engine import PriceVerdict

#: The width of the client column.
CLIENT_WIDTH = 24

#: The width of the reference column.
REFERENCE_WIDTH = 13

#: The headline each decision gets.
HEADLINES = {
    "accept": "ACCEPT",
    "counter": "COUNTER",
    "walk away": "WALK AWAY",
}


def _money(amount: Decimal) -> str:
    """A dollar amount, with the sign inside the symbol.

    `-$50` reads as negative money. `$-50` reads as a typo.
    """
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


def _percent(rate: Decimal) -> str:
    """A rate, as a percentage."""
    return f"{rate * 100:.1f}%"


def _cell(text: str, width: int) -> str:
    """Pad text to a width, left aligned, cutting it short if needed."""
    text = str(text)
    if len(text) > width:
        return text[: width - 1] + "…"
    return text.ljust(width)


def render_quote_list(verdicts: list[PriceVerdict]) -> str:
    """Every quote, one row each, the ones that need a decision first."""
    lines = [
        "QUOTE LIST",
        "",
        (
            f"{_cell('client', CLIENT_WIDTH)} {_cell('ref', REFERENCE_WIDTH)} "
            f"{_cell('quoted', 13)} {_cell('floor', 13)} {_cell('margin', 9)} "
            f"{_cell('decision', 10)}"
        ),
        "-" * 90,
    ]

    for verdict in verdicts:
        lines.append(
            f"{_cell(verdict.quote.client, CLIENT_WIDTH)} "
            f"{_cell(verdict.quote.reference, REFERENCE_WIDTH)} "
            f"{_cell(_money(verdict.quote.quoted_price), 13)} "
            f"{_cell(_money(verdict.floor_price), 13)} "
            f"{_cell(_percent(verdict.margin_rate), 9)} "
            f"{_cell(verdict.decision, 10)}"
        )

    lines.append("")
    lines.append("floor is the lowest price the deal can be sold at and still clear the floor margin")
    lines.append("margin is what the deal leaves after the cost and the risk in the quote")
    return "\n".join(line.rstrip() for line in lines)


def render_quote_decision(verdict: PriceVerdict) -> str:
    """The decision on one quote, with the numbers behind it."""
    quote = verdict.quote
    cost = verdict.cost

    lines = [
        f"DECISION: {quote.client} ({quote.reference})",
        "=" * 60,
        "",
        f"  decision          {verdict.decision}",
        f"  quoted price      {_money(quote.quoted_price)}",
        f"  floor price       {_money(verdict.floor_price)}",
    ]

    # The counter is only shown when there is one to make. Countering
    # a deal that has already been decided against is noise.
    if verdict.decision == "counter":
        lines.append(f"  counter at        {_money(verdict.counter_price)}")

    if quote.estimated_client_budget is not None:
        lines.append(f"  client budget     {_money(quote.estimated_client_budget)}")

    lines.append("")
    lines.append("COST")
    lines.append(f"  direct            {_money(cost.direct_cost)}")
    lines.append(f"  overhead          {_money(cost.overhead)}")
    lines.append(f"  contingency       {_money(cost.contingency)}")
    lines.append(f"  overrun           {_money(cost.overrun_allowance)}")
    lines.append(f"  change requests   {_money(cost.change_allowance)}")
    lines.append(f"  total cost        {_money(cost.total_cost)}")

    lines.append("")
    lines.append("MARGIN")
    lines.append(f"  before the risk   {_percent(cost.margin_at_quoted_price)}")
    lines.append(f"  after the risk    {_percent(verdict.margin_rate)}")
    lines.append(f"  expected value    {_money(verdict.risk_adjusted_value)}")
    if quote.sunk_cost > 0:
        lines.append(f"  vs walking away   {_money(verdict.better_than_walking)}")

    lines.append("")
    lines.append("WHY")
    for reason in verdict.reasons:
        lines.append(f"  - {reason}")

    return "\n".join(line.rstrip() for line in lines)


def render_summary(verdicts: list[PriceVerdict]) -> str:
    """The summary across every quote on the table."""
    accepts = [v for v in verdicts if v.decision == "accept"]
    counters = [v for v in verdicts if v.decision == "counter"]
    walks = [v for v in verdicts if v.decision == "walk away"]

    on_the_table = sum(
        (v.risk_adjusted_value for v in verdicts if v.risk_adjusted_value > 0),
        Decimal("0"),
    )

    lines = [
        "SUMMARY",
        "=" * 60,
        "",
        f"  quotes reviewed    {len(verdicts)}",
        f"  accept             {len(accepts)}",
        f"  counter            {len(counters)}",
        f"  walk away          {len(walks)}",
        f"  value on the table {_money(on_the_table)}",
    ]

    # The warning goes last and it goes loudly. A quote that has to
    # be walked away from is the most important line on the page, and
    # a seller reading only the list would never know.
    #
    # The reason is quoted, not just the numbers. A quote that is
    # above the floor but refused for the discount reads as "quoted
    # $7,400 against a floor of $7,133" if only the numbers are
    # given, which tells the reader nothing about why it is on the
    # list at all.
    if walks:
        lines.append("")
        lines.append(f"  WARNING: {len(walks)} quote(s) should not be accepted:")
        for verdict in walks:
            lines.append(
                f"    - {verdict.quote.client}: {verdict.refusal_reason} "
                f"(quoted {_money(verdict.quote.quoted_price)} against a floor of "
                f"{_money(verdict.floor_price)})"
            )

    return "\n".join(line.rstrip() for line in lines)
