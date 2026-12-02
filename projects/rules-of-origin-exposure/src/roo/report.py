"""What the reader sees.

The report is where a set of numbers becomes advice, and the rules it
has to obey are about the reader rather than about the arithmetic:

- every figure says **which duty it is** -- the duty at the
  preferential rate, the duty at the standard rate, the duty paid --
  because the difference between them is the whole risk;
- the **preference at stake** is stated as its own number, so the
  reader knows what is being lost;
- the **rule** is named, because a claim that failed a value tolerance
  is a different problem from one that failed because the goods went
  through another country; and
- every shipment the tool judges is **shown somewhere**.
"""

from __future__ import annotations

from .engine import Book
from .model import Exposure, RuleKind, Severity, Status

#: What each status means, in the reader's terms.
STATUS_MEANINGS: tuple[tuple[Status, str], ...] = (
    (
        Status.QUALIFIED,
        "the rule is met and the evidence is on file, so the preference holds",
    ),
    (
        Status.EVIDENCE_MISSING,
        "the rule is met but the evidence is not on file",
    ),
    (
        Status.NOT_MET,
        "the rule is not met, so the preference cannot be claimed",
    ),
    (
        Status.AT_RISK,
        "something about the shipment puts the preference at risk",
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

#: What each kind of rule means, in the reader's terms.
RULE_MEANINGS: tuple[tuple[RuleKind, str], ...] = (
    (
        RuleKind.WHOLLY_OBTAINED,
        "the goods have to be the product of the country",
    ),
    (
        RuleKind.VALUE_TOLERANCE,
        "enough of the value has to come from the country",
    ),
    (
        RuleKind.TARIFF_CHANGE,
        "the goods have to move to the heading the rule names",
    ),
    (
        RuleKind.DIRECT_TRANSPORT,
        "the goods have to come straight through",
    ),
)


def money(amount: float) -> str:
    """A money amount, the way a business writes it."""
    return f"{amount:,.2f}"


def _rate(rate: float) -> str:
    """A rate, at a precision a person can use."""
    return f"{rate * 100:.1f}%"


def render_exposure(exposure: Exposure) -> list[str]:
    """One shipment, as the reader sees it."""
    shipment = exposure.shipment
    agreement = shipment.agreement
    rule = shipment.rule
    lines: list[str] = []

    lines.append(f"  {shipment.shipment_id}  {shipment.description}")
    lines.append(f"    {exposure.reason_text}")
    lines.append(f"    {'status':<26} {exposure.status.value}")
    lines.append(f"    {'severity':<26} {exposure.severity.value}")

    if rule is not None:
        lines.append(f"    {'rule applied':<26} {rule.rule_id}")
        lines.append(f"    {'what the rule needs':<26} {rule.kind.value}")

    lines.append(f"    {'origin claimed':<26} {shipment.claimed_origin}")
    lines.append(f"    {'shipped from':<26} {shipment.shipped_from}")

    # The three duties, kept apart.
    if agreement is not None:
        lines.append(
            f"    {'duty at ' + _rate(agreement.preferential_rate) + ' preferential':<26}"
            f" {money(exposure.duty_at_preferential):>16}"
        )
        lines.append(
            f"    {'duty at ' + _rate(agreement.standard_rate) + ' standard':<26}"
            f" {money(exposure.duty_at_standard):>16}"
        )
    lines.append(
        f"    {'duty already paid':<26}"
        f" {money(shipment.duty_paid):>16}"
    )
    lines.append(
        f"    {'the preference is worth':<26}"
        f" {money(exposure.duty_saved):>16}"
    )
    lines.append(
        f"    {'at stake if the claim fails':<26}"
        f" {money(exposure.duty_at_risk):>16}"
    )
    lines.append(
        f"    {'value added in ' + shipment.claimed_origin:<26}"
        f" {shipment.domestic_value_share * 100:>15.1f}%"
    )
    lines.append(
        f"    {'evidence on file':<26}"
        f" {'yes' if shipment.evidence_on_file else 'no':>16}"
    )

    if shipment.note:
        lines.append(f"    {shipment.note}")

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

    lines.append("WHAT THE RULES MEAN")
    for kind, meaning in RULE_MEANINGS:
        lines.append(f"  {kind.value:<20} {meaning}")
    lines.append("")

    return "\n".join(lines)


def _headline_lines(book: Book) -> list[str]:
    """The headline figures.

    The figures have to reconcile. The count of shipments that are a
    problem, the money at stake and the worst severity all cover the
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
        f"  {book.total_at_risk:,.2f} of preference is at stake across the book"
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
        lines.append(f"  {exposure.shipment.shipment_id} - {exposure.reason_text}")
    return lines


def _action_lines(book: Book) -> list[str]:
    """What to do about each shipment."""
    lines: list[str] = []
    lines.append("WHAT TO DO")

    if not book.problems:
        lines.append("  nothing here is worth acting on")
        return lines

    for exposure in book.problems:
        lines.append(f"  {exposure.shipment.shipment_id} - {exposure.action_text}")
    return lines


def render_exposures(book: Book) -> str:
    """Every shipment in full."""
    parts = []
    for exposure in book.exposures:
        lines = [f"THE SHIPMENT  {exposure.shipment.shipment_id}"]
        lines.extend(render_exposure(exposure))
        parts.append("\n".join(lines))
    return "\n\n".join(parts)


def render_report(book: Book) -> str:
    """The whole book, in full: the summary and every shipment."""
    return "\n\n".join([render_book(book), render_exposures(book)])
