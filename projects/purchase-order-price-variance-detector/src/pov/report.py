"""What the reader sees.

The report answers four questions for each purchase order:

1. **What was agreed** -- the unit price the business had a contract
   for, at the quantity it ordered.
2. **What was charged** -- and the difference between the two.
3. **What the business can get back** -- after the share it expects
   to recover.
4. **What to do** -- including the orders where there is nothing to
   compare against, which is the finding in itself.
"""

from __future__ import annotations

from .engine import Book
from .model import (
    OrderVerdict,
    VarianceKind,
    Verdict,
)

LINE = "=" * 74


def money(amount: float) -> str:
    """A sum of money, with thousands separators."""
    return f"{amount:,.2f}"


def render_order(verdict: OrderVerdict) -> list[str]:
    """One purchase order, rendered."""
    order = verdict.order
    policy = verdict.policy

    lines = [
        LINE,
        f"{order.reference} - {order.supplier}",
        f"  VERDICT      {verdict.verdict.value.upper()}",
        f"  WHY          {verdict.reason_text}",
        "",
        f"  THE ORDER",
        f"    {order.part}, {order.quantity:,.0f} ordered",
        f"    charged                    {money(order.charged_unit_price)} a unit",
    ]

    if verdict.kind is VarianceKind.UNPRICED:
        lines.append(
            f"    agreed                     there is no agreed price"
        )
    else:
        lines.append(
            f"    agreed                     {money(verdict.agreed_unit_price)} a unit"
        )

    lines.append("")
    lines.append("  THE VARIANCE")
    if verdict.kind is VarianceKind.UNPRICED:
        lines.append(
            f"    there is nothing to compare against, so there is no variance"
        )
    elif verdict.kind is VarianceKind.NONE:
        lines.append(
            f"    none                        the price charged is the price agreed"
        )
    else:
        lines.append(
            f"    a unit                      {money(verdict.unit_variance)}"
            f" {'over' if verdict.unit_variance > 0 else 'under'}"
        )
        lines.append(
            f"    on the order                {money(verdict.total_variance)}"
        )

    if verdict.undelivered_value > 0:
        lines.append(
            f"    never delivered             {verdict.undelivered_quantity:,.0f}"
            f" units, worth {money(verdict.undelivered_value)}"
        )

    lines.append("")
    lines.append("  WHAT IT CAN GET BACK")
    if verdict.recoverable > 0:
        lines.append(
            f"    it would collect             {money(verdict.recoverable)}"
            f" at {policy.recovery_rate * 100:g}% recovery rate"
        )
    elif verdict.kind is VarianceKind.UNDERPAY:
        lines.append(
            f"    nothing -- it was charged less than it agreed, and that is"
            f" an invoice that is wrong, not money"
        )
    else:
        lines.append(
            f"    nothing -- there is nothing to get back"
        )

    lines.append("")
    lines.append("  WHAT TO DO")
    lines.append(f"    {verdict.reason_text}")
    if verdict.verdict is Verdict.CLAIM:
        lines.append(
            f"    so ask {order.supplier} to credit {money(verdict.recoverable)}"
            f" on {order.reference}"
        )
    elif verdict.verdict is Verdict.DISPUTE:
        lines.append(
            f"    so raise it with {order.supplier}, but it is not worth a"
            f" credit note on its own"
        )
    elif verdict.verdict is Verdict.MONITOR:
        lines.append(
            f"    so there is no agreed price for {order.part}, and the order"
            f" should be priced before it is placed again"
        )
    elif verdict.verdict is Verdict.UNDERCHARGED:
        lines.append(
            f"    so check the invoice before it is reversed, because the"
            f" business was undercharged"
        )
    else:
        lines.append(
            f"    so there is nothing to do about {order.reference}"
        )

    return lines


def render_book(book: Book) -> str:
    """The whole book."""
    lines: list[str] = [
        LINE,
        "  THE ORDERS",
        LINE,
        "",
    ]

    if not book.verdicts:
        lines.append("  no orders")
        return "\n".join(lines)

    lines.append(f"  {len(book.verdicts)} orders")
    lines.append(
        f"  {money(book.total_overpaid)} was overcharged in all"
    )
    if book.total_undelivered > 0:
        lines.append(
            f"  {money(book.total_undelivered)} was paid for goods that were"
            f" never delivered"
        )
    lines.append(
        f"  {money(book.total_recoverable)} is expected back in all"
    )
    lines.append(
        f"  {money(book.total_underpaid)} was undercharged, which is an"
        f" invoice that is wrong rather than money"
    )
    lines.append(
        f"  {money(book.unpriced_spend)} of spend had no agreed price at all"
        f" ({book.unpriced_share * 100:.1f}% of the book)"
    )

    worth = book.worth_claiming
    if worth:
        # The headline quotes the recoverable figure and the list
        # quotes the same figure, because they are the same list. The
        # gross overpayment is on its own line above.
        lines.append(f"  {money(book.worth_claiming_total)} would be claimed by:")
        for verdict in worth:
            lines.append(
                f"    {verdict.order.reference} - {verdict.order.supplier}"
                f" -> {money(verdict.recoverable)}"
            )
    lines.append("")

    lines.append(LINE)
    lines.append("  EVERY ORDER")
    lines.append(LINE)
    lines.append("")
    for verdict in book.verdicts:
        lines.append(f"    {verdict.order.reference} - {verdict.order.supplier}")
        lines.append(
            f"      {verdict.verdict.value.upper()} - {verdict.reason_text}"
        )
        lines.append(
            f"      {verdict.order.part}, {verdict.order.quantity:,.0f} ordered,"
            f" charged {money(verdict.order.charged_unit_price)} a unit"
        )
    lines.append("")

    lines.append(LINE)
    lines.append("  WHAT THE VERDICTS MEAN")
    lines.append(LINE)
    lines.append("")
    lines.append("  claim          the business was overcharged, and it is worth chasing")
    lines.append("  dispute        the business was overcharged, but it is a small amount")
    lines.append("  monitor        there is no agreed price behind the order")
    lines.append("  ok             the price charged is the price agreed")
    lines.append("  undercharged   the business was charged less than it agreed")

    return "\n".join(lines)


def render_report(book: Book) -> str:
    """The whole book, with every order spelled out."""
    parts = [render_book(book)]
    for verdict in book.verdicts:
        parts.append("\n".join(render_order(verdict)))
    return "\n\n".join(parts)
