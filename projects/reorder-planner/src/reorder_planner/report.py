"""
report.py -- say what to reorder, in words a buyer can act on.

Three reports:

- the reorder list: every product, what to order, and why
- the decision detail: one product, with the numbers behind it
- the plan summary: what the whole plan costs and what it risks

The numbers in the output are the numbers in the model. The units are
always stated, because a reorder quantity and a dollar cost sitting in
the same table without labels is how a buyer orders 200 units when
they meant 200 dollars.
"""

from __future__ import annotations

from decimal import Decimal

from .engine import ReorderDecision
from .model import Product

#: The width of the name column.
NAME_WIDTH = 18


def _money(amount: Decimal) -> str:
    """A dollar amount, with the sign inside the symbol.

    `-$50` reads as negative money. `$-50` reads as a typo.
    """
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


def _cell(text: str, width: int) -> str:
    """Pad text to a width, left aligned."""
    text = str(text)
    if len(text) > width:
        return text[: width - 1] + "…"
    return text.ljust(width)


def render_reorder_list(decisions: list[ReorderDecision]) -> str:
    """What to order, product by product.

    The products that need ordering come first, and the ones that do
    not are shown as well — a buyer needs to see what was considered,
    not only what was picked.
    """
    lines = [
        "REORDER LIST",
        "",
        (
            f"{_cell('product', NAME_WIDTH)} {_cell('sku', 10)} "
            f"{_cell('on hand', 9)} {_cell('target', 8)} {_cell('order', 8)} "
            f"{_cell('spend', 13)} {_cell('cost', 12)}"
        ),
        "-" * 90,
    ]

    for decision in decisions:
        order = str(decision.order_quantity) if decision.should_order else "-"
        spend = _money(decision.purchase_cost) if decision.should_order else "-"
        lines.append(
            f"{_cell(decision.name, NAME_WIDTH)} {_cell(decision.sku, 10)} "
            f"{_cell(decision.available, 9)} "
            f"{_cell(decision.order_up_to, 8)} {_cell(order, 8)} "
            f"{_cell(spend, 13)} {_cell(_money(decision.total_cost), 12)}"
        )

    lines.append("")
    lines.append("on hand is what is available now, including stock on the way")
    lines.append("cost is holding plus ordering plus the expected stockout")
    return "\n".join(lines)


def render_decision(decision: ReorderDecision, product: Product) -> str:
    """One product's decision, with every number behind it."""
    action = "ORDER" if decision.should_order else "HOLD"

    lines = [
        f"DECISION: {decision.name} ({decision.sku})",
        "=" * 60,
        "",
        f"  action        {action}",
        f"  order         {decision.order_quantity} units",
        f"  reorder point {decision.reorder_point} units",
        f"  target        {decision.order_up_to} units",
        "",
        "DEMAND",
        f"  average demand   {decision.average_demand:.2f} per period",
        f"  average sold     {decision.average_sold:.2f} per period",
        f"  demand used      {decision.expected_demand:.2f} per period",
        f"  biggest period   {decision.peak_demand} units",
        f"  lost to stockout {product.total_lost} units",
        "",
        "COST",
        f"  holding        {_money(decision.holding_cost)}",
        f"  ordering       {_money(decision.ordering_cost)}",
        f"  expected stockout {_money(decision.expected_stockout_cost)}",
        f"  expected write off {_money(decision.expected_write_off_cost)}",
        f"  purchase       {_money(decision.purchase_cost)}",
        f"  total          {_money(decision.total_cost)}",
    ]

    if decision.reasons:
        lines.append("")
        lines.append("WHY")
        for reason in decision.reasons:
            lines.append(f"  - {reason}")

    return "\n".join(lines)


def render_summary(
    decisions: list[ReorderDecision],
    total_cost: Decimal,
    total_purchase: Decimal,
) -> str:
    """The whole plan in a few lines."""
    ordering = [d for d in decisions if d.should_order]
    holding = sum((d.holding_cost for d in decisions), Decimal("0"))
    stockout = sum((d.expected_stockout_cost for d in decisions), Decimal("0"))
    ordering_cost = sum((d.ordering_cost for d in decisions), Decimal("0"))
    write_off = sum((d.expected_write_off_cost for d in decisions), Decimal("0"))

    lines = [
        "PLAN SUMMARY",
        "=" * 60,
        "",
        f"  products considered   {len(decisions)}",
        f"  orders to place       {len(ordering)}",
        f"  units to order        {sum(d.order_quantity for d in ordering)}",
        f"  spend on stock        {_money(total_purchase)}",
        "",
        "COST OF THE PLAN",
        f"  holding              {_money(holding)}",
        f"  ordering             {_money(ordering_cost)}",
        f"  expected stockout     {_money(stockout)}",
        f"  expected write off    {_money(write_off)}",
        f"  total                {_money(total_cost)}",
    ]

    constrained = [d for d in decisions if d.constrained]
    if constrained:
        lines.append("")
        lines.append("  NOTE: some products were cut back to stay within a limit.")
        for decision in constrained:
            lines.append(f"    - {decision.name}")

    # A plan that cannot cover its own peak demand is the most
    # dangerous thing on the page, so it goes last and it is loud.
    short = [d for d in decisions if not d.covers_peak]
    if short:
        lines.append("")
        lines.append("  WARNING: the plan does not cover the busiest period for:")
        for decision in short:
            lines.append(
                f"    - {decision.name}: target {decision.order_up_to} units "
                f"against a peak of {decision.peak_demand}"
            )

    # Stock that will be written off is money already spent and
    # already lost. It is not a risk the plan is taking; it is a loss
    # the plan is sitting on. It gets its own warning.
    excess = [d for d in decisions if d.has_excess_stock]
    if excess:
        lines.append("")
        lines.append("  WARNING: stock that will not sell in time and will be written off:")
        for decision in excess:
            lines.append(
                f"    - {decision.name}: {decision.units_to_write_off} units "
                f"worth {_money(decision.expected_write_off_cost)}"
            )

    # Stock that is still good but is past the age the business will
    # put up with. It is not a loss yet, but it has to be moved.
    to_clear = [d for d in decisions if d.units_to_clear > 0]
    if to_clear:
        lines.append("")
        lines.append("  NOTE: stock past the age limit that has to be cleared:")
        for decision in to_clear:
            lines.append(
                f"    - {decision.name}: {decision.units_to_clear} units "
                "still on the shelf"
            )

    return "\n".join(lines)
