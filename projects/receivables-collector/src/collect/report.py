"""The reports: what the credit controller actually reads.

Four reports: the plan, the customers, the money, and what is not
being chased.
"""

from __future__ import annotations

from datetime import date

from .engine import group_by_customer
from .model import CollectionPlan, CollectionPolicy

WIDTH = 78


def _money(amount: float) -> str:
    return f"{amount:,.2f}"


def _percent(rate: float) -> str:
    return f"{rate * 100:.0f}%"


def _cell(text: str, width: int) -> str:
    """A value in a column of a fixed width.

    A value too long for the column is cut short and marked, so that
    the columns stay in line.
    """
    text = text or "-"
    if len(text) <= width:
        return text.ljust(width)
    return text[: width - 1] + "…"


def render_plan(result: CollectionPlan) -> str:
    """The working order: what to chase, best first."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  THE COLLECTION PLAN")
    lines.append("=" * WIDTH)
    lines.append("")
    lines.append(f"  As at {result.as_of.strftime('%d %b %Y')}")
    lines.append("")
    lines.append("  THE NUMBERS")
    lines.append("-" * (WIDTH - 2))
    lines.append(f"  {'Outstanding':<28}{_money(result.total_outstanding):>22}")
    lines.append(f"  {'Expected to come in':<28}{_money(result.total_expected_recovery):>22}")
    lines.append(f"  {'Cost of chasing':<28}{_money(result.total_cost):>22}")
    lines.append(f"  {'NET VALUE OF THE PLAN':<28}{_money(result.total_net_value):>22}")
    lines.append("")
    lines.append(f"  {'Invoices worth chasing':<28}{len(result.worth_chasing):>22}")
    lines.append(f"  {'Customers to ring':<28}{result.calls_needed:>22}")
    lines.append(f"  {'Not worth chasing':<28}{len(result.skipped):>22}")
    lines.append("")
    lines.append(f"  {'Owed by customers being chased':<28}{_money(result.chased_outstanding):>22}")
    lines.append("")
    lines.append("  THE VERDICT")
    lines.append("-" * (WIDTH - 2))
    lines.extend(_wrapped(_verdict(result), indent="    ", width=WIDTH))
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def _wrapped(text: str, indent: str, width: int) -> list[str]:
    """A sentence broken across lines to fit the width of the page.

    A line that runs off the edge is a line that has been cut short
    by whatever is printing it, and the words that go missing are
    usually the ones carrying the conclusion.
    """
    words = text.split()
    lines: list[str] = []
    current = indent

    for word in words:
        candidate = f"{current} {word}" if current.strip() else f"{current}{word}"
        if len(candidate) > width and current.strip():
            lines.append(current.rstrip())
            current = f"{indent}{word}"
        else:
            current = candidate

    if current.strip():
        lines.append(current.rstrip())

    return lines


def _verdict(result: CollectionPlan) -> str:
    """What the plan is worth, in a sentence.

    The percentage is measured against the money the plan is chasing,
    because that is the money the plan can get back. Measured against
    the whole book it reads as though the calls were landing four times
    in ten, when most of the gap is money nobody is chasing.
    """
    if not result.worth_chasing:
        return "Nothing here is worth chasing."

    if result.total_net_value <= 0:
        return "The collection effort costs more than it brings in."

    return (
        f"Chasing these brings in {_money(result.total_expected_recovery)}, "
        f"which is {_percent(result.recovery_rate_on_chased)} of the "
        f"{_money(result.chased_outstanding)} owed by the customers being "
        f"chased, for {_money(result.total_cost)} of effort. That is "
        f"{_percent(result.recovery_rate_on_book)} of the whole book."
    )


def render_plan_detail(result: CollectionPlan) -> str:
    """The working order: one call per customer, best first."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  THE WORKING ORDER")
    lines.append("=" * WIDTH)
    lines.append("")

    if not result.calls:
        lines.append("  Nothing here is worth chasing.")
        lines.append("")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    lines.append(
        "  " + f"{_cell('CUSTOMER', 29)}{_cell('INVOICES', 9)}"
        f"{'OWED':>12}{'EXPECTED':>12}{'NET WORTH':>12}"
    )
    lines.append("  " + "-" * (WIDTH - 2))

    for summary in result.calls:
        lines.append(
            "  " + f"{_cell(summary.name, 29)}{summary.invoice_count:<9}"
            f"{_money(summary.outstanding):>12}"
            f"{_money(summary.expected_recovery):>12}"
            f"{_money(summary.net_value):>12}"
        )
        # The invoices are on their own line, so that none of them is
        # hidden by a truncated column. A credit controller who does
        # not know which invoices the call is about will ask about
        # the wrong one.
        for estimate in summary.estimates:
            days = max((result.as_of - estimate.debt.due_on).days, 0)
            lines.append(
                "      " + f"{_cell(estimate.debt.invoice_number, 14)}"
                f"{days} days overdue, {_percent(estimate.recovery_rate)} "
                f"likely to pay, {_money(estimate.expected_recovery)} expected"
            )

    lines.append("")
    lines.append("  " + "-" * (WIDTH - 2))
    lines.append(
        f"  {'EXPECTED TO COME IN':<44}{_money(result.total_expected_recovery):>12}"
    )
    lines.append(f"  {'COST OF CHASING':<44}{_money(result.total_cost):>12}")
    lines.append(f"  {'NET WORTH OF THE PLAN':<44}{_money(result.total_net_value):>12}")
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_customers(result: CollectionPlan) -> str:
    """Who to ring, and what each is worth."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  WHO TO RING")
    lines.append("=" * WIDTH)
    lines.append("")

    rows = group_by_customer(result)

    if not rows:
        lines.append("  There is nobody to ring.")
        lines.append("")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    lines.append(
        "  " + f"{_cell('CUSTOMER', 24)}{_cell('INVOICES', 9)}"
        f"{'OWED':>13}{'EXPECTED':>13}{'NET WORTH':>13}"
    )
    lines.append("  " + "-" * (WIDTH - 2))

    for summary in rows:
        lines.append(
            "  " + f"{_cell(summary.name, 24)}{summary.invoice_count:<9}"
            f"{_money(summary.outstanding):>13}"
            f"{_money(summary.expected_recovery):>13}"
            f"{_money(summary.net_value):>13}"
        )

    lines.append("")
    lines.append("  " + "-" * (WIDTH - 2))
    lines.append(
        f"  {'TOTAL EXPECTED':<33}{_money(result.total_expected_recovery):>13}"
    )
    lines.append(f"  {'CALLS TO MAKE':<33}{result.calls_needed:>13}")
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_skipped(result: CollectionPlan) -> str:
    """What is not being chased, and why."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  WHAT IS NOT BEING CHASED")
    lines.append("=" * WIDTH)
    lines.append("")

    if not result.skipped:
        lines.append("  Everything is being chased.")
        lines.append("")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    lines.append(
        "  " + f"{_cell('INVOICE', 14)}{_cell('CUSTOMER', 24)}{'AMOUNT':>14}"
    )
    lines.append("  " + "-" * (WIDTH - 2))

    for debt, reason in result.skipped:
        lines.append(
            "  " + f"{_cell(debt.invoice_number, 14)}"
            f"{_cell(debt.customer.name, 24)}"
            f"{_money(debt.amount):>14}"
        )
        # The reason goes on its own line under the invoice, so
        # that a reason too long for a column is never cut short.
        # "Chased three times al..." tells the credit controller
        # that the invoice has been chased, and leaves them
        # guessing how many times -- which is the one thing the
        # reason exists to say.
        lines.append("      " + reason)

    lines.append("")
    lines.append("  " + "-" * (WIDTH - 2))
    lines.append(
        f"  {'NOT CHASED':<50}"
        f"{_money(sum(d.amount for d, _ in result.skipped)):>14}"
    )
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"
