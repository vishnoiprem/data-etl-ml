"""What the finance team actually reads.

A report that says a figure is worth acting on must show the figure.
A report that shows a figure must not contradict itself. These tests
hold the report to both.

**Two costs go on the page, and they must never be printed in the
same column**, because they are not the same kind of number:

- **What the late days cost.** The bill for what happened.
- **What the unreliability costs a year.** The standing cost of the
  insurance stock the business carries to protect itself.

And for each supplier, three more that are not the same number either:

- **On time by count.** How many deliveries arrived when promised.
- **On time by money.** How much of the spend arrived when promised.
- **The promise gap.** The days between the lead time promised and the
  lead time the record actually supports.
"""

from __future__ import annotations

from .model import MIN_ANNUAL_COST_TO_ACT, Outcome, Plan, Service

LINE = "=" * 78
RULE = "-" * 76


def _money(value: float) -> str:
    """A money figure, with its sign if it has one."""
    return f"{value:,.2f}"


def _percent(value: float) -> str:
    """A rate, as a percentage."""
    return f"{value * 100:.1f}%"


def _outcome_label(outcome: Outcome) -> str:
    """The verdict, in the words that go on the page."""
    if outcome is Outcome.RELIABLE:
        return "RELIABLE"
    if outcome is Outcome.WATCH:
        return "WATCH"
    if outcome is Outcome.FIX:
        return "FIX"
    if outcome is Outcome.REPLACE:
        return "REPLACE"
    return "NOT ENOUGH TO SAY"


def render_plan(plan: Plan) -> str:
    """The whole book, on the page."""
    lines: list[str] = []
    lines.append(LINE)
    lines.append("  THE BOOK OF SUPPLIERS")
    lines.append(LINE)
    lines.append("")

    lines.append("  THE NUMBERS")
    lines.append(f"  {RULE}")
    lines.append(f"  Suppliers in the book                   {len(plan.services):>12}")
    lines.append(f"  What the book spends                     {_money(_spend(plan)):>12}")
    lines.append(
        f"  What unreliability costs a year         "
        f"{_money(plan.total_annual_cost):>12}"
    )
    lines.append(
        f"  The stoppages, what they cost          "
        f"{_money(_stoppage_loss(plan)):>12}"
    )
    lines.append(
        f"  The late days, as a bill for what happened "
        f"{_money(_late_cost(plan)):>12}"
    )
    lines.append(
        f"  The insurance stock, a year             "
        f"{_money(_insurance_cost(plan)):>12}"
    )
    lines.append(
        f"  The deliveries that stopped the business {plan.total_stockouts:>12}"
    )
    lines.append(
        f"  The money in goods that have not arrived "
        f"{_money(plan.goods_in_flight):>12}"
    )
    lines.append(
        f"  The money paid for, and not yet received  "
        f"{_money(plan.paid_for_nothing):>12}"
    )
    lines.append(
        f"  The business's own money costs          "
        f"{_percent(_cost_of_money(plan)):>12}"
    )
    lines.append("")

    lines.append("  THE VERDICT")
    lines.append(f"  {RULE}")
    for line in _wrap(plan.reason, 66):
        lines.append(f"    {line}")
    lines.append("")

    worth = plan.worth_fixing
    if worth:
        lines.append("  WORTH A CONVERSATION")
        lines.append(f"  {RULE}")
        lines.append("  SUPPLIER               ON TIME BY MONEY      WORTH A YEAR")
        lines.append("  " + "-" * 70)
        for service in worth:
            lines.append(
                f"  {service.supplier.supplier_name:<21} "
                f"{_percent(service.on_time_value_rate):>16} "
                f"{_money(service.annual_cost):>16}"
            )
        lines.append("")
        lines.append(
            "    Ordered by what the unreliability costs a year: the stoppages,"
        )
        lines.append("    the late days and the insurance stock, together.")
        lines.append("")

    on_the_list = {id(s) for s in worth}
    passed_over = [
        s
        for s in plan.services
        if s.outcome in (Outcome.FIX, Outcome.REPLACE) and id(s) not in on_the_list
    ]
    if passed_over:
        lines.append("  NOT WORTH A CONVERSATION YET")
        lines.append(f"  {RULE}")
        for service in passed_over:
            lines.append(
                f"  {service.supplier.supplier_name:<21} "
                f"{_percent(service.on_time_value_rate):>16} "
                f"{_money(service.annual_cost):>16}"
            )
        lines.append("")
        lines.append(
            "    These suppliers are unreliable, but not unreliable enough to"
        )
        lines.append(
            f"    cost more than {MIN_ANNUAL_COST_TO_ACT:,.0f} a year to fix."
        )
        lines.append("")

    lines.append("  EVERY SUPPLIER")
    lines.append(f"  {RULE}")
    lines.append(
        "  SUPPLIER               ON TIME      WORTH A YEAR          VERDICT"
    )
    lines.append("  " + "-" * 74)
    for service in _ranked(plan):
        lines.append(
            f"  {service.supplier.supplier_name:<21} "
            f"{_percent(service.on_time_value_rate):>9} "
            f"{_money(service.annual_cost):>16}  "
            f"{_outcome_label(service.outcome)}"
        )
        lines.append(f"      {_short_reason(service)}")
    lines.append("")
    lines.append(
        "    'On time' is the share of the money that arrived on the day it"
    )
    lines.append("    was promised. 'Worth a year' is the stoppages, the late days")
    lines.append("    and the insurance stock the business carries to cover them.")
    lines.append("")
    return "\n".join(lines)


def render_service(service: Service) -> str:
    """One supplier, on the page."""
    supplier = service.supplier
    lines: list[str] = []
    lines.append(LINE)
    lines.append(f"  {_outcome_label(service.outcome)} -- {supplier.supplier_name}")
    lines.append(LINE)
    lines.append("")

    lines.append("  THE NUMBERS")
    lines.append(f"  {RULE}")
    lines.append(
        f"  Deliveries that have arrived             "
        f"{service.delivered_count:>12}"
    )
    lines.append(
        f"  Deliveries still to come                  "
        f"{service.pending_count:>12}"
    )
    lines.append(
        f"  On time, by count                         "
        f"{_percent(service.on_time_rate):>12}"
    )
    lines.append(
        f"  On time, by money                         "
        f"{_percent(service.on_time_value_rate):>12}"
    )
    lines.append(f"  Arrived late                              {service.late_count:>12}")
    lines.append(
        f"  On average, days late                     "
        f"{service.average_days_late:>12.1f}"
    )
    lines.append(f"  The worst, days late                      {service.worst_days_late:>12}")
    lines.append(f"  The deliveries that stopped the business  {service.stockouts:>12}")
    lines.append(
        f"  What the stoppages cost                  {_money(service.stoppage_loss):>12}"
    )
    lines.append("")
    lines.append(
        f"  The lead time promised                    "
        f"{_average_promise(service):>12} days"
    )
    lines.append(
        f"  The lead time the record supports         "
        f"{service.reliable_lead_days:>12} days"
    )
    lines.append(f"  The gap between them                      {service.promise_gap_days:>12} days")
    lines.append("")
    lines.append("  THE THREE COSTS")
    lines.append(f"  {RULE}")
    lines.append(
        f"  The stoppages, what they cost             {_money(service.stoppage_loss):>12}"
    )
    lines.append(
        f"  The late days, a bill for what happened   {_money(service.late_cost):>12}"
    )
    lines.append(
        f"  The extra stock carried as insurance      {_money(service.insurance_stock):>12}"
    )
    lines.append(
        f"  What that stock costs a year              {_money(service.insurance_cost):>12}"
    )
    lines.append(f"  What it all costs a year                  {_money(service.annual_cost):>12}")
    lines.append("")

    lines.append("  THE VERDICT")
    lines.append(f"  {RULE}")
    for line in _wrap(service.reason, 66):
        lines.append(f"    {line}")
    lines.append("")
    return "\n".join(lines)


def _short_reason(service: Service) -> str:
    """Why this supplier is or is not worth a conversation, in one line."""
    if service.outcome is Outcome.NOT_ENOUGH_TO_SAY:
        return (
            f"only {service.delivered_count} deliveries on the record, "
            f"too few to judge"
        )
    if service.outcome is Outcome.RELIABLE:
        return (
            f"keeps its promises: {service.on_time_value_rate * 100:.1f}% of the "
            f"money on time, no stoppages"
        )
    if service.outcome is Outcome.WATCH:
        return (
            f"{service.late_count} late of {service.delivered_count}, "
            f"average {service.average_days_late:.1f} days, worth "
            f"{_money(service.annual_cost)} a year"
        )
    if service.outcome is Outcome.FIX:
        return (
            f"{service.late_count} late of {service.delivered_count}, "
            f"average {service.average_days_late:.1f} days, worth "
            f"{_money(service.annual_cost)} a year"
        )
    return (
        f"{service.stockouts} stoppages and {service.late_count} late of "
        f"{service.delivered_count}, nothing to negotiate"
    )


def _spend(plan: Plan) -> float:
    """What the book spends."""
    return sum(s.supplier.annual_spend for s in plan.services)


def _ranked(plan: Plan) -> list[Service]:
    """The whole book, in the order the reader wants it.

    The same rule as the list worth acting on, but without the bar:
    every supplier appears, and the ones that stopped the business
    come first, then the ones that cost the most.

    A table of suppliers in the order they were typed in makes the
    reader find the expensive ones themselves, which is the one job
    the table is there to do.
    """
    return sorted(
        plan.services,
        key=lambda s: (s.stockouts > 0, s.annual_cost),
        reverse=True,
    )


def _late_cost(plan: Plan) -> float:
    """What the late days cost across the book."""
    return sum(s.late_cost for s in plan.services)


def _stoppage_loss(plan: Plan) -> float:
    """What the stoppages cost across the book."""
    return sum(s.stoppage_loss for s in plan.services)


def _insurance_cost(plan: Plan) -> float:
    """What the insurance stock costs across the book."""
    return sum(s.insurance_cost for s in plan.services)


def _average_promise(service: Service) -> int:
    """The lead time the supplier promises, on average."""
    delivered = service.supplier.delivered
    if not delivered:
        return service.supplier.required_lead_days
    return int(round(sum(d.promised_days for d in delivered) / len(delivered)))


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
