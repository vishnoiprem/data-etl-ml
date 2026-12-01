"""The reports: what the finance manager actually reads.

Four reports: the headline numbers, the findings, the money that went
out against the money that was owed, and what is still owed to the
merchant.
"""

from __future__ import annotations

from .model import AuditResult, EarlyPaymentResult

WIDTH = 78


def _money(amount: float) -> str:
    return f"{amount:,.2f}"


def _cell(text: str, width: int) -> str:
    """A value in a column of a fixed width.

    A value too long for the column is cut short and marked, so that
    the columns stay in line.
    """
    text = text or "-"
    if len(text) <= width:
        return text.ljust(width)
    return text[: width - 1] + "…"


def _wrapped(text: str, indent: str, width: int) -> list[str]:
    """A sentence broken across lines to fit the width of the page."""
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


def render_summary(result: AuditResult) -> str:
    """The headline numbers."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  THE SPEND AUDIT")
    lines.append("=" * WIDTH)
    lines.append("")
    lines.append(f"  As at {result.as_of.strftime('%d %b %Y')}")
    lines.append("")
    lines.append("  THE NUMBERS")
    lines.append("-" * (WIDTH - 2))
    lines.append(f"  {'Invoiced':<28}{_money(result.total_invoiced):>22}")
    lines.append(f"  {'Paid out':<28}{_money(result.total_paid):>22}")
    lines.append("")
    lines.append(f"  {'Paid twice':<28}{_money(result.total_duplicated):>22}")
    lines.append(f"  {'  of which can be reversed':<28}{_money(result.recoverable):>22}")
    lines.append(f"  {'  of which has gone':<28}{_money(result.unrecoverable):>22}")
    lines.append(f"  {'Overpaid':<28}{_money(result.total_overpaid):>22}")
    lines.append(f"  {'Short paid':<28}{_money(result.total_short):>22}")
    lines.append(f"  {'Invoiced but not paid':<28}{_money(result.total_unpaid):>22}")
    lines.append("")
    lines.append(f"  {'Findings':<28}{len(result.findings):>22}")
    lines.append("")
    lines.append("  THE VERDICT")
    lines.append("-" * (WIDTH - 2))
    lines.extend(_wrapped(_verdict(result), indent="    ", width=WIDTH))
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def _verdict(result: AuditResult) -> str:
    """What the audit is worth, in a sentence."""
    if not result.findings:
        return "Nothing to report. The money out matches the money owed."

    if result.recoverable > 0:
        return (
            f"{_money(result.recoverable)} of duplicated payments can be "
            f"reversed, and {_money(result.unrecoverable)} has gone. "
            f"Chase the first and write off the second."
        )

    if result.total_duplicated > 0:
        return (
            f"{_money(result.total_duplicated)} went out twice, and none of "
            f"it can be reversed. It has to be written off."
        )

    return (
        f"{len(result.findings)} things to put right, "
        f"{_money(result.total_paid - result.total_invoiced + result.total_short)} "
        f"of them money that should not have gone out."
    )


def render_findings(result: AuditResult) -> str:
    """The findings, in the order they should be dealt with."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  WHAT NEEDS DEALING WITH")
    lines.append("=" * WIDTH)
    lines.append("")

    if not result.findings:
        lines.append("  Nothing to report.")
        lines.append("")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    lines.append(
        "  " + f"{_cell('KIND', 24)}{'AMOUNT':>14}{'REVERSIBLE':>14}"
    )
    lines.append("  " + "-" * (WIDTH - 2))

    for finding in result.findings:
        reversible = ""
        if finding.kind == "duplicate payment":
            reversible = "yes" if finding.payments[0].method.is_reversible else "no"
        lines.append(
            "  " + f"{_cell(finding.kind, 24)}{_money(finding.amount):>14}"
            f"{reversible:>14}"
        )
        for line in _wrapped(finding.detail, indent="      ", width=WIDTH):
            lines.append(line)

    lines.append("")
    lines.append("  " + "-" * (WIDTH - 2))
    for label, amount in _what_the_money_means(result):
        lines.append(f"  {label:<38}{_money(amount):>14}")
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def _what_the_money_means(result: AuditResult) -> list[tuple[str, float]]:
    """What the findings mean for the merchant's money, kept apart.

    The findings are four different kinds of thing, and adding them
    together gives a number that means nothing. Money that can be
    recovered is not money that has gone, and money the merchant owes
    a supplier is not money at stake at all: it is money they have not
    paid yet. So each kind is totalled on its own line, and the lines
    that came out at zero are left off.
    """
    by_kind: dict[str, float] = {}
    for finding in result.findings:
        by_kind[finding.kind] = by_kind.get(finding.kind, 0.0) + finding.amount

    lines = [
        ("CAN BE RECOVERED", result.recoverable),
        ("HAS GONE, TO BE WRITTEN OFF", result.unrecoverable),
        ("OWED TO SUPPLIERS", by_kind.get("short payment", 0.0) + by_kind.get("unpaid invoice", 0.0)),
        ("PAID IN ERROR", by_kind.get("overpayment", 0.0)),
        ("PAID WITH NO INVOICE", by_kind.get("payment with no invoice", 0.0)),
    ]
    return [(label, amount) for label, amount in lines if amount > 0]


def render_breaks(result: AuditResult) -> str:
    """The payments where the wrong amount went out."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  THE WRONG AMOUNT WENT OUT")
    lines.append("=" * WIDTH)
    lines.append("")

    if not result.breaks:
        lines.append("  Every payment was for the right amount.")
        lines.append("")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    lines.append(
        "  " + f"{_cell('INVOICE', 14)}{_cell('SUPPLIER', 24)}"
        f"{_cell('FINDING', 16)}{'DIFFERENCE':>14}"
    )
    lines.append("  " + "-" * (WIDTH - 2))

    for match in result.breaks:
        label = "Overpaid" if match.status.is_overpaid else "Short paid"
        lines.append(
            "  " + f"{_cell(match.invoice.number, 14)}"
            f"{_cell(match.invoice.supplier.name, 24)}{_cell(label, 16)}"
            f"{_money(match.difference):>14}"
        )

    lines.append("")
    lines.append("  " + "-" * (WIDTH - 2))
    lines.append(f"  {'OVERPAID':<48}{_money(result.total_overpaid):>14}")
    lines.append(f"  {'SHORT PAID, STILL OWED':<48}{_money(result.total_short):>14}")
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_unpaid(result: AuditResult) -> str:
    """The invoices that were never paid."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  WHAT WAS INVOICED AND NOT PAID")
    lines.append("=" * WIDTH)
    lines.append("")

    if not result.unpaid:
        lines.append("  Everything invoiced has been paid.")
        lines.append("")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    lines.append(
        "  " + f"{_cell('INVOICE', 14)}{_cell('SUPPLIER', 26)}"
        f"{_cell('DUE', 16)}{'AMOUNT':>14}"
    )
    lines.append("  " + "-" * (WIDTH - 2))

    for invoice in result.unpaid:
        lines.append(
            "  " + f"{_cell(invoice.number, 14)}{_cell(invoice.supplier.name, 26)}"
            f"{_cell(invoice.due_on.strftime('%d %b %Y'), 16)}"
            f"{_money(invoice.amount):>14}"
        )

    lines.append("")
    lines.append("  " + "-" * (WIDTH - 2))
    lines.append(f"  {'NOT PAID':<56}{_money(result.total_unpaid):>14}")
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_early_payment(result: EarlyPaymentResult) -> str:
    """Which invoices are worth paying early, and which are not.

    A discount that does not pay for itself is still a discount, and
    a merchant who takes every one of them is quietly paying to
    borrow money it already has. So the ones that are not worth
    taking are shown too, with the reason.

    The offers that have already closed are shown as well, with the
    day they closed on. Leaving them out would leave the merchant
    thinking an offer it was sent is still on the table.
    """
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  WORTH PAYING EARLY")
    lines.append("=" * WIDTH)
    lines.append("")

    decisions = result.decisions
    if not decisions and not result.closed:
        lines.append("  No supplier is offering an early payment discount.")
        lines.append("")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    # The columns are sized so the whole table is exactly the width
    # of the page. A money column has to take a value like
    # "123,456.78", which is ten characters, so the money columns are
    # ten wide and the text columns make up the rest.
    lines.append(
        "  " + f"{_cell('INVOICE', 14)}{_cell('SUPPLIER', 22)}"
        f"{_cell('VERDICT', 10)}{'DISCOUNT':>10}{'COST':>10}{'NET':>10}"
    )
    lines.append("  " + "-" * (WIDTH - 2))

    for decision in decisions:
        verdict = "take it" if decision.is_worth_it else "leave it"
        lines.append(
            "  " + f"{_cell(decision.invoice.number, 14)}"
            f"{_cell(decision.invoice.supplier.name, 22)}"
            f"{_cell(verdict, 10)}"
            f"{_money(decision.discount):>10}"
            f"{_money(decision.cost_of_early):>10}"
            f"{_money(decision.net):>10}"
        )

    lines.append("")
    lines.append("  " + "-" * (WIDTH - 2))
    lines.append(
        f"  {'WORTH TAKING':<56}"
        f"{_money(sum(d.net for d in result.worth_taking)):>20}"
    )
    lines.append(
        f"  {'NOT WORTH TAKING':<56}"
        f"{_money(sum(d.net for d in result.not_worth_taking)):>20}"
    )

    if result.closed:
        lines.append("")
        lines.append("")
        lines.append("=" * WIDTH)
        lines.append("  OFFERS THAT HAVE CLOSED")
        lines.append("=" * WIDTH)
        lines.append("")
        # The columns are sized so the whole table is exactly the
        # width of the page: fourteen, twenty-two, twenty and twenty
        # makes seventy-six, plus the two spaces of the indent.
        lines.append(
            "  " + f"{_cell('INVOICE', 14)}{_cell('SUPPLIER', 22)}"
            f"{_cell('CLOSED ON', 20)}{'DISCOUNT MISSED':>20}"
        )
        lines.append("  " + "-" * (WIDTH - 2))
        for offer in result.closed:
            lines.append(
                "  " + f"{_cell(offer.invoice.number, 14)}"
                f"{_cell(offer.invoice.supplier.name, 22)}"
                f"{_cell(offer.closed_on.strftime('%d %b %Y'), 20)}"
                f"{_money(offer.discount):>20}"
            )
        lines.append("")
        lines.append("  " + "-" * (WIDTH - 2))
        lines.append(
            f"  {'DISCOUNT MISSED':<56}"
            f"{_money(sum(o.discount for o in result.closed)):>20}"
        )

    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"
