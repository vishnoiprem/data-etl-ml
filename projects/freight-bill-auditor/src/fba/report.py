"""What the reader sees.

The report is where the tool meets a person. A freight bill is a list
of numbers, and a list of numbers on its own tells nobody anything.
So the report shows each charge against what it should have cost, and
says which ones are worth arguing about.

Five rules run through everything here:

- every figure in the summary **reconciles**, because a reader who
  adds them up has to land on the number above them;
- a headline and the list underneath it cover the **same shipments**;
- a figure that is an **expectation** is never introduced as a fact.
  The money the business expects back is not the money the carrier
  over-charged, and a summary that adds the two together is lying
  twice;
- every figure says **where it is counted**, so that a reader knows
  which total to add it to; and
- every finding the tool works out is **shown somewhere**. A rate
  compared against the book and then never printed is not a finding.
"""

from __future__ import annotations

from .engine import Book, analyse, book as make_book
from .model import (
    BillVerdict,
    ChargeKind,
    ChargeVerdict,
    Policy,
    Shipment,
    Verdict,
)

#: How each kind of charge is named in the report.
KIND_NAMES: dict[ChargeKind, str] = {
    ChargeKind.BASE: "base freight",
    ChargeKind.DEMURRAGE: "demurrage",
    ChargeKind.DETENTION: "detention",
    ChargeKind.PORT: "port charges",
    ChargeKind.DOCUMENTATION: "documentation",
    ChargeKind.FUEL: "fuel surcharge",
    ChargeKind.SECURITY: "security",
    ChargeKind.CUSTOMS: "customs",
    ChargeKind.OTHER: "other",
}

#: What each verdict means, in the reader's terms.
VERDICT_MEANINGS: tuple[tuple[Verdict, str], ...] = (
    (
        Verdict.ACCEPT,
        "every charge on the bill is one the business agreed to pay",
    ),
    (
        Verdict.DISPUTE,
        "a charge does not add up, and the money is worth having back",
    ),
    (
        Verdict.DISPUTE_SMALL,
        "a charge does not add up, but the difference is too small to argue over",
    ),
    (
        Verdict.UNDERCHARGED,
        "a charge is below the agreed rate, so the rate used is not the rate agreed",
    ),
    (
        Verdict.UNEXPLAINED,
        "the charge has no agreed rate, so nothing can be checked against it",
    ),
    (
        Verdict.REVIEW,
        "the bill is worth a second look: a charge is out of step with"
        " the rest of the book, or the carrier has not explained it",
    ),
    (
        Verdict.NONE,
        "there is nothing to judge",
    ),
)


def money(amount: float) -> str:
    """A money amount, the way a business writes it.

    Two decimal places, always, and a thousands separator.
    """
    return f"{amount:,.2f}"


def _rate(rate: float) -> str:
    """A share, at a precision a person can use.

    One decimal place, because a share is not a measurement.
    """
    return f"{rate * 100:.1f}%"


def render_charge(verdict: ChargeVerdict) -> list[str]:
    """One charge on a bill, as the reader sees it."""
    charge = verdict.charge
    lines: list[str] = []

    lines.append(f"  {charge.reference}  {charge.description}")
    lines.append(f"    {'kind':<22} {KIND_NAMES[charge.kind]}")

    if charge.units != 1.0:
        lines.append(f"    {'units charged':<22} {charge.units:g}")

    if charge.free_units > 0 or charge.tolerance_units > 0:
        allowance = (
            f"{charge.free_units:g} free"
            if charge.tolerance_units == 0
            else (
                f"{charge.free_units:g} free"
                f" and {charge.tolerance_units:g} of tolerance"
            )
        )
        lines.append(f"    {'allowance':<22} {allowance}")
        lines.append(f"    {'chargeable units':<22} {charge.chargeable_units:g}")

    lines.append(f"    {'charged':<22} {money(charge.amount):>14}")

    if verdict.expected_amount is not None:
        lines.append(
            f"    {'at the agreed rate':<22} {money(verdict.expected_amount):>14}"
        )
        if verdict.excess is not None and verdict.excess > 0:
            lines.append(
                f"    {'over the agreed rate':<22} {money(verdict.excess):>14}"
            )
        elif verdict.excess is not None and verdict.excess < 0:
            lines.append(
                f"    {'under the agreed rate':<22} {money(abs(verdict.excess)):>14}"
            )
    else:
        lines.append(f"    {'agreed rate':<22} {'none agreed':>14}")

    lines.append(f"    VERDICT      {verdict.verdict.value}")
    lines.append(f"    WHY  {verdict.reason_text}")

    lines.extend(_rate_lines(verdict))
    return lines


def _rate_lines(verdict: ChargeVerdict) -> list[str]:
    """What the charge's rate looks like against the rest of the book.

    The comparison is made on every charge that has a rate, not only
    on the ones whose verdict happens to be `review`. A finding that
    is worked out and then never printed is not a finding.
    """
    if verdict.charge.agreed_rate is None or verdict.book_rate is None:
        return []

    lines = [
        f"    the rate here is {money(verdict.charge.agreed_rate)}"
        f" and the rest of the book is at {money(verdict.book_rate)}"
    ]
    if verdict.rate_out_of_step:
        lines.append(
            f"    that is more than the {verdict.policy.rate_tolerance * 100:g}%"
            f" tolerance, so it is out of step"
        )
    else:
        lines.append("    that is within tolerance, so it is in step")
    return lines


def render_bill(verdict: BillVerdict) -> list[str]:
    """One bill, as the reader sees it."""
    shipment = verdict.shipment
    lines: list[str] = []

    lines.append(f"THE BILL  {shipment.reference}")
    lines.append(f"  {shipment.description}")
    lines.append(f"  {shipment.carrier}, {shipment.route}")

    lines.append("")
    lines.append("THE CHARGES")
    if shipment.base_freight > 0:
        lines.append(f"  {'base freight':<22} {money(shipment.base_freight):>14}")
    if not verdict.charge_verdicts:
        lines.append("  no other charges on this bill")
    for charge_verdict in verdict.charge_verdicts:
        lines.extend(render_charge(charge_verdict))

    lines.append("")
    lines.append("THE TOTAL")
    lines.append(f"  {'billed':<22} {money(verdict.billed_total):>14}")
    lines.append(f"  {'at the agreed rates':<22} {money(verdict.expected_total):>14}")
    if verdict.excess > 0:
        lines.append(f"  {'over the agreed rates':<22} {money(verdict.excess):>14}")
    elif verdict.excess < 0:
        lines.append(f"  {'under the agreed rates':<22} {money(abs(verdict.excess)):>14}")

    lines.append("")
    lines.append(f"VERDICT      {verdict.verdict.value}")
    lines.append(f"WHY  {verdict.reason_text}")

    lines.append("")
    lines.append("WHAT IT CAN GET BACK")
    lines.extend(_recovery_lines(verdict))

    lines.append("")
    lines.append("WHAT TO DO")
    lines.extend(_action_lines(verdict))
    return lines


def _recovery_lines(verdict: BillVerdict) -> list[str]:
    """What the business expects to get back from this bill.

    The figure says where it is counted, because a reader who adds it
    to the wrong total is double-counting.
    """
    if verdict.verdict is Verdict.DISPUTE:
        return [
            f"  {money(verdict.recoverable)} at a"
            f" {_rate(verdict.policy.recovery_rate)} recovery rate,"
            f" and it is in the book's expected-back figure"
        ]
    if verdict.verdict is Verdict.DISPUTE_SMALL:
        return [
            f"  {money(verdict.recoverable)} at a"
            f" {_rate(verdict.policy.recovery_rate)} recovery rate, but it"
            f" is too small to argue over, so it is not in the book's"
            f" expected-back figure"
        ]
    if verdict.unexplained_amount > 0:
        return [
            f"  nothing to claim, but {money(verdict.unexplained_amount)} of"
            f" the bill cannot be checked at all"
        ]
    return ["  nothing, because there is nothing to claim"]


def _action_lines(verdict: BillVerdict) -> list[str]:
    """What the reader is told to do about one bill."""
    if verdict.verdict is Verdict.DISPUTE:
        names = ", ".join(
            v.charge.description
            for v in verdict.charge_verdicts
            if v.verdict is Verdict.DISPUTE
        )
        return [
            f"  query {names}, and ask for {money(verdict.recoverable)} back",
        ]
    if verdict.verdict is Verdict.DISPUTE_SMALL:
        return [
            f"  note the {money(verdict.excess)} difference, but it is not"
            f" worth a credit note on its own",
        ]
    if verdict.verdict is Verdict.REVIEW:
        # A bill can be worth a second look for more than one reason,
        # and the reader is told to do something about each of them.
        asks: list[str] = []
        if verdict.unexplained_amount > 0:
            asks.append(
                f"ask the carrier to explain the"
                f" {money(verdict.unexplained_amount)} of charges with no"
                f" agreed rate"
            )
        out_of_step = [
            v for v in verdict.charge_verdicts if v.rate_out_of_step
        ]
        if out_of_step:
            names = ", ".join(v.charge.description for v in out_of_step)
            asks.append(
                f"ask why {names} is billed at a rate nobody else in the"
                f" book is paying"
            )
        return [f"  {ask}" for ask in asks]
    if verdict.verdict is Verdict.UNDERCHARGED:
        return [
            f"  ask why the bill is {money(abs(verdict.excess))} below the"
            f" agreed rates, because the rate used is not the rate agreed"
        ]
    if verdict.verdict is Verdict.ACCEPT:
        return ["  nothing to do, every charge adds up"]
    return ["  nothing to do"]


def render_book(book: Book) -> str:
    """The whole book, as the reader sees it."""
    lines: list[str] = []

    lines.append("THE BILLS")
    lines.append(f"  {len(book.verdicts)} bills")
    lines.append(f"  {money(book.total_billed)} billed in all")
    lines.append(
        f"  {money(book.total_accessorials)} of that is accessorials"
        f" ({_rate(book.accessorial_share)} of the bill)"
    )
    lines.append("")

    lines.extend(_dispute_lines(book))
    lines.extend(_unexplained_lines(book))
    lines.extend(_undercharged_lines(book))
    lines.append("")

    lines.append("WORTH DISPUTING")
    worth = book.worth_disputing
    if not worth:
        lines.append("  none")
    else:
        lines.append(f"  {money(book.total_recoverable)} would be claimed by:")
        for verdict in worth:
            lines.append(
                f"  {verdict.shipment.reference}"
                f" - {verdict.shipment.carrier}"
                f" -> {money(verdict.recoverable)}"
            )
    lines.append("")

    lines.append("WHAT THE VERDICTS MEAN")
    for verdict, meaning in VERDICT_MEANINGS:
        lines.append(f"  {verdict.value:<14} {meaning}")
    lines.append("")

    return "\n".join(lines)


def _dispute_lines(book: Book) -> list[str]:
    """The bills that add up to more than they should.

    The figures have to reconcile, because a reader who adds them up
    must land on the number above them. The gross is the whole excess;
    the two shares split it by whether the business will argue; and
    the expected-back figure is a share of the first, not an addition
    to it.
    """
    lines: list[str] = []
    gross = book.total_excess
    if gross <= 0:
        lines.append("  no bill is above the agreed rates")
        return lines

    lines.append(f"  {money(gross)} more was billed than the agreed rates allow")
    lines.append(
        f"  {money(book.total_excess_worthwhile)} of that is on bills worth"
        f" disputing"
    )
    if book.total_excess_small > 0:
        lines.append(
            f"  {money(book.total_excess_small)} of that is on bills whose"
            f" difference is too small to argue over"
        )
    lines.append(
        f"  {money(book.total_recoverable)} of the"
        f" {money(book.total_excess_worthwhile)} is expected back, at a"
        f" {_rate(book.policy.recovery_rate)} recovery rate"
    )
    lines.append(
        f"  and the two add up to {money(gross)}, which is all of it"
    )
    return lines


def _unexplained_lines(book: Book) -> list[str]:
    """The charges with no agreed rate at all.

    The figure says where it is counted, because it is **not** part
    of the excess above. It is money that cannot be checked, which
    is a different thing from money that was charged too much.
    """
    lines: list[str] = []
    if book.total_unexplained <= 0:
        return lines
    lines.append(
        f"  separately, {money(book.total_unexplained)} was billed on charges"
        f" with no agreed rate, so that part of it cannot be checked -- it"
        f" is not in the {money(book.total_excess)} above"
    )
    return lines


def _undercharged_lines(book: Book) -> list[str]:
    """The charges that came in below the agreed rates.

    This is measured across the charges, not across the bills, so a
    charge that is under-charged is reported even when the bill it
    is on is over-charged somewhere else.
    """
    lines: list[str] = []
    if book.total_undercharged <= 0:
        return lines
    lines.append(
        f"  and {money(book.total_undercharged)} was charged below the agreed"
        f" rates, which is not in the {money(book.total_excess)} above either"
        f" -- the rate used is not the rate agreed"
    )
    return lines


def render_report(book: Book) -> str:
    """The whole book, in full: the summary and every bill."""
    parts = [render_book(book)]
    for verdict in book.verdicts:
        parts.append("\n".join(render_bill(verdict)))
    return "\n\n".join(parts)


def run(shipments: tuple[Shipment, ...], policy: Policy) -> Book:
    """Analyse a set of shipments and return the book."""
    return make_book(shipments, policy)
