"""The judgement: whether a freight bill adds up, and what the
difference is worth.

The arithmetic here is the whole point of the tool, and every rule in
it is a rule that has to be *checked* rather than assumed:

- **free time comes off before the charge is calculated.** A carrier
  that charges for the days it gave away is charging for something
  that was free, and a tool that checks the total against the rate
  without subtracting the allowance will call a correct bill wrong;
- the **tolerance** is the slack the carrier allows, and it comes off
  after the free allowance, because it is the slack *on top of* the
  free time;
- a charge with **no agreed rate** is not a charge that is fine. It
  is a charge nobody checked, and it is worth saying so;
- and a charge that does not add up is a **dispute**, and the money
  the business expects back from it is the share it expects to win.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from .model import (
    BillVerdict,
    Book,
    Charge,
    ChargeKind,
    ChargeVerdict,
    Policy,
    Shipment,
    Verdict,
)


def _expected_amount(charge: Charge) -> float | None:
    """What the charge should have cost.

    It is None when there is no agreed rate to check against, which
    is itself a finding -- not a pass.
    """
    if charge.agreed_rate is None:
        return None
    return charge.agreed_rate * charge.chargeable_units


def analyse_charge(
    charge: Charge,
    shipment: Shipment,
    policy: Policy,
) -> ChargeVerdict:
    """Work out what one charge on a bill really is worth."""
    expected = _expected_amount(charge)

    excess: float | None = None
    recoverable = 0.0
    if expected is not None:
        excess = charge.amount - expected
        if excess > 0:
            recoverable = excess * policy.recovery_rate

    reason_text = _reason_text(charge, expected, excess, recoverable, policy)

    return ChargeVerdict(
        charge=charge,
        shipment=shipment,
        policy=policy,
        expected_amount=expected,
        excess=excess,
        recoverable=recoverable,
        reason_text=reason_text,
    )


def _allowance_text(charge: Charge) -> str:
    """The words for what was left after the free time came off.

    It is empty when there was no allowance, because "the agreed rate
    allows" says everything there is to say. When there was one, the
    reader needs to see it, or the difference between the rate and
    the charge is a mystery.

    The sentence shows the whole sum -- units charged, less the free
    time, less the tolerance -- so that a reader can check it
    against the bill without doing any arithmetic of their own.
    """
    if charge.free_units <= 0 and charge.tolerance_units <= 0:
        return ""

    parts = [f"{charge.units:g} units charged"]
    if charge.free_units > 0:
        parts.append(f"{charge.free_units:g} free")
    if charge.tolerance_units > 0:
        parts.append(f"{charge.tolerance_units:g} of tolerance")
    parts.append(f"{charge.chargeable_units:g} chargeable")

    units = "unit" if charge.chargeable_units == 1 else "units"
    return f" for {', '.join(parts)} {units}"


def _reason_text(
    charge: Charge,
    expected: float | None,
    excess: float | None,
    recoverable: float,
    policy: Policy,
) -> str:
    """Why the charge is what it is, in a sentence.

    The order here is the order the verdict uses, so the sentence and
    the verdict cannot disagree. A reason that contradicts the verdict
    it is printed under is worse than no reason at all.
    """
    if expected is None:
        return (
            f"there is no agreed rate for this charge, so nothing can be"
            f" checked against it"
        )

    if excess is not None and excess > 0:
        allowance = _allowance_text(charge)
        if recoverable >= policy.material_amount:
            return (
                f"the charge is {excess:,.2f} more than the agreed rate"
                f"{allowance} allows, and it is worth disputing"
            )
        return (
            f"the charge is {excess:,.2f} more than the agreed rate"
            f"{allowance} allows, which is less than the"
            f" {policy.material_amount:,.2f} it is worth arguing over"
        )

    if excess is not None and excess < 0:
        allowance = _allowance_text(charge)
        return (
            f"the charge is {abs(excess):,.2f} below the agreed rate"
            f"{allowance}, so the rate used is not the rate that was"
            f" agreed"
        )

    return f"the charge is exactly what the agreed rate allows"


def _lower_median(values: list[float]) -> float:
    """The middle value of a list, taking the lower one when there
    are two of them.

    `statistics.median` averages the two middle values when the list
    has an even length. That average is a mean, and it is exactly the
    thing a median is supposed to avoid: with two rates of 210.00 and
    310.00 it gives 260.00, and the charge at 210.00 is then said to
    be out of step with a book that is paying 210.00.

    Taking the lower of the two keeps the comparison a comparison
    against a rate somebody is actually paying.
    """
    ordered = sorted(values)
    return ordered[(len(ordered) - 1) // 2]


def _mark_out_of_step(
    verdicts: tuple[ChargeVerdict, ...],
    policy: Policy,
) -> tuple[ChargeVerdict, ...]:
    """Mark the charges whose rate is out of step with the book.

    The comparison is against the **median** of every charge of the
    same kind in the book, not their mean and not the mean of the
    charges left over once this one is taken out: one enormous
    charge would drag a mean towards itself and hide the anomaly.

    The charge being tested is part of the population, because the
    book's rate for a kind of charge is what the business pays for
    that kind of charge, and a charge does not get to change what the
    book pays by turning up on the bill.
    """
    by_kind: dict[ChargeKind, list[float]] = {}
    for verdict in verdicts:
        rate = verdict.charge.agreed_rate
        if rate is None:
            continue
        by_kind.setdefault(verdict.charge.kind, []).append(rate)

    marked: list[ChargeVerdict] = []
    for verdict in verdicts:
        rate = verdict.charge.agreed_rate
        if rate is None:
            marked.append(verdict)
            continue

        book_rate = _lower_median(by_kind[verdict.charge.kind])
        if book_rate <= 0:
            marked.append(verdict)
            continue

        difference = abs(rate - book_rate) / book_rate
        marked.append(
            replace(
                verdict,
                book_rate=book_rate,
                rate_out_of_step=difference > policy.rate_tolerance,
            )
        )
    return tuple(marked)


def analyse(shipment: Shipment, policy: Policy) -> BillVerdict:
    """Work out what one bill really costs, and what is worth
    disputing."""
    charge_verdicts = tuple(
        analyse_charge(c, shipment, policy) for c in shipment.charges
    )
    return _bill(shipment, policy, charge_verdicts)


def _bill(
    shipment: Shipment,
    policy: Policy,
    charge_verdicts: tuple[ChargeVerdict, ...],
) -> BillVerdict:
    """The bill, worked out from its charges.

    The reason is worked out here, every time, rather than once at
    the start. The charges change when the book is marked -- a rate
    can be found to be out of step with the rest of the book, and
    that can change what the bill's finding is -- and a reason that
    was worked out before the change is the wrong reason.
    """
    billed_total = shipment.base_freight + sum(
        c.amount for c in shipment.charges
    )

    # What the bill should have come to. A charge with no agreed rate
    # contributes what it was charged, because there is nothing to
    # check it against -- and it is counted separately, as
    # unexplained.
    expected_total = shipment.base_freight
    for verdict in charge_verdicts:
        if verdict.expected_amount is None:
            expected_total += verdict.charge.amount
        else:
            expected_total += verdict.expected_amount

    excess = billed_total - expected_total

    recoverable = sum(v.recoverable for v in charge_verdicts)

    unexplained_amount = sum(
        v.charge.amount
        for v in charge_verdicts
        if v.expected_amount is None
    )

    reason_text = _bill_reason(
        shipment, charge_verdicts, excess, recoverable, unexplained_amount, policy
    )

    return BillVerdict(
        shipment=shipment,
        policy=policy,
        charge_verdicts=charge_verdicts,
        billed_total=billed_total,
        expected_total=expected_total,
        excess=excess,
        recoverable=recoverable,
        unexplained_amount=unexplained_amount,
        reason_text=reason_text,
    )


def _count(number: int, noun: str) -> str:
    """A count with the noun that goes with it.

    "1 charge" and "2 charges". A lazy "(s)" makes the reader do the
    work of working out which one they are looking at.
    """
    if number == 1:
        return f"{number} {noun}"
    return f"{number} {noun}s"


def _do_not_add_up(number: int) -> str:
    """The verb that goes with the number of charges.

    "1 charge that does not add up", "2 charges that do not add up".
    """
    if number == 1:
        return "does not add up"
    return "do not add up"


def _bill_reason(
    shipment: Shipment,
    charge_verdicts: tuple[ChargeVerdict, ...],
    excess: float,
    recoverable: float,
    unexplained_amount: float,
    policy: Policy,
) -> str:
    """Why the bill's verdict is what it is, in a sentence.

    The order here is the order the verdict uses, so the sentence and
    the verdict cannot disagree.
    """
    if not charge_verdicts:
        return (
            f"this bill carries no charges to check, so there is nothing to"
            f" judge"
        )

    disputed = [v for v in charge_verdicts if v.verdict is Verdict.DISPUTE]
    if disputed:
        names = ", ".join(v.charge.description for v in disputed)
        return (
            f"the bill carries {_count(len(disputed), 'charge')} that"
            f" {_do_not_add_up(len(disputed))} ({names}), and"
            f" {recoverable:,.2f} is worth getting back"
        )

    small = [v for v in charge_verdicts if v.verdict is Verdict.DISPUTE_SMALL]
    if small:
        names = ", ".join(v.charge.description for v in small)
        return (
            f"the bill carries {_count(len(small), 'charge')} that"
            f" {_do_not_add_up(len(small))} ({names}), but the amount is"
            f" too small to argue over"
        )

    # A bill can carry more than one finding, and the reason has to
    # say all of them. Picking the first one and stopping leaves the
    # reader chasing a problem that is not the one they will find.
    findings: list[str] = []

    if unexplained_amount > 0:
        findings.append(
            f"{unexplained_amount:,.2f} of the bill is on charges with no"
            f" agreed rate at all, so that part of it cannot be checked"
        )

    out_of_step = [v for v in charge_verdicts if v.rate_out_of_step]
    if out_of_step:
        names = ", ".join(v.charge.description for v in out_of_step)
        verb = "is" if len(out_of_step) == 1 else "are"
        findings.append(
            f"{_count(len(out_of_step), 'charge')} {verb} billed at a rate"
            f" nobody else in the book is paying ({names})"
        )

    if findings:
        if len(findings) == 1:
            return findings[0]
        return f"{findings[0]}, and {findings[1]}"

    if any(v.verdict is Verdict.UNDERCHARGED for v in charge_verdicts):
        return (
            f"the bill is below the agreed rates, so the rate used is not"
            f" the rate that was agreed"
        )

    return f"every charge on the bill matches the agreed rate"


def book(
    shipments: tuple[Shipment, ...],
    policy: Policy,
) -> Book:
    """Analyse every bill and return the book.

    The second pass is the one that needs the whole book: whether a
    rate is out of step is only knowable against the other charges.
    """
    verdicts = tuple(analyse(s, policy) for s in shipments)
    all_charge_verdicts = tuple(
        cv for v in verdicts for cv in v.charge_verdicts
    )
    marked = _mark_out_of_step(all_charge_verdicts, policy)

    by_shipment: dict[int, list[ChargeVerdict]] = {}
    for charge_verdict in marked:
        by_shipment.setdefault(id(charge_verdict.shipment), []).append(
            charge_verdict
        )

    # The bills are worked out again from the marked charges, so that
    # the bill's reason says what the bill's finding now is.
    rebuilt = tuple(
        _bill(
            v.shipment,
            policy,
            tuple(by_shipment.get(id(v.shipment), [])),
        )
        for v in verdicts
    )

    return Book(verdicts=rebuilt, policy=policy)
