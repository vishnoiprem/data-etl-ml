"""The judgement: what a shipment really costs, and whether the quote
adds up.

The arithmetic here is the whole point of the tool, and every rule in
it is a rule that has to be *priced* rather than assumed:

- duty is charged on the **value of the goods**, never on the freight
  or the insurance. A tool that charges duty on the landed cost is
  charging duty on duty, and the error compounds;
- a **de minimis** means no duty at all below a threshold, and a tool
  that ignores it charges duty on a shipment that pays none;
- **freight is a cost of the shipment**, not of the goods, and it is
  spread across the quantity rather than added to each unit;
- a quote that does not add up is a **challenge**, and the money the
  business expects back from it is the share it expects to win;
- a quote that is *below* the parts does not add up either, and the
  business should not rely on it just because it is in its favour;
- and a freight rate nobody else in the book is paying is worth a
  second look, even when the quote adds up exactly.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, replace

from .model import (
    CostKind,
    Policy,
    Shipment,
    ShipmentVerdict,
    Verdict,
)


def _duty(shipment: Shipment, goods_value: float) -> float:
    """The duty charged on a shipment.

    Duty is a share of the **value of the goods**. It is not a share
    of the landed cost, because freight and insurance are not part of
    the dutiable value -- and a tool that charges it on them is
    charging duty on duty.
    """
    tariff = shipment.tariff
    if tariff is None:
        return 0.0
    if goods_value <= tariff.de_minimis:
        # Below the threshold no duty is charged at all. The threshold
        # is inclusive of the amount itself: at exactly the threshold
        # the shipment is still under it.
        return 0.0
    return goods_value * tariff.rate


def _freight_rate(shipment: Shipment, goods_value: float) -> float | None:
    """The freight rate for a shipment, as a share of its goods value.

    It is None when the shipment has no freight: a rate with nothing
    to divide by is not a rate, and a zero freight rate would be
    compared against the book's rate as though it were a real one.
    """
    if shipment.freight <= 0 or goods_value <= 0:
        return None
    return shipment.freight / goods_value


def analyse(shipment: Shipment, policy: Policy) -> ShipmentVerdict:
    """Work out what one shipment really costs, and whether the quote
    adds up.

    The figures are all **for this shipment**, unless the name says
    otherwise.
    """
    # The goods value in the currency of the shipment. The quote, the
    # freight and the duty are all in one currency, and the goods may
    # not be.
    goods_value = shipment.goods_value * shipment.exchange_rate

    duty = _duty(shipment, goods_value)

    # Every element of the landed cost, in the order it is added.
    elements: list[tuple[CostKind, float]] = [
        (CostKind.GOODS, goods_value),
    ]
    if shipment.freight > 0:
        elements.append((CostKind.FREIGHT, shipment.freight))
    if duty > 0:
        elements.append((CostKind.DUTY, duty))
    if shipment.insurance > 0:
        elements.append((CostKind.INSURANCE, shipment.insurance))
    if shipment.handling > 0:
        elements.append((CostKind.HANDLING, shipment.handling))

    computed = sum(amount for _, amount in elements)

    gap: float | None = None
    recoverable = 0.0
    if shipment.quoted_landed_cost is not None:
        # Positive means the business is being asked for more than the
        # parts are worth.
        gap = shipment.quoted_landed_cost - computed
        if gap > 0:
            recoverable = gap * policy.recovery_rate

    freight_rate = _freight_rate(shipment, goods_value)

    reason_text = _reason_text(
        shipment, policy, computed, gap, recoverable
    )

    return ShipmentVerdict(
        shipment=shipment,
        policy=policy,
        goods_value=goods_value,
        duty=duty,
        elements=tuple(elements),
        computed_landed_cost=computed,
        quoted_landed_cost=shipment.quoted_landed_cost,
        gap=gap,
        recoverable=recoverable,
        reason_text=reason_text,
        freight_rate=freight_rate,
    )


def _reason_text(
    shipment: Shipment,
    policy: Policy,
    computed: float,
    gap: float | None,
    recoverable: float,
    out_of_step: bool = False,
) -> str:
    """Why the verdict is what it is, in a sentence.

    The order here is the order the verdict uses, so the sentence and
    the verdict cannot disagree. A reason that contradicts the verdict
    it is printed under is worse than no reason at all.

    The order is: no quote, then a quote that is too high, then one
    that is too low, and only then the rate. A quote that does not
    add up is the more urgent finding, so it is the one the reason
    leads with -- but a quote that adds up exactly and carries an
    out-of-step rate still has a reason, and it is the rate.
    """
    if gap is None:
        return (
            f"nothing has been quoted for this shipment, so there is nothing"
            f" to check the quote against"
        )

    if gap > 0:
        if recoverable >= policy.material_amount:
            return (
                f"the quote is {gap:,.2f} more than the parts of the shipment"
                f" come to, and it is worth challenging"
            )
        return (
            f"the quote is {gap:,.2f} more than the parts of the shipment"
            f" come to, which is less than the {policy.material_amount:,.2f}"
            f" it is worth arguing over"
        )

    if gap < 0:
        if abs(gap) >= policy.material_amount:
            return (
                f"the quote is {abs(gap):,.2f} less than the parts of the"
                f" shipment come to, so something is missing from it"
            )
        return (
            f"the quote is {abs(gap):,.2f} less than the parts of the shipment"
            f" come to, which is too small to be worth a second look"
        )

    if out_of_step:
        return (
            f"the quote is exactly what the parts of the shipment come to,"
            f" {computed:,.2f}, but the freight rate is out of step with the"
            f" rest of the book"
        )

    return (
        f"the quote is exactly what the parts of the shipment come to,"
        f" {computed:,.2f}"
    )


def _mark_out_of_step(
    verdicts: tuple[ShipmentVerdict, ...],
    policy: Policy,
) -> tuple[ShipmentVerdict, ...]:
    """Mark the shipments whose freight rate is out of step with the book.

    The comparison is against the **median** of the other shipments'
    rates, not their mean: one shipment with an enormous freight
    charge would drag the mean towards itself and hide the anomaly.

    A shipment is out of step when its rate differs from the book's
    by more than the tolerance -- in either direction. A rate far
    *below* the book's is as much worth a question as one far above
    it: it may be an old quote that no longer holds.
    """
    rates = [v.freight_rate for v in verdicts if v.freight_rate is not None]
    if len(rates) < 2:
        return verdicts

    marked: list[ShipmentVerdict] = []
    for verdict in verdicts:
        others = [
            v.freight_rate
            for v in verdicts
            if v is not verdict and v.freight_rate is not None
        ]
        if verdict.freight_rate is None or not others:
            marked.append(verdict)
            continue

        book_rate = statistics.median(others)
        if book_rate <= 0:
            marked.append(verdict)
            continue

        difference = abs(verdict.freight_rate - book_rate) / book_rate
        out_of_step = difference > policy.rate_tolerance
        marked.append(
            replace(
                verdict,
                book_freight_rate=book_rate,
                rate_out_of_step=out_of_step,
                reason_text=_reason_text(
                    verdict.shipment,
                    policy,
                    verdict.computed_landed_cost,
                    verdict.gap,
                    verdict.recoverable,
                    out_of_step,
                ),
            )
        )
    return tuple(marked)


def book(
    shipments: tuple[Shipment, ...],
    policy: Policy,
) -> "Book":
    """Analyse every shipment and return the book.

    The second pass is the one that needs the whole book: whether a
    freight rate is out of step is only knowable against the other
    shipments.
    """
    verdicts = tuple(analyse(s, policy) for s in shipments)
    return Book(verdicts=_mark_out_of_step(verdicts, policy), policy=policy)


@dataclass(frozen=True)
class Book:
    """Every shipment, and what to do about them."""

    #: The verdicts, biggest challenge first.
    verdicts: tuple[ShipmentVerdict, ...]

    #: The policy the book was run under.
    policy: Policy

    @property
    def total_challenged(self) -> float:
        """What the quotes add up to more than the parts are worth.

        This is the gross figure: what the business is being asked
        for beyond the parts, across every shipment with a quote that
        is too high. It is not what the business will get back, and
        it is not every shipment's landed cost.
        """
        return sum(v.gap for v in self.verdicts if v.gap is not None and v.gap > 0)

    @property
    def total_challenged_worthwhile(self) -> float:
        """What the shipments worth challenging add up to, above the
        parts.

        This is a share of `total_challenged`, and it is the share the
        expected-back figure is worked out from. Adding the two to
        each other would double-count, so the report says which is
        which.
        """
        return sum(
            v.gap
            for v in self.verdicts
            if v.verdict is Verdict.CHALLENGE and v.gap is not None
        )

    @property
    def total_overquoted_small(self) -> float:
        """What the shipments whose gaps are too small to argue over
        add up to, above the parts.

        These are not in the figure the business expects back, because
        the business will not make the argument. They are reported
        separately so that the two figures cannot be confused.
        """
        return sum(
            v.gap
            for v in self.verdicts
            if v.verdict is Verdict.CHALLENGE_SMALL and v.gap is not None
        )

    @property
    def total_recoverable(self) -> float:
        """What the business expects to get back from challenging.

        This is the money from the shipments worth challenging, and
        only those. It is the figure the "worth challenging" list
        adds up to, and a reader who adds the list and compares it
        with this number will find they agree.
        """
        return sum(v.recoverable for v in self.worth_challenging)

    @property
    def total_underquoted(self) -> float:
        """What the quotes add up to below the parts.

        This is money the business is *not* paying. It is not a
        saving, because a quote that does not add up is a quote
        somebody has to explain.
        """
        return sum(
            abs(v.gap) for v in self.verdicts if v.gap is not None and v.gap < 0
        )

    @property
    def total_underquoted_worthwhile(self) -> float:
        """What the shipments whose quotes are too far below the parts
        add up to.

        This is the part of `total_underquoted` that is big enough to
        ask about, and it is what the "worth asking about" list adds
        up to.
        """
        return sum(
            abs(v.gap)
            for v in self.verdicts
            if v.verdict is Verdict.UNDERQUOTED and v.gap is not None
        )

    @property
    def total_underquoted_small(self) -> float:
        """What the shipments whose quotes are only slightly below the
        parts add up to.

        These are too small to chase, and they are not in the "worth
        asking about" list.
        """
        return sum(
            abs(v.gap)
            for v in self.verdicts
            if v.verdict is Verdict.UNDERQUOTED_SMALL and v.gap is not None
        )

    @property
    def total_landed_cost(self) -> float:
        """What the shipment actually costs, across every shipment."""
        return sum(v.computed_landed_cost for v in self.verdicts)

    @property
    def total_duty(self) -> float:
        """The duty paid, across every shipment."""
        return sum(v.duty for v in self.verdicts)

    @property
    def total_freight(self) -> float:
        """The freight paid, across every shipment."""
        return sum(
            amount
            for v in self.verdicts
            for kind, amount in v.elements
            if kind is CostKind.FREIGHT
        )

    @property
    def duty_rate(self) -> float:
        """Duty as a share of the landed cost.

        This is the number a buyer is asked about: what share of the
        cost of getting the goods here is tax. It is duty over the
        landed cost, not duty over the goods value, because that is
        what it is a share of.
        """
        landed = self.total_landed_cost
        if landed <= 0:
            return 0.0
        return self.total_duty / landed

    @property
    def worth_challenging(self) -> tuple[ShipmentVerdict, ...]:
        """The shipments the tool says to challenge."""
        return tuple(v for v in self.verdicts if v.verdict is Verdict.CHALLENGE)

    @property
    def worth_challenging_total(self) -> float:
        """What the shipments worth challenging would bring in."""
        return sum(v.recoverable for v in self.worth_challenging)

    @property
    def underquoted(self) -> tuple[ShipmentVerdict, ...]:
        """The shipments whose quotes are below the parts by enough to
        matter."""
        return tuple(v for v in self.verdicts if v.verdict is Verdict.UNDERQUOTED)

    @property
    def worth_reviewing(self) -> tuple[ShipmentVerdict, ...]:
        """The shipments whose rates are out of step with the book."""
        return tuple(v for v in self.verdicts if v.verdict is Verdict.REVIEW)
