"""The reports: what the finance team actually reads.

Two things:

- whether to take the discount on this invoice, and why
- what the whole batch is worth, in money and in annualised rates
"""

from __future__ import annotations

from .engine import effective_cost_of_terms
from .model import Decision, Funding, Invoice, Outcome

WIDTH = 78


def _money(value: float) -> str:
    """Money with a thousands separator and two decimals."""
    return f"{value:,.2f}"


def _percent(value: float) -> str:
    """A rate as a percentage with two decimals."""
    return f"{value * 100:.2f}%"


def _rule(lines: list[str]) -> None:
    lines.append("  " + "-" * (WIDTH - 2))


def _decision_label(decision: Outcome) -> str:
    if decision is Outcome.TAKE_DISCOUNT:
        return "TAKE THE DISCOUNT"
    if decision is Outcome.PAY_FULL:
        return "WAIT"
    if decision is Outcome.EXPIRED:
        return "EXPIRED"
    return "NO DISCOUNT"


def render_decision(result: Decision, funding: Funding | None = None) -> str:
    """What to do about one invoice."""
    lines: list[str] = []
    invoice = result.invoice
    terms = invoice.terms

    lines.append("=" * WIDTH)
    lines.append(f"  {_decision_label(result.decision)} -- {invoice.invoice_id}")
    lines.append("=" * WIDTH)
    lines.append("")

    lines.append(f"  {invoice.supplier_name}")
    lines.append(
        f"  {invoice.amount:,.2f} on {terms.as_text()}, "
        f"dated {invoice.invoice_date.isoformat()}"
    )
    lines.append("")

    lines.append("  THE NUMBERS")
    _rule(lines)
    lines.append(f"  {'Amount owed':<28}{_money(invoice.amount):>22}")
    lines.append(f"  {'The discount':<28}{_money(result.discount_amount):>22}")
    lines.append(
        f"  {'Paying early costs':<28}{_money(result.cost_of_paying_early):>22}"
    )
    if result.gain_on_borrowed:
        lines.append(
            f"  {'Borrowed money earns':<28}{_money(result.gain_on_borrowed):>22}"
        )
    lines.append(f"  {'Worth':<28}{_money(result.net_benefit):>22}")
    if result.gain_on_borrowed:
        # Only worth a second line when there is a gain to add to it.
        # Otherwise "Total value" would be the same figure twice.
        lines.append(f"  {'Total value':<28}{_money(result.total_value):>22}")
    lines.append(f"  {'Days bought':<28}{result.days_early:>22}")
    lines.append(f"  {'Cash available':<28}{_money(result.cash_available):>22}")
    if terms.has_discount:
        # A deadline is only a deadline when there is a discount to
        # take. For "net 60" the discount deadline is the invoice date
        # itself, which is not a date anyone needs to act on.
        lines.append(
            f"  {'Discount deadline':<28}{invoice.discount_deadline().isoformat():>22}"
        )
    lines.append(f"  {'Full amount due':<28}{invoice.net_due_date().isoformat():>22}")
    lines.append("")

    lines.append("  THE RATES")
    _rule(lines)
    if terms.has_discount:
        lines.append(
            f"  {'Taking it returns':<28}{_percent(result.effective_return):>22}"
        )
        lines.append(
            f"  {'Waiting costs':<28}{_percent(result.effective_cost):>22}"
        )
        lines.append("")
        lines.append(
            "    The rate is per year. A discount for a short window is a much"
        )
        lines.append(
            "    bigger annual rate than the discount itself, which is why the"
        )
        lines.append(
            "    supplier offers it and why cheap cash should take it."
        )
    else:
        lines.append(
            f"  {'Waiting costs':<28}{'nothing to wait for':>22}"
        )
        lines.append("")
        lines.append(
            "    There is no discount on these terms, so there is no rate"
        )
        lines.append(
            "    to annualise. The full amount is due on the normal terms."
        )
    lines.append("")

    lines.append("  THE VERDICT")
    _rule(lines)
    lines.append(f"    {result.reason}")

    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_batch(decisions: list[Decision], funding: Funding | None = None) -> str:
    """What the whole batch is worth."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  THE BATCH OF INVOICES")
    lines.append("=" * WIDTH)
    lines.append("")

    take = [d for d in decisions if d.decision is Outcome.TAKE_DISCOUNT]
    wait = [d for d in decisions if d.decision is Outcome.PAY_FULL]
    settled = [
        d
        for d in decisions
        if d.decision in (Outcome.EXPIRED, Outcome.NO_DISCOUNT)
    ]

    total_invoiced = sum(d.invoice.amount for d in decisions)
    total_discount = sum(d.discount_amount for d in decisions)
    total_cost = sum(d.cost_of_paying_early for d in take)
    total_net = sum(d.net_benefit for d in take)
    total_gain = sum(d.gain_on_borrowed for d in take)
    total_value = sum(d.total_value for d in take)
    wait_discount = sum(d.discount_amount for d in wait)
    wait_cost = sum(d.cost_of_paying_early for d in wait)

    lines.append("  THE NUMBERS")
    _rule(lines)
    lines.append(f"  {'Invoices':<28}{len(decisions):>22}")
    lines.append(f"  {'Invoiced':<28}{_money(total_invoiced):>22}")
    lines.append(f"  {'Discounts on offer':<28}{_money(total_discount):>22}")
    lines.append(f"  {'Worth taking':<28}{_money(total_net):>22}")
    lines.append(f"  {'Cost of taking them':<28}{_money(total_cost):>22}")
    if total_gain:
        lines.append(f"  {'Borrowed money earns':<28}{_money(total_gain):>22}")
        lines.append(f"  {'Total value':<28}{_money(total_value):>22}")
    lines.append(f"  {'Take the discount':<28}{len(take):>22}")
    lines.append(f"  {'Wait':<28}{len(wait):>22}")
    if settled:
        lines.append(f"  {'Nothing to decide':<28}{len(settled):>22}")
    lines.append("")

    lines.append("  THE VERDICT")
    _rule(lines)
    if take:
        lines.append(
            f"    Take the discount on {len(take)} of the {len(decisions)} "
            f"invoice(s). That is worth {_money(total_net)}."
        )
    else:
        lines.append(
            f"    Do not take any of the discounts. There are "
            f"{len(decisions)} on offer, worth {_money(total_discount)}, and "
            "none of them pays for what paying early costs."
        )
    if wait:
        # The discount being given up is the discount on the invoices
        # being waited on -- not the whole book's discount, which is
        # what the old wording said.
        lines.append(
            f"    Wait on {len(wait)} of them. Giving up "
            f"{_money(wait_discount)} of discount, and paying early on "
            f"those would cost {_money(wait_cost)}."
        )
    if settled:
        lines.append(
            f"    {len(settled)} invoice(s) have no decision to make: the "
            "discount has expired or there was never one."
        )
    lines.append(
        "    The discount is not free money. It is the supplier's price for "
        "getting the cash early,"
    )
    lines.append(
        "    and what it is worth depends on what that cash would have done."
    )

    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_summary(decisions: list[Decision]) -> str:
    """One line for a log."""
    take = [d for d in decisions if d.decision is Outcome.TAKE_DISCOUNT]
    wait = [d for d in decisions if d.decision is Outcome.PAY_FULL]
    total_net = sum(d.net_benefit for d in take)
    total_discount = sum(d.discount_amount for d in decisions)
    return (
        f"{len(decisions)} invoice(s), {len(take)} to discount, {len(wait)} to wait, "
        f"{_money(total_discount)} of discount on offer, {_money(total_net)} worth taking\n"
    )


def render_invoice_list(invoices: list[Invoice]) -> str:
    """The terms the business is on, and what they cost.

    A business that does not know it is paying 36% a year for the
    privilege of paying late cannot fix it.
    """
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  WHAT THE TERMS COST")
    lines.append("=" * WIDTH)
    lines.append("")

    if not invoices:
        lines.append("    There is nothing to show.")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    lines.append(
        f"  {'SUPPLIER':<22}{'TERMS':<20}{'DISCOUNT':>12}{'COST OF WAITING':>18}"
    )
    _rule(lines)
    for invoice in invoices:
        terms = invoice.terms
        lines.append(
            f"  {invoice.supplier_name[:21]:<22}"
            f"{terms.as_text():<20}"
            f"{_money(invoice.discount_amount):>12}"
            f"{_percent(effective_cost_of_terms(terms)):>18}"
        )
    lines.append("")
    lines.append(
        "    The cost of waiting is per year. It is what the discount rate"
    )
    lines.append(
        "    becomes once the short window it is offered over is taken into"
    )
    lines.append("    account.")

    return "\n".join(line.rstrip() for line in lines) + "\n"
