"""The judgement: what the business agreed to, and what it was charged.

The arithmetic here is the whole point of the tool, and every rule in
it is a rule that has to be *priced* rather than assumed:

- a price is agreed for a **quantity**, so an order above the
  contracted quantity is priced by the break, not by the contract line
  it happens to reference;
- spend the supplier pays no rebate on contributes nothing -- and here
  the same discipline applies to freight, which is often invoiced on
  the same line as the goods;
- a short delivery is billed short, and the business is not the one
  that decides whether a shortfall is a discount or a mistake;
- and an overpayment the business expects to recover is not the same
  as an overpayment it made: the recovery rate is the difference
  between the two, and a tool that reports the gross figure as cash
  overstates.
"""

from __future__ import annotations

from dataclasses import dataclass

from .model import (
    ContractLine,
    OrderVerdict,
    Policy,
    PurchaseOrder,
    VarianceKind,
    Verdict,
)


@dataclass(frozen=True)
class Book:
    """Every purchase order, and what to do about them."""

    #: The verdicts, biggest recoverable amount first.
    verdicts: tuple[OrderVerdict, ...]

    #: The policy the book was run under.
    policy: Policy

    @property
    def total_overpaid(self) -> float:
        """What the business was overcharged, across every order.

        This is the gross figure: what the invoices say. It is not
        what the business will get back, and it is not what it paid
        over and above the agreed price, because the two are different
        numbers whenever some of the spend is unpriced or
        undercharged.
        """
        return sum(
            v.total_variance for v in self.verdicts if v.total_variance and v.total_variance > 0
        )

    @property
    def total_recoverable(self) -> float:
        """What the business expects to get back.

        This is the sum of two different things: the money owed back
        because the price was wrong, and the money owed back because
        the goods never arrived. They are reported separately, because
        a headline that introduces one of them with "of that" claims
        the second is a part of the first, and it is not.
        """
        return sum(v.recoverable for v in self.verdicts)

    @property
    def total_undelivered(self) -> float:
        """What was paid for goods that were never delivered.

        This is not an overpayment. The price was the agreed price;
        the invoice was for more units than arrived. It is money the
        business can get back, and it is counted on its own so the
        summary does not put it inside the overpayment total.
        """
        return sum(v.undelivered_value for v in self.verdicts)

    @property
    def total_overpay_recoverable(self) -> float:
        """What is expected back from the overpayments alone.

        This is the part of `total_recoverable` that comes from prices
        being wrong, and it is the part that is "of" the overpayment
        total.
        """
        return sum(
            v.recoverable for v in self.verdicts if v.undelivered_value == 0
        )

    @property
    def total_underpaid(self) -> float:
        """What the business was charged less than it agreed to pay.

        This is not a saving. It is an invoice that is wrong, and it
        is counted separately so it cannot be mistaken for money.
        """
        return sum(
            -v.total_variance for v in self.verdicts if v.total_variance and v.total_variance < 0
        )

    @property
    def unpriced_spend(self) -> float:
        """What was spent on orders that have no agreed price.

        An order with no agreed price is an order where nothing can
        be checked, and it is measured in money because that is the
        size of the exposure.
        """
        return sum(
            v.order.quantity * v.order.charged_unit_price
            for v in self.verdicts
            if v.kind is VarianceKind.UNPRICED
        )

    @property
    def unpriced_share(self) -> float:
        """The share of the spend that has no agreed price behind it."""
        spend = sum(
            v.order.quantity * v.order.charged_unit_price for v in self.verdicts
        )
        if spend <= 0:
            return 0.0
        return self.unpriced_spend / spend

    @property
    def worth_claiming(self) -> tuple[OrderVerdict, ...]:
        """The orders the tool says to claim on."""
        return tuple(v for v in self.verdicts if v.verdict is Verdict.CLAIM)

    @property
    def worth_claiming_total(self) -> float:
        """What the orders worth claiming would bring in."""
        return sum(v.recoverable for v in self.worth_claiming)


def _agreed_price(
    contract: ContractLine,
    quantity: float,
    breaks: tuple[ContractLine, ...],
) -> float:
    """The unit price the business agreed for `quantity` units.

    The contract line is the price at the contracted quantity. The
    breaks are the quantity breaks the supplier offered above it, and
    the one that applies is the largest break the order reaches.

    An order *below* the contracted quantity is still priced at the
    contracted price: the business negotiated a price and then bought
    less of it. The supplier's discount for volume was not earned, but
    the price was not renegotiated either, and the business owes what
    it agreed.
    """
    # A break belongs to the part it was offered for. Matching on the
    # quantity alone applies one part's break to another, and the tool
    # then reports the business as overcharged by a number that has
    # nothing to do with the order.
    applicable = [
        b
        for b in breaks
        if b.part == contract.part and b.supplier == contract.supplier
        and quantity >= b.quantity
    ]
    if applicable:
        return max(applicable, key=lambda b: b.quantity).unit_price
    return contract.unit_price


def analyse(
    order: PurchaseOrder,
    policy: Policy,
    breaks: tuple[ContractLine, ...] = (),
) -> OrderVerdict:
    """Work out what one purchase order cost against what it should have.

    The figures are all **for this order**, unless the name says
    otherwise.
    """
    contract = order.contract

    if contract is None:
        # There is no agreed price, so there is no variance. The tool
        # cannot say the business was overcharged -- it has nothing to
        # compare against. But it can say that the order is unpriced,
        # and that is the finding.
        reason = (
            f"there is no agreed price for {order.part} with {order.supplier},"
            f" so there is nothing to compare the charge against"
        )
        return OrderVerdict(
            order=order,
            policy=policy,
            agreed_unit_price=None,
            unit_variance=None,
            total_variance=None,
            recoverable=0.0,
            kind=VarianceKind.UNPRICED,
            undelivered_quantity=0.0,
            undelivered_value=0.0,
            reason_text=reason,
        )

    agreed = _agreed_price(contract, order.quantity, breaks)

    # The quantity that is actually billed. A short delivery is
    # billed short, and the variance is on what was delivered. The
    # business is not the one that decides whether a shortfall is a
    # discount the supplier owes or a mistake that will be corrected.
    delivered_quantity = (
        order.delivered_quantity
        if order.delivered_quantity is not None
        else order.quantity
    )

    unit_variance = order.charged_unit_price - agreed
    total_variance = unit_variance * delivered_quantity

    # Units that were invoiced but never arrived. This is a different
    # defect from a price variance: the price was right, and the
    # business still paid for goods it did not receive. Reporting
    # such an order as "the price charged is the price agreed" is
    # true and useless -- the invoice is wrong in the quantity, and
    # the money is real.
    undelivered_quantity = order.quantity - delivered_quantity
    undelivered_value = undelivered_quantity * order.charged_unit_price

    if abs(unit_variance) < 1e-9:
        kind = VarianceKind.NONE
    elif unit_variance > 0:
        kind = VarianceKind.OVERPAY
    else:
        kind = VarianceKind.UNDERPAY

    # Only an overpayment is money the business can get back. An
    # underpayment is money it was not charged, which is a different
    # kind of problem: the invoice is wrong.
    recoverable = 0.0
    if kind is VarianceKind.OVERPAY:
        recoverable = total_variance * policy.recovery_rate

    # Units that never arrived are money the business can get back
    # whatever the price was. They are added to the recovery, and the
    # reason says so, because a reader who sees "the price charged is
    # the price agreed" underneath an invoice for goods that never
    # arrived will believe there is nothing to chase.
    if undelivered_value > 0:
        recoverable += undelivered_value * policy.recovery_rate

    reason_text = _reason_text(
        order,
        policy,
        agreed,
        unit_variance,
        total_variance,
        kind,
        delivered_quantity,
        undelivered_quantity,
        undelivered_value,
    )

    return OrderVerdict(
        order=order,
        policy=policy,
        agreed_unit_price=agreed,
        unit_variance=unit_variance,
        total_variance=total_variance,
        recoverable=recoverable,
        kind=kind,
        undelivered_quantity=undelivered_quantity,
        undelivered_value=undelivered_value,
        reason_text=reason_text,
    )


def _reason_text(
    order: PurchaseOrder,
    policy: Policy,
    agreed: float,
    unit_variance: float,
    total_variance: float,
    kind: VarianceKind,
    delivered_quantity: float,
    undelivered_quantity: float,
    undelivered_value: float,
) -> str:
    """Why the verdict is what it is, in a sentence.

    The order here is the order the verdict uses, so the sentence and
    the verdict cannot disagree.
    """
    if undelivered_value > 0:
        return (
            f"the business paid for {undelivered_quantity:,.0f} units that"
            f" were never delivered, which is {undelivered_value:,.2f}"
        )

    if kind is VarianceKind.NONE:
        return (
            f"the price charged is the price agreed, {agreed:,.2f} a unit"
        )

    if kind is VarianceKind.UNDERPAY:
        return (
            f"the business was charged {abs(unit_variance):,.2f} a unit less"
            f" than it agreed, so the invoice is wrong"
        )

    if kind is VarianceKind.OVERPAY:
        if total_variance < policy.material_amount:
            return (
                f"the business was overcharged {total_variance:,.2f}, which is"
                f" less than the {policy.material_amount:,.2f} it is worth"
                f" raising on its own"
            )
        return (
            f"the business was overcharged {total_variance:,.2f}, and it"
            f" expects to get {total_variance * policy.recovery_rate:,.2f}"
            f" of it back"
        )

    return "there is no agreed price to compare the charge against"


def book(
    orders: tuple[PurchaseOrder, ...],
    policy: Policy,
    breaks: tuple[ContractLine, ...] = (),
) -> Book:
    """Cost every order in the book, biggest overpayment first."""
    verdicts = tuple(
        sorted(
            (analyse(o, policy, breaks) for o in orders),
            key=lambda v: v.recoverable,
            reverse=True,
        )
    )
    return Book(verdicts=verdicts, policy=policy)
