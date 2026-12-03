"""What the reader sees.

The report is where a set of numbers becomes advice, and the rules it
has to obey are about the reader rather than about the arithmetic:

- every figure says **which value it is** -- the declared price, the
  customs value, the authority's value -- because the difference
  between them is the whole risk;
- the **duty paid** and the **duty owed** are two separate numbers and
  are never merged;
- the **adjustments** are shown as their own line, because a reader
  who cannot see them cannot check the customs value;
- the **method** is stated, because a customs value arrived at by the
  deductive method is a different claim from one arrived at by the
  transaction value; and
- every shipment the tool judges is **shown somewhere**.
"""

from __future__ import annotations

from .engine import Book
from .model import Exposure, Method, Severity, Status

#: What each status means, in the reader's terms.
STATUS_MEANINGS: tuple[tuple[Status, str], ...] = (
    (
        Status.REVALUED,
        "the authority will value the goods above the declared price, and the"
        " duty goes up",
    ),
    (
        Status.UNSUPPORTED,
        "the seller and the buyer are related and the price has not been"
        " supported, so it cannot be used",
    ),
    (
        Status.RECONSTRUCTED,
        "there was no sale to value, so the value has to be rebuilt",
    ),
    (
        Status.UNDER_PAID,
        "the valuation is accepted, but the duty on it has not been paid",
    ),
    (
        Status.CLEAR,
        "the declared price is accepted and the duty on it has been paid",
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

#: What each method means, in the reader's terms.
METHOD_MEANINGS: tuple[tuple[Method, str], ...] = (
    (
        Method.TRANSACTION_VALUE,
        "the price actually paid or payable",
    ),
    (
        Method.IDENTICAL,
        "the price of identical goods sold to unrelated buyers",
    ),
    (
        Method.SIMILAR,
        "the price of similar goods sold to unrelated buyers",
    ),
    (
        Method.DEDUCTIVE,
        "the price the business charges, worked backwards through the margin",
    ),
    (
        Method.COMPUTED,
        "the price built up from the cost of the goods and a profit",
    ),
    (
        Method.FALLBACK,
        "the way out when nothing else works",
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
    valuation = exposure.valuation
    lines: list[str] = []

    lines.append(f"  {valuation.valuation_id}  {valuation.description}")
    lines.append(f"    {exposure.reason_text}")
    lines.append(f"    {'status':<26} {exposure.status.value}")
    lines.append(f"    {'severity':<26} {exposure.severity.value}")
    lines.append(f"    {'method used':<26} {exposure.method.value}")

    if valuation.related_party:
        lines.append(f"    {'seller and buyer':<26} related")

    # The values, kept apart. Which value a figure is on is the whole
    # question.
    lines.append(
        f"    {'declared price':<26}"
        f" {money(exposure.declared_value):>16}"
    )
    if exposure.adjustments:
        lines.append(
            f"    {'the authority adds':<26}"
            f" {money(exposure.adjustments):>16}"
        )
    lines.append(
        f"    {'customs value':<26}"
        f" {money(exposure.customs_value):>16}"
    )
    lines.append(
        f"    {'the authority values it at':<26}"
        f" {money(exposure.fair_value):>16}"
    )
    if exposure.customs_value > 0:
        lines.append(
            f"    {'the authority over the customs value':<26}"
            f" {exposure.revaluation_ratio:>15.2f}x"
        )
    else:
        # There is no customs value to compare against, so there is no
        # ratio. Saying 1.00x would be a claim that the two values are
        # the same, and one of them is nothing.
        lines.append(
            f"    {'the authority over the customs value':<26}"
            f" {'no customs value':>16}"
        )

    # The duty paid and the duty owed: two numbers.
    lines.append(
        f"    {'duty at ' + _rate(valuation.duty_rate) + ' on the customs value':<26}"
        f" {money(exposure.duty_at_declared):>16}"
    )
    lines.append(
        f"    {'duty at ' + _rate(valuation.duty_rate) + ' on the authority value':<26}"
        f" {money(exposure.duty_at_fair):>16}"
    )
    lines.append(
        f"    {'duty already paid':<26}"
        f" {money(valuation.duty_paid):>16}"
    )
    lines.append(
        f"    {'still owed':<26}"
        f" {money(exposure.shortfall):>16}"
    )
    if exposure.cover > 0 or exposure.shortfall > 0:
        lines.append(
            f"    {'the duty is covered by':<26}"
            f" {exposure.cover * 100:>15.1f}%"
        )

    lines.append(f"    {'units':<26} {_quantity(exposure.quantity):>16}")

    if valuation.note:
        lines.append(f"    {valuation.note}")

    lines.append(f"    WHAT TO DO  {exposure.action_text}")

    return lines


def render_book(book: Book) -> str:
    """The whole book, as the reader sees it."""
    lines: list[str] = []

    lines.append("THE SHIPMENTS")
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

    lines.append("WHAT THE METHODS MEAN")
    for method, meaning in METHOD_MEANINGS:
        lines.append(f"  {method.value:<20} {meaning}")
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
        f"  {book.total_shortfall:,.2f} is still owed on top of the duties paid"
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
        lines.append(f"  {exposure.valuation.valuation_id} - {exposure.reason_text}")
    return lines


def _action_lines(book: Book) -> list[str]:
    """What to do about each shipment."""
    lines: list[str] = []
    lines.append("WHAT TO DO")

    if not book.problems:
        lines.append("  nothing here is worth acting on")
        return lines

    for exposure in book.problems:
        lines.append(f"  {exposure.valuation.valuation_id} - {exposure.action_text}")
    return lines


def render_exposures(book: Book) -> str:
    """Every shipment in full."""
    parts = []
    for exposure in book.exposures:
        lines = [f"THE SHIPMENT  {exposure.valuation.valuation_id}"]
        lines.extend(render_exposure(exposure))
        parts.append("\n".join(lines))
    return "\n\n".join(parts)


def render_report(book: Book) -> str:
    """The whole book, in full: the summary and every shipment."""
    return "\n\n".join([render_book(book), render_exposures(book)])
