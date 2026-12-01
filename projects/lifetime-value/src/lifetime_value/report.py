"""
report.py -- say what a cohort is worth, in words a finance team can
act on.

Three reports, each answering one question:

- the cohort table: what is each cohort worth, side by side
- the acquisition verdict: should we keep spending to get these
  customers, and if not, why not
- the customer detail: what happened to one customer, month by month

The numbers in the output are the numbers in the model. Nothing is
rounded on the way out except the display, and the display always
says which unit it is in — a monthly margin and a lifetime value are
different quantities, and a table that puts them side by side
without saying so is a table nobody can read.
"""

from __future__ import annotations

from decimal import Decimal

from .engine import AcquisitionVerdict, CohortValue, CustomerValue
from .model import Payment

#: The width of the name column in the tables.
NAME_WIDTH = 10

#: The headline each verdict gets.
HEADLINES = {
    "worth it": "WORTH IT",
    "not worth it": "NOT WORTH IT",
    "not judged yet": "NOT JUDGED YET",
    "no customers": "NO CUSTOMERS",
}


def _money(amount: Decimal) -> str:
    """A dollar amount, with the sign inside the symbol.

    `-$50` reads as negative money. `$-50` reads as a typo. The sign
    goes next to the number.
    """
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


def _ratio(value: Decimal | None) -> str:
    """A ratio, or a dash when there is no denominator.

    A ratio with no denominator is not a number, so it is printed as
    a dash rather than as a zero, which would be a different claim.
    """
    if value is None:
        return "-"
    return f"{value:.2f}x"


def _months(value: Decimal | None) -> str:
    """A number of months, or a dash when there is no payback."""
    if value is None:
        return "never"
    return f"{value:.1f}mo"


def _cell(text: str, width: int) -> str:
    """Pad text to a width, left aligned."""
    text = str(text)
    if len(text) > width:
        return text[: width - 1] + "…"
    return text.ljust(width)


def render_cohort_table(cohorts: list[CohortValue]) -> str:
    """The cohort table: what each cohort is worth, side by side.

    Three blocks of numbers, and they are not the same quantity:

    - `mrr` and `margin/mo` are **per month**, what a customer pays
      and what they earn each month.
    - `ltv` is **lifetime**, what they earned over their whole life.
    - `net ltv` is **lifetime after what it cost to get them**: the
      acquisition spend and the discount that bought them are paid
      for out of it.

    Putting a monthly figure in a column labelled lifetime is the
    single easiest way to make a cohort look three times better than
    it is, so the two are separated and labelled.

    The gross and the net are side by side for the same reason. A
    cohort bought with a discount earns margin and then hands the
    margin straight back, and a table that shows only the gross
    figure says the cohort is worth $414 when it is worth minus $206.
    """
    lines = [
        "COHORT VALUE",
        "",
        (
            f"{_cell('cohort', NAME_WIDTH)} {_cell('size', 5)} "
            f"{_cell('mrr', 12)} {_cell('cost/mo', 11)} {_cell('margin/mo', 12)} "
            f"{_cell('cac', 11)} {_cell('ltv', 12)} {_cell('net ltv', 12)} "
            f"{_cell('ltv/cac', 9)} {_cell('payback', 9)}"
        ),
        "-" * 112,
    ]

    for cohort in cohorts:
        lines.append(
            f"{_cell(cohort.name, NAME_WIDTH)} {_cell(cohort.size, 5)} "
            f"{_cell(_money(cohort.monthly_revenue_per_customer), 12)} "
            f"{_cell(_money(cohort.monthly_cost_per_customer), 11)} "
            f"{_cell(_money(cohort.monthly_margin_per_customer), 12)} "
            f"{_cell(_money(cohort.cac), 11)} "
            f"{_cell(_money(cohort.ltv), 12)} "
            f"{_cell(_money(cohort.net_ltv), 12)} "
            f"{_cell(_ratio(cohort.ltv_to_cac), 9)} "
            f"{_cell(_months(cohort.payback_months), 9)}"
        )

    lines.append("")
    lines.append("mrr, cost/mo and margin/mo are per customer per month")
    lines.append("ltv is per customer, lifetime; payback is in months")
    lines.append("net ltv is ltv less the acquisition cost and the discount")
    lines.append("a dash means the number has no denominator")
    return "\n".join(lines)


def render_verdict(verdict: AcquisitionVerdict) -> str:
    """The acquisition verdict: keep spending, or stop."""
    headline = HEADLINES.get(verdict.verdict, verdict.verdict.upper())

    lines = [
        f"ACQUISITION: {verdict.cohort}",
        "=" * 60,
        "",
        f"  verdict      {headline}",
        f"  ltv          {_money(verdict.ltv)} per customer",
        f"  net ltv      {_money(verdict.net_ltv)} per customer",
        f"  cac          {_money(verdict.cac)} per customer",
        f"  ltv/cac      {_ratio(verdict.ltv_to_cac)}",
        f"  net/cac      {_ratio(verdict.net_ltv_to_cac)}",
        f"  payback      {_months(verdict.payback_months)}",
        "",
        "WHY",
    ]

    for reason in verdict.reasons:
        lines.append(f"  - {reason}")

    if verdict.immature:
        lines.append("")
        lines.append(
            "  This cohort has not been running long enough to judge fairly."
        )
        lines.append(
            "  Its numbers are real but early, so no verdict is given. Come back"
        )
        lines.append(
            "  to it later rather than acting on it now."
        )

    if verdict.plan_is_unreachable:
        lines.append("")
        lines.append(
            "  No mature cohort clears the lifetime floor. That is a plan"
        )
        lines.append(
            "  problem, not a cohort problem: the floor is set above what any"
        )
        lines.append(
            "  cohort earns. Fix the floor, or fix the product, before cutting"
        )
        lines.append(
            "  acquisition spend."
        )

    return "\n".join(lines)


def render_customer(value: CustomerValue, payments: list[Payment]) -> str:
    """One customer's lifetime, month by month."""
    lines = [
        f"CUSTOMER: {value.customer_id} ({value.cohort})",
        "=" * 60,
        "",
        f"  status        {value.status.value}",
        f"  lifetime      {value.lifetime_months} months",
        f"  revenue       {_money(value.revenue)}",
        f"  cost to serve {_money(value.cost_to_serve)}",
        f"  margin        {_money(value.margin)}",
        f"  acquisition   {_money(value.acquisition_cost)}",
        f"  discount      {_money(value.discount_cost)}",
        f"  net           {_money(value.net)}",
        f"  payback       {_months(Decimal(value.paid_back_in_month) if value.paid_back_in_month is not None else None)}",
    ]

    if value.churned_on is not None:
        lines.insert(5, f"  churned on     {value.churned_on.isoformat()}")

    lines.append("")
    lines.append("BY MONTH")
    own = [p for p in payments if p.customer_id == value.customer_id]
    for payment in sorted(own, key=lambda p: p.month):
        lines.append(
            f"  {payment.month}  revenue {_money(payment.revenue):>14}  "
            f"cost {_money(payment.cost_to_serve):>12}  "
            f"margin {_money(payment.margin):>14}"
        )

    return "\n".join(lines)


def render_comparison(lines: list[str]) -> str:
    """What changed between the cohorts."""
    if not lines:
        return "COMPARISON\n\n  not enough mature cohorts to compare"

    out = ["COMPARISON", ""]
    for line in lines:
        out.append(f"  - {line}")
    return "\n".join(out)
