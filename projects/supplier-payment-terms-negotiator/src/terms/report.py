"""What the finance team actually reads.

A report that says a figure is worth negotiating must show the
figure. A report that shows a figure must not contradict itself.
These tests hold the report to both.

Two numbers go on the page for every supplier, and they are not the
same number, so they must never be printed in the same column:

- **What the supplier charges for credit.** The rate per year.
- **What the terms are worth the business.** Money per year,
  measured against the business's own payment cycle.
"""

from __future__ import annotations

from .model import Negotiation, NegotiationPlan, Outcome, Policy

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
    if outcome is Outcome.NEGOTIATE:
        return "NEGOTIATE"
    if outcome is Outcome.REPLACE:
        return "LOOK AT THE RELATIONSHIP"
    if outcome is Outcome.NOTHING_TO_DO:
        return "NOTHING TO ASK FOR"
    return "ACCEPT"


def render_supplier(negotiation: Negotiation, policy: Policy) -> str:
    """One supplier, on the page."""
    supplier = negotiation.supplier
    lines: list[str] = []
    lines.append(LINE)
    lines.append(f"  {_outcome_label(negotiation.outcome)} -- {supplier.supplier_name}")
    lines.append(LINE)
    lines.append("")
    lines.append(f"  {supplier.terms.as_text()} on {supplier.spend:,.2f} of spend a year")
    lines.append("")

    lines.append("  THE NUMBERS")
    lines.append(f"  {RULE}")
    lines.append(f"  Spend a year                          {supplier.spend:>12,.2f}")
    lines.append(f"  Credit against the {policy.standard_net_days}-day cycle".ljust(43))
    lines[-1] += f"{negotiation.credit_vs_cycle:>12,} days"
    lines.append(f"  What the terms are worth a year        {_money(negotiation.annual_value):>12}")
    if negotiation.annual_saving > 0:
        lines.append(
            f"  Worth if negotiated                    "
            f"{_money(negotiation.annual_saving):>12}"
        )
    lines.append("")

    lines.append("  THE RATES")
    lines.append(f"  {RULE}")
    if negotiation.credit_rate > 0:
        lines.append(
            f"  The supplier charges for credit        "
            f"{_percent(negotiation.credit_rate):>12}"
        )
        lines.append(
            f"  The business's own money costs          "
            f"{_percent(negotiation.benchmark):>12}"
        )
        lines.append("")
        lines.append("    The rate is per year. A discount for a short window is a")
        lines.append("    much bigger annual rate than the discount itself.")
    else:
        lines.append("  The supplier states nothing".ljust(43))
        lines[-1] += f"{'0.00%':>12}"
        lines.append(
            f"  The business's own money costs          "
            f"{_percent(negotiation.benchmark):>12}"
        )
        lines.append("")
        lines.append("    The supplier puts the price of its credit into the invoice")
        lines.append("    price rather than onto the invoice, so it says nothing.")
    lines.append("")

    lines.append("  THE VERDICT")
    lines.append(f"  {RULE}")
    for chunk in _wrap(negotiation.reason, 70):
        lines.append(f"    {chunk}")
    return "\n".join(lines)


def render_plan(result: NegotiationPlan) -> str:
    """The whole book of suppliers, and where to push."""
    lines: list[str] = []
    lines.append(LINE)
    lines.append("  THE BOOK OF SUPPLIERS")
    lines.append(LINE)
    lines.append("")

    lines.append("  THE NUMBERS")
    lines.append(f"  {RULE}")
    lines.append(f"  Suppliers                              {len(result.negotiations):>12}")
    total_spend = sum(n.supplier.spend for n in result.negotiations)
    lines.append(f"  Spend a year                          {total_spend:>12,.2f}")
    lines.append(f"  The business's own money costs        {_percent(result.benchmark):>12}")
    lines.append(f"  The {result.policy.standard_net_days}-day cycle it pays on".ljust(43))
    lines[-1] += f"{result.policy.standard_net_days:>12} days"
    lines.append("")

    worth = result.worth_negotiating
    lines.append(f"  Worth negotiating                      {len(worth):>12}")
    lines.append(
        f"  Worth a year, all of them              "
        f"{_money(result.total_annual_saving):>12}"
    )
    lines.append("")

    lines.append("  THE VERDICT")
    lines.append(f"  {RULE}")
    for chunk in _wrap(result.reason, 70):
        lines.append(f"    {chunk}")
    lines.append("")

    if worth:
        lines.append("  WHO TO CALL FIRST")
        lines.append(f"  {RULE}")
        lines.append(
            f"  {'SUPPLIER':<26}{'TERMS':>18}{'WORTH A YEAR':>16}"
        )
        lines.append(f"  {'-' * 26}{'-' * 18}{'-' * 16}")
        for negotiation in worth:
            name = negotiation.supplier.supplier_name
            if len(name) > 26:
                name = name[:23] + "..."
            lines.append(
                f"  {name:<26}"
                f"{negotiation.supplier.terms.as_text():>18}"
                f"{_money(negotiation.annual_saving):>16}"
            )
        lines.append("")
        lines.append("    Ordered by what the call is worth a year, not by how badly")
        lines.append("    the terms feel.")
        lines.append("")

    lines.append("  EVERY SUPPLIER")
    lines.append(f"  {RULE}")
    lines.append(
        f"  {'SUPPLIER':<26}{'TERMS':>18}{'WORTH A YEAR':>16}{'CALL IT':>12}"
    )
    lines.append(f"  {'-' * 26}{'-' * 18}{'-' * 16}{'-' * 12}")
    for negotiation in result.negotiations:
        name = negotiation.supplier.supplier_name
        if len(name) > 26:
            name = name[:23] + "..."
        lines.append(
            f"  {name:<26}"
            f"{negotiation.supplier.terms.as_text():>18}"
            f"{_money(negotiation.annual_value):>16}"
            f"{_outcome_label(negotiation.outcome):>12}"
        )
        lines.append(f"    {_short_reason(negotiation)}")
    lines.append("")
    lines.append("    'Worth a year' is what the terms are worth the business,")
    lines.append("    measured against the cycle it would pay on anyway. Zero means")
    lines.append("    no better and no worse than paying on time.")
    return "\n".join(lines)


def render_summary(result: NegotiationPlan) -> str:
    """One line for a log."""
    worth = result.worth_negotiating
    if not worth:
        return (
            f"{len(result.negotiations)} supplier(s), "
            f"{_money(result.total_annual_saving)} a year worth negotiating, nothing to call"
        )
    return (
        f"{len(result.negotiations)} supplier(s), {len(worth)} worth negotiating, "
        f"{_money(result.total_annual_saving)} a year, "
        f"start with {worth[0].supplier.supplier_name}"
    )


def _short_reason(negotiation: Negotiation) -> str:
    """Why this supplier got its verdict, in one line.

    The full reason is on the supplier's own page. On the book's
    page it has to fit in a line, and a verdict with no reason next
    to it is a verdict the reader has to take on trust.

    The two numbers are named apart, because "the terms are worth
    545.75" and "the call would be worth 102.33" are different
    things and a reader who has to work out which is which will get
    it wrong.
    """
    if negotiation.outcome is Outcome.NEGOTIATE:
        return f"the call would be worth {_money(negotiation.annual_saving)} a year"
    if negotiation.outcome is Outcome.REPLACE:
        return "even the target would not fix it"
    if negotiation.outcome is Outcome.NOTHING_TO_DO:
        return "there is nothing to ask for"
    if negotiation.annual_saving > 0:
        return (
            f"the call would be worth {_money(negotiation.annual_saving)} a year, "
            "too small to be worth a call"
        )
    if negotiation.annual_value > 0:
        return "the terms are better than the ask"
    return "the terms are no worse than the business's own cycle"


def _wrap(text: str, width: int) -> list[str]:
    """The text, wrapped to the width, as lines."""
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        if current and len(current) + 1 + len(word) > width:
            lines.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    if current:
        lines.append(current)
    return lines
