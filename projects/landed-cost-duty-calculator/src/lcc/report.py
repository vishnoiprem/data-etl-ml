"""What the reader sees.

The report is where the tool meets a person. A landed cost shown as a
single number is a number nobody can check, so the report shows the
**parts** in the order they are added, and shows the difference between
the parts and the quote beside them.

Four rules run through everything here:

- the parts and the quote are shown with the same precision and the same
  units, because a reader comparing them has to be comparing like with
  like;
- a figure that is an **expectation** is never introduced as a fact. The
  money the business expects back from a challenge is not the money the
  quote is over by, and a summary that adds the two together is lying
  twice;
- a headline and the list underneath it cover the **same shipments**. A
  reader who adds the list and compares it with the headline has to
  find they agree; and
- every figure the tool works out is **shown somewhere**. A rate
  compared against the book and then never printed is not a finding.
"""

from __future__ import annotations

from .engine import Book, book as make_book
from .model import CostKind, Policy, Shipment, ShipmentVerdict, Verdict

#: How each part of the landed cost is named in the report.
COST_NAMES: dict[CostKind, str] = {
    CostKind.GOODS: "the goods",
    CostKind.FREIGHT: "freight",
    CostKind.DUTY: "duty",
    CostKind.INSURANCE: "insurance",
    CostKind.HANDLING: "handling",
}

#: What each verdict means, in the reader's terms.
VERDICT_MEANINGS: tuple[tuple[Verdict, str], ...] = (
    (
        Verdict.ACCEPT,
        "the quote adds up, and paying it is the right thing to do",
    ),
    (
        Verdict.CHALLENGE,
        "the quote is worth challenging, and the money is worth having back",
    ),
    (
        Verdict.CHALLENGE_SMALL,
        "the quote does not add up, but the difference is too small to argue over",
    ),
    (
        Verdict.UNDERQUOTED,
        "the quote is below the parts, and something is missing from it",
    ),
    (
        Verdict.UNDERQUOTED_SMALL,
        "the quote is below the parts, but only just",
    ),
    (
        Verdict.REVIEW,
        "the quote adds up, but the rate is out of step with the rest of the book",
    ),
    (
        Verdict.NONE,
        "there is nothing to judge, because nothing has been quoted",
    ),
)


def money(amount: float) -> str:
    """A money amount, the way a business writes it.

    Two decimal places, always, and a thousands separator. A reader
    comparing two figures needs them in the same shape to be sure they
    are the same kind of figure.
    """
    return f"{amount:,.2f}"


def _rate(rate: float) -> str:
    """A share, at a precision a person can use.

    One decimal place, because a share is not a measurement. Six
    significant figures of a duty rate is a spreadsheet artefact, and
    a reader cannot tell from it whether the duty rate moved.
    """
    return f"{rate * 100:.1f}%"


def _units(quantity: int) -> str:
    """A quantity, with the word that goes with it."""
    return f"{quantity:,} unit" if quantity == 1 else f"{quantity:,} units"


def _origin_lines(verdict: ShipmentVerdict) -> list[str]:
    """Where the goods came from, and what duty that attracts.

    A tariff with a de minimis is the case that catches readers out:
    the header says what the rate *would* be, and the part-by-part
    shows no duty at all. The header therefore says which of the two
    it is.
    """
    shipment = verdict.shipment
    tariff = shipment.tariff
    if tariff is None:
        return []

    if verdict.duty > 0:
        return [
            f"  from {tariff.origin}, {tariff.classification},"
            f" duty at {_rate(tariff.rate)}"
        ]

    if tariff.de_minimis > 0:
        return [
            f"  from {tariff.origin}, {tariff.classification},"
            f" duty at {_rate(tariff.rate)} but no duty is charged:"
            f" the goods are under the {money(tariff.de_minimis)} de minimis"
        ]

    return [
        f"  from {tariff.origin}, {tariff.classification},"
        f" duty at {_rate(tariff.rate)} but no duty is charged"
    ]


def render_order(verdict: ShipmentVerdict) -> list[str]:
    """One shipment, as the reader sees it."""
    shipment = verdict.shipment
    lines: list[str] = []

    lines.append(f"THE SHIPMENT  {shipment.reference}")
    lines.append(f"  {shipment.description}")
    lines.extend(_origin_lines(verdict))
    lines.append(f"  {_units(shipment.quantity)}")

    lines.append("")
    lines.append("THE LANDED COST, PART BY PART")
    for kind, amount in verdict.elements:
        lines.append(f"  {COST_NAMES[kind]:<22} {money(amount):>14}")
    lines.append(f"  {'the parts come to':<22} {money(verdict.computed_landed_cost):>14}")

    if verdict.quoted_landed_cost is None:
        lines.append("")
        lines.append("THE QUOTE")
        lines.append("  nothing has been quoted for this shipment")
        lines.append("")
        lines.append(f"VERDICT      {Verdict.NONE.value}")
        lines.append(f"WHY  {verdict.reason_text}")
        lines.append("")
        lines.append("WHAT TO LOOK AT")
        lines.extend(_look_at_lines(verdict))
        lines.append("")
        lines.append("WHAT TO DO")
        lines.extend(_action_lines(verdict))
        return lines

    lines.append("")
    lines.append("THE QUOTE")
    lines.append(f"  {'quoted':<22} {money(verdict.quoted_landed_cost):>14}")

    gap = verdict.gap if verdict.gap is not None else 0.0
    if gap > 0:
        lines.append(f"  {'more than the parts':<22} {money(gap):>14}")
    elif gap < 0:
        lines.append(f"  {'less than the parts':<22} {money(abs(gap)):>14}")
    else:
        lines.append(f"  {'difference':<22} {money(0.0):>14}")

    lines.append("")
    lines.append(f"VERDICT      {verdict.verdict.value}")
    lines.append(f"WHY  {verdict.reason_text}")

    lines.append("")
    lines.append("WHAT IT CAN GET BACK")
    lines.extend(_recovery_lines(verdict))

    lines.append("")
    lines.append("WHAT TO LOOK AT")
    lines.extend(_look_at_lines(verdict))

    lines.append("")
    lines.append("WHAT TO DO")
    lines.extend(_action_lines(verdict))
    return lines


def _recovery_lines(verdict: ShipmentVerdict) -> list[str]:
    """What the business expects to get back from this shipment.

    A shipment whose gap is too small to argue over still has money in
    it, and saying so without saying where it is counted would let a
    reader add it to the wrong total. The figure is therefore either
    in the book total or it is not, and the line says which.
    """
    if verdict.verdict is Verdict.CHALLENGE:
        return [
            f"  {money(verdict.recoverable)} at a"
            f" {_rate(verdict.policy.recovery_rate)} recovery rate,"
            f" and it is in the book's expected-back figure"
        ]
    if verdict.verdict is Verdict.CHALLENGE_SMALL:
        return [
            f"  {money(verdict.gap or 0.0)} more than the parts, but it is"
            f" too small to argue over, so it is not in the book's"
            f" expected-back figure"
        ]
    if verdict.gap is not None and verdict.gap < 0:
        return [
            f"  nothing -- the quote is below the parts, so there is no money"
            f" to claim, only a quote that needs explaining"
        ]
    return ["  nothing, because there is nothing to claim"]


def _look_at_lines(verdict: ShipmentVerdict) -> list[str]:
    """What is worth a second look on this shipment.

    The freight rate is compared against the rest of the book on every
    shipment that has a rate, not only on the ones whose verdict
    happens to be `review`. A finding that is worked out and then
    never printed is not a finding.
    """
    if verdict.freight_rate is None or verdict.book_freight_rate is None:
        return ["  nothing: this shipment has no freight rate to compare"]

    lines = [
        f"  the freight rate here is {_rate(verdict.freight_rate)},"
        f" and the rest of the book is at {_rate(verdict.book_freight_rate)}"
    ]
    if verdict.rate_out_of_step:
        lines.append(
            f"  that is more than the {verdict.policy.rate_tolerance * 100:g}%"
            f" tolerance, so it is out of step"
        )
    else:
        lines.append("  that is within tolerance, so it is in step")
    return lines


def _action_lines(verdict: ShipmentVerdict) -> list[str]:
    """What the reader is told to do about one shipment."""
    if verdict.verdict is Verdict.CHALLENGE:
        return [
            f"  ask for {money(verdict.recoverable)} back, and quote the parts"
            f" that add up to {money(verdict.computed_landed_cost)}"
        ]
    if verdict.verdict is Verdict.CHALLENGE_SMALL:
        return [
            f"  note the {money(verdict.gap or 0.0)} difference, but it is not"
            f" worth a credit note on its own"
        ]
    if verdict.verdict is Verdict.UNDERQUOTED:
        return [
            f"  ask why the quote is {money(abs(verdict.gap or 0.0))} below the"
            f" parts, because something is missing from it"
        ]
    if verdict.verdict is Verdict.UNDERQUOTED_SMALL:
        return [
            f"  note the {money(abs(verdict.gap or 0.0))} difference, but it is"
            f" too small to chase"
        ]
    if verdict.verdict is Verdict.REVIEW:
        return [
            "  ask why this shipment's freight rate is out of step with the"
            " rest of the book"
        ]
    if verdict.verdict is Verdict.ACCEPT:
        return ["  nothing to do, the quote adds up"]
    return ["  get a quote, and then it can be checked"]


def render_book(book: Book) -> str:
    """The whole book, as the reader sees it."""
    lines: list[str] = []

    lines.append("THE SHIPMENTS")
    lines.append(f"  {len(book.verdicts)} shipments")
    lines.append(f"  {money(book.total_landed_cost)} of landed cost in all")
    if book.total_duty > 0:
        lines.append(
            f"  {money(book.total_duty)} of that is duty"
            f" ({_rate(book.duty_rate)} of the landed cost)"
        )
    lines.append("")

    lines.extend(_over_quote_lines(book))
    lines.extend(_under_quote_lines(book))
    lines.append("")

    lines.append("WORTH CHALLENGING")
    worth = book.worth_challenging
    if not worth:
        lines.append("  none")
    else:
        lines.append(f"  {money(book.total_recoverable)} would be claimed by:")
        for verdict in worth:
            lines.append(
                f"  {verdict.shipment.reference}"
                f" - {verdict.shipment.description}"
                f" -> {money(verdict.recoverable)}"
            )
    lines.append("")

    under = book.underquoted
    if under:
        lines.append("WORTH ASKING ABOUT")
        lines.append(
            f"  the quotes worth asking about:"
            f" {money(book.total_underquoted_worthwhile)} in total:"
        )
        for verdict in under:
            lines.append(
                f"  {verdict.shipment.reference}"
                f" - {verdict.shipment.description}"
                f" -> {money(abs(verdict.gap or 0.0))} below the parts"
            )
        lines.append("")

    lines.append("WHAT THE VERDICTS MEAN")
    for verdict, meaning in VERDICT_MEANINGS:
        lines.append(f"  {verdict.value:<17} {meaning}")
    lines.append("")

    return "\n".join(lines)


def _over_quote_lines(book: Book) -> list[str]:
    """The quotes that are above the parts.

    The figures here have to reconcile, because a reader who adds them
    up must land on the number above them. The gross is the whole
    over-quote; the two shares split it by whether the business will
    argue; and the expected-back figure is a share of the first, not
    an addition to it, which is why it is worded that way.
    """
    lines: list[str] = []
    gross = book.total_challenged
    if gross <= 0:
        lines.append("  no quote is above the parts")
        return lines

    lines.append(f"  {money(gross)} more was quoted than the parts come to")
    lines.append(
        f"  {money(book.total_challenged_worthwhile)} of that is on shipments"
        f" worth challenging"
    )
    if book.total_overquoted_small > 0:
        lines.append(
            f"  {money(book.total_overquoted_small)} of that is on shipments"
            f" whose gap is too small to argue over"
        )
    lines.append(
        f"  {money(book.total_recoverable)} of the"
        f" {money(book.total_challenged_worthwhile)} is expected back,"
        f" at a {_rate(book.policy.recovery_rate)} recovery rate"
    )
    return lines


def _under_quote_lines(book: Book) -> list[str]:
    """The quotes that are below the parts.

    Same split as the over-quote side: the gross, the part worth
    asking about, and the part too small to chase. Without the split,
    the gross and the list underneath it disagree.
    """
    lines: list[str] = []
    gross = book.total_underquoted
    if gross <= 0:
        return lines

    lines.append(
        f"  {money(gross)} of quotes are below the parts, and need explaining"
    )
    lines.append(
        f"  {money(book.total_underquoted_worthwhile)} of that is far enough"
        f" below to ask about"
    )
    if book.total_underquoted_small > 0:
        lines.append(
            f"  {money(book.total_underquoted_small)} of that is too small to"
            f" chase"
        )
    return lines


def render_report(book: Book) -> str:
    """The whole book, in full: the summary and every shipment."""
    parts = [render_book(book)]
    for verdict in book.verdicts:
        parts.append("\n".join(render_order(verdict)))
    return "\n\n".join(parts)


def run(
    shipments: tuple[Shipment, ...],
    policy: Policy,
) -> Book:
    """Analyse a set of shipments and return the book."""
    return make_book(shipments, policy)
