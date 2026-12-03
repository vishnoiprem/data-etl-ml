"""The reports: what the merchant actually reads.

Five reports: what was collected, what is still owed, where the
payments and the invoices disagree, who paid late, what the money
does not match, and what to chase.

The columns are laid out so that a long customer name cannot run into
the column beside it. Where a name is too long it is cut short with
an ellipsis, because a report that runs its columns together is a
report nobody can read.
"""

from __future__ import annotations

from datetime import date

from .engine import chase_list
from .model import MatchPolicy, MatchStatus, Reconciliation

WIDTH = 78


def _money(amount: float) -> str:
    """A figure written the way a merchant reads it."""
    return f"{amount:,.2f}"


def _date(value: date) -> str:
    return value.strftime("%d %b %Y")


def _cell(text: str, width: int) -> str:
    """A value in a column of a fixed width.

    A value too long for the column is cut short and marked, so that
    the columns stay in line and the reader can see that something was
    cut rather than nothing being there.
    """
    text = text or "-"
    if len(text) <= width:
        return text.ljust(width)
    return text[: width - 1] + "…"


def render_summary(result: Reconciliation) -> str:
    """What was collected and what is still owed."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  THE MONEY IN")
    lines.append("=" * WIDTH)
    lines.append("")
    lines.append(f"  As at {_date(result.as_of)}")
    lines.append("")
    lines.append("  THE NUMBERS")
    lines.append("-" * (WIDTH - 2))
    lines.append(f"  {'Invoiced':<28}{_money(result.total_invoiced):>22}")
    lines.append(f"  {'Received':<28}{_money(result.total_received):>22}")
    lines.append(f"  {'Outstanding':<28}{_money(result.outstanding):>22}")
    lines.append(f"  {'Overpaid by customers':<28}{_money(result.overpaid):>22}")
    lines.append(f"  {'Unidentified payments':<28}{_money(result.unidentified):>22}")
    lines.append("")
    lines.append(f"  {'Invoices matched':<28}{result.matched_count:>22}")
    lines.append(f"  {'Findings':<28}{len(result.breaks):>22}")
    lines.append(f"  {'Paid late':<28}{len(result.late):>22}")
    lines.append(f"  {'Invoices with no payment':<28}{len(result.unmatched_invoices):>22}")
    lines.append(f"  {'Payments with no invoice':<28}{len(result.unmatched_payments):>22}")
    lines.append(f"  {'Written off':<28}{len(result.written_off):>22}")
    lines.append("")
    lines.append("  THE VERDICT")
    lines.append("-" * (WIDTH - 2))
    lines.append(f"    {_verdict(result)}")
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def _verdict(result: Reconciliation) -> str:
    """What the numbers mean, in a sentence."""
    if result.outstanding <= 0:
        return "Everything invoiced has been paid."

    share = result.outstanding / result.total_invoiced if result.total_invoiced else 0
    if share < 0.05:
        return (
            f"{_money(result.outstanding)} is still outstanding, which is "
            "under 5% of what was invoiced."
        )
    if share < 0.20:
        return (
            f"{_money(result.outstanding)} is still outstanding, which is "
            "under a fifth of what was invoiced."
        )
    return (
        f"{_money(result.outstanding)} is still outstanding, which is "
        "a fifth or more of what was invoiced."
    )


def render_outstanding(result: Reconciliation) -> str:
    """What is owed and by whom."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  WHAT IS STILL OWED")
    lines.append("=" * WIDTH)
    lines.append("")

    owed: list[tuple[object, float, date]] = []
    for invoice in result.unmatched_invoices:
        owed.append((invoice, invoice.amount, invoice.due_on))
    for match in result.matches:
        if match.status is MatchStatus.SHORT:
            owed.append((match.invoice, -match.difference, match.invoice.due_on))

    owed.sort(key=lambda row: (row[2], row[0].number))

    if not owed:
        lines.append("  Nothing is outstanding.")
    else:
        lines.append(
            "  " + f"{_cell('INVOICE', 14)}{_cell('CUSTOMER', 26)}"
            f"{_cell('DUE', 14)}{'AMOUNT':>14}"
        )
        lines.append("  " + "-" * (WIDTH - 2))
        for invoice, amount, due in owed:
            lines.append(
                "  " + f"{_cell(invoice.number, 14)}{_cell(invoice.customer, 26)}"
                f"{_cell(_date(due), 14)}{_money(amount):>14}"
            )

    lines.append("")
    lines.append("  " + "-" * (WIDTH - 2))
    lines.append(f"  {'TOTAL OUTSTANDING':<52}{_money(result.outstanding):>14}")
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_breaks(result: Reconciliation) -> str:
    """The pairs where money is wrong."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  WHERE THE MONEY IS WRONG")
    lines.append("=" * WIDTH)
    lines.append("")

    if not result.breaks:
        lines.append("  Every payment matches an invoice exactly.")
        lines.append("")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    lines.append(
        "  " + f"{_cell('INVOICE', 14)}{_cell('CUSTOMER', 24)}"
        f"{_cell('FINDING', 14)}{'DIFFERENCE':>14}"
    )
    lines.append("  " + "-" * (WIDTH - 2))

    for match in result.breaks:
        lines.append(
            "  " + f"{_cell(match.invoice.number, 14)}"
            f"{_cell(match.invoice.customer, 24)}"
            f"{_cell(_status_label(match.status), 14)}{_money(match.difference):>14}"
        )

    lines.append("")
    lines.append("  " + "-" * (WIDTH - 2))
    short_total = sum(-m.difference for m in result.breaks if m.status is MatchStatus.SHORT)
    over_total = sum(
        m.difference for m in result.breaks if m.status is MatchStatus.OVERPAID
    )
    lines.append(f"  {'SHORT PAID, STILL OWED':<50}{_money(short_total):>14}")
    lines.append(f"  {'OVERPAID, TO BE RETURNED':<50}{_money(over_total):>14}")
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def _status_label(status: MatchStatus) -> str:
    """How a finding is described."""
    if status is MatchStatus.SHORT:
        return "Short paid"
    if status is MatchStatus.OVERPAID:
        return "Overpaid"
    if status is MatchStatus.LATE:
        return "Late"
    return "Matched"


def render_late(result: Reconciliation) -> str:
    """Who paid late, and how late.

    The money arrived, so these are not findings. They are worth
    knowing because a customer who always pays late is a customer the
    merchant has to plan around.
    """
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  WHO PAID LATE")
    lines.append("=" * WIDTH)
    lines.append("")

    if not result.late:
        lines.append("  Everyone paid on time.")
        lines.append("")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    lines.append(
        "  " + f"{_cell('INVOICE', 14)}{_cell('CUSTOMER', 26)}"
        f"{_cell('DAYS LATE', 12)}{'AMOUNT':>14}"
    )
    lines.append("  " + "-" * (WIDTH - 2))

    late = sorted(result.late, key=lambda m: m.invoice.due_on)
    for match in late:
        days_late = (match.payment.received_on - match.invoice.due_on).days
        lines.append(
            "  " + f"{_cell(match.invoice.number, 14)}"
            f"{_cell(match.invoice.customer, 26)}"
            f"{days_late:<12}{_money(match.invoice.amount):>14}"
        )

    lines.append("")
    lines.append("  " + "-" * (WIDTH - 2))
    lines.append(
        f"  {'TOTAL PAID LATE':<52}{_money(sum(m.invoice.amount for m in late)):>14}"
    )
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_unidentified(result: Reconciliation) -> str:
    """The payments that match no invoice at all."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  MONEY THAT DOES NOT MATCH AN INVOICE")
    lines.append("=" * WIDTH)
    lines.append("")

    if not result.unmatched_payments:
        lines.append("  Every payment matches an invoice.")
        lines.append("")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    lines.append(
        "  " + f"{_cell('RECEIVED', 14)}{_cell('REFERENCE', 18)}"
        f"{_cell('CUSTOMER', 24)}{'AMOUNT':>14}"
    )
    lines.append("  " + "-" * (WIDTH - 2))

    for payment in sorted(result.unmatched_payments, key=lambda p: p.received_on):
        lines.append(
            "  " + f"{_cell(_date(payment.received_on), 14)}"
            f"{_cell(payment.reference, 18)}{_cell(payment.customer, 24)}"
            f"{_money(payment.amount):>14}"
        )

    lines.append("")
    lines.append("  " + "-" * (WIDTH - 2))
    lines.append(
        f"  {'TOTAL UNIDENTIFIED':<52}{_money(result.unidentified):>14}"
    )
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_chase(result: Reconciliation, policy: MatchPolicy | None = None) -> str:
    """What to chase, and what to write off."""
    policy = policy or MatchPolicy()
    chase = chase_list(result, policy)

    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  WHAT TO CHASE")
    lines.append("=" * WIDTH)
    lines.append("")

    if not chase:
        lines.append("  There is nothing worth chasing.")
    else:
        lines.append(
            "  " + f"{_cell('INVOICE', 14)}{_cell('CUSTOMER', 26)}"
            f"{_cell('DAYS LATE', 12)}{'AMOUNT':>14}"
        )
        lines.append("  " + "-" * (WIDTH - 2))

        for item in sorted(chase, key=lambda c: c.due_on):
            days_late = (result.as_of - item.due_on).days
            lines.append(
                "  " + f"{_cell(item.number, 14)}{_cell(item.customer, 26)}"
                f"{days_late:<12}{_money(item.amount_owed):>14}"
            )

        lines.append("")
        lines.append("  " + "-" * (WIDTH - 2))
        lines.append(
            f"  {'TOTAL TO CHASE':<50}"
            f"{_money(sum(c.amount_owed for c in chase)):>14}"
        )

    if result.written_off:
        lines.append("")
        lines.append("  WRITTEN OFF")
        lines.append("  " + "-" * (WIDTH - 2))
        for invoice in sorted(result.written_off, key=lambda i: i.due_on):
            days_late = (result.as_of - invoice.due_on).days
            lines.append(
                "  " + f"{_cell(invoice.number, 14)}{_cell(invoice.customer, 26)}"
                f"{days_late:<12}{_money(invoice.amount):>14}"
            )

    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"
