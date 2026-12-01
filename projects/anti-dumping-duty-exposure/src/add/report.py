"""What the reader sees.

The report is where a set of numbers becomes advice, and the rules it
has to obey are about the reader rather than about the arithmetic:

- every figure says **which base it is on** -- the declared value or
  the authority's value -- because the difference between the two is
  the whole risk;
- the **deposit**, the **final duty** and what is **still owed** are
  three separate numbers and are never merged;
- the **cap** is shown, because a shipment that crosses a cap is
  charged at two different rates and the reader has to know that;
- a **forecast** is never introduced as a fact; and
- every shipment the tool judges is **shown somewhere**.
"""

from __future__ import annotations

from .engine import Book
from .model import Exposure, Severity, Status

#: What each status means, in the reader's terms.
STATUS_MEANINGS: tuple[tuple[Status, str], ...] = (
    (
        Status.REPRICING,
        "the authority's value is so far above the declaration that the"
        " declaration cannot be used",
    ),
    (
        Status.EXPOSURE,
        "the money put up against the duty does not reach the assessment",
    ),
    (
        Status.UNDER_DEPOSITED,
        "the money put up against the duty mostly reaches it, but the base"
        " is wrong",
    ),
    (
        Status.CLEAR,
        "the money put up against the duty reaches it and the base is right",
    ),
    (
        Status.UNKNOWN,
        "not enough is known to say",
    ),
)

#: What each severity means, in the reader's terms.
SEVERITY_MEANINGS: tuple[tuple[Severity, str], ...] = (
    (
        Severity.CRITICAL,
        "the business is about to be presented with a bill it has not"
        " budgeted for",
    ),
    (
        Severity.HIGH,
        "the exposure has to be set aside",
    ),
    (
        Severity.MEDIUM,
        "worth watching",
    ),
    (
        Severity.LOW,
        "worth knowing, not worth acting on",
    ),
    (
        Severity.NONE,
        "nothing here is wrong",
    ),
)


def money(amount: float) -> str:
    """A money amount, the way a business writes it."""
    return f"{amount:,.2f}"


def _quantity(amount: float) -> str:
    """A quantity of things, the way a business writes it."""
    return f"{amount:,.2f}"


def _rate(rate: float) -> str:
    """A rate, at a precision a person can use."""
    return f"{rate * 100:.1f}%"


def render_exposure(exposure: Exposure) -> list[str]:
    """One shipment, as the reader sees it."""
    shipment = exposure.shipment
    order = shipment.order
    lines: list[str] = []

    lines.append(f"  {order.order_id}  {order.description}")
    lines.append(f"    {exposure.reason_text}")
    lines.append(f"    {'status':<26} {exposure.status.value}")
    lines.append(f"    {'severity':<26} {exposure.severity.value}")

    # The two bases, kept apart. The difference between them is the
    # risk, so it has to be visible.
    lines.append(
        f"    {'declared value':<26}"
        f" {money(exposure.declared_value):>16}"
    )
    lines.append(
        f"    {'authority value':<26}"
        f" {money(exposure.authority_value):>16}"
    )
    lines.append(
        f"    {'authority over declared':<26}"
        f" {exposure.repricing_ratio:>15.2f}x"
    )

    # The deposit, the duty and what is still owed: three numbers.
    lines.append(
        f"    {'cash deposit at ' + _rate(order.cash_deposit_rate):<26}"
        f" {money(exposure.cash_deposit):>16}"
    )
    if order.cap_quantity > 0:
        # A capped measure is charged at two rates, so the duty cannot
        # be labelled with one of them.
        lines.append(
            f"    {'duty under the cap at ' + _rate(order.under_cap_rate):<26}"
            f" {money(exposure.duty_under_cap):>16}"
        )
        lines.append(
            f"    {'duty over the cap at ' + _rate(order.final_rate):<26}"
            f" {money(exposure.duty_over_cap):>16}"
        )
    lines.append(
        f"    {'final duty':<26}"
        f" {money(exposure.final_duty):>16}"
    )
    lines.append(
        f"    {'deposit already paid':<26}"
        f" {money(shipment.deposit_paid):>16}"
    )
    lines.append(
        f"    {'put up against it':<26}"
        f" {money(exposure.covered):>16}"
    )
    lines.append(
        f"    {'still owed':<26}"
        f" {money(exposure.shortfall):>16}"
    )
    if exposure.final_duty > 0:
        lines.append(
            f"    {'the duty is covered by':<26}"
            f" {exposure.cover * 100:>15.1f}%"
        )

    # The cap, when there is one.
    if order.cap_quantity > 0:
        lines.append(
            f"    {'under the cap':<26}"
            f" {_quantity(exposure.units_under_cap):>16} units"
        )
        lines.append(
            f"    {'over the cap':<26}"
            f" {_quantity(exposure.units_over_cap):>16} units"
        )
    lines.append(f"    {'units':<26} {_quantity(exposure.quantity):>16}")

    if shipment.note:
        lines.append(f"    {shipment.note}")

    lines.append(f"    WHAT TO DO  {exposure.action_text}")

    return lines


def render_book(book: Book) -> str:
    """The whole book, as the reader sees it."""
    lines: list[str] = []

    lines.append("THE ORDERS")
    lines.append(f"  {len(book.exposures)} shipments")
    lines.append("")

    lines.extend(_headline_lines(book))
    lines.append("")

    lines.extend(_problem_lines(book))
    lines.append("")

    lines.extend(_action_lines(book))
    lines.append("")

    lines.append("WHAT THE STATUSES MEAN")
    for status, meaning in STATUS_MEANINGS:
        lines.append(f"  {status.value:<20} {meaning}")
    lines.append("")

    lines.append("WHAT THE SEVERITIES MEAN")
    for severity, meaning in SEVERITY_MEANINGS:
        lines.append(f"  {severity.value:<20} {meaning}")
    lines.append("")

    return "\n".join(lines)


def _headline_lines(book: Book) -> list[str]:
    """The headline figures.

    The figures have to reconcile. The count of shipments that are a
    problem, the money still owed and the worst severity all cover the
    same shipments, and the reader has to be able to add them up.
    """
    lines: list[str] = []

    if not book.exposures:
        lines.append("  there are no shipments to look at")
        return lines

    problems = book.problems

    lines.append(
        f"  {len(book.exposures)} shipments, {len(problems)} of them worth acting on"
    )
    lines.append(
        f"  {book.total_shortfall:,.2f} is still owed on top of the deposits"
    )
    lines.append(f"  the worst of them is {book.worst_severity.value}")
    return lines


def _problem_lines(book: Book) -> list[str]:
    """The shipments worth telling someone about."""
    lines: list[str] = []
    lines.append("WHAT NEEDS ATTENTION")

    problems = book.problems
    if not problems:
        lines.append("  none")
        return lines

    for exposure in problems:
        lines.append(f"  {exposure.order.order_id} - {exposure.reason_text}")
    return lines


def _action_lines(book: Book) -> list[str]:
    """What to do about each shipment."""
    lines: list[str] = []
    lines.append("WHAT TO DO")

    if not book.problems:
        lines.append("  nothing here is worth acting on")
        return lines

    for exposure in book.problems:
        lines.append(f"  {exposure.order.order_id} - {exposure.action_text}")
    return lines


def render_exposures(book: Book) -> str:
    """Every shipment in full."""
    parts = []
    for exposure in book.exposures:
        lines = [f"THE SHIPMENT  {exposure.order.order_id}"]
        lines.extend(render_exposure(exposure))
        parts.append("\n".join(lines))
    return "\n\n".join(parts)


def render_report(book: Book) -> str:
    """The whole book, in full: the summary and every shipment."""
    return "\n\n".join([render_book(book), render_exposures(book)])
