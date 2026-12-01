"""The inputs and the policy: what the business has to tell the tool.

Everything in this module is a *fact about the business* or a *fact
about a purchase order*. The judgements live in `engine.py`; the
reading lives in `report.py`.

The subject is a distinction that gets blurred constantly: the price
the business **agreed** and the price it **paid**. Between them sit
quantity breaks, currency moves, freight, and the small decisions
nobody records -- a rush order, a substitution, a rounding. Most of
those are legitimate. A few are not, and the ones that are not are
money.

The vocabulary:

- a **contract line** is the price the business agreed for a part, at
  a quantity, with a supplier;
- a **purchase order** is what the business asked for and what it was
  charged;
- the **variance** is the difference between the agreed price and the
  charged price;
- and an **overpay** is a variance the business should not have
  accepted, which is not the same thing as a variance that exists.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class VarianceKind(str, Enum):
    """What kind of difference between the agreed and the charged price."""

    NONE = "none"
    """The price charged is the price agreed. Nothing to look at."""

    OVERPAY = "overpay"
    """The business was charged more than it agreed to pay."""

    UNDERPAY = "underpay"
    """The business was charged less than it agreed to pay.

    This is reported, and it is not a saving. A supplier who
    undercharges is a supplier whose invoice is wrong, and an invoice
    that is wrong is an invoice that gets audited, disputed, and
    eventually reversed. It is worth knowing about, but it is not
    money in the bank.
    """

    UNPRICED = "unpriced"
    """The purchase order has no contract line behind it at all.

    There is nothing to compare the charged price against, so there is
    no variance -- and that is exactly why it needs saying. An order
    with no agreed price is the order most likely to be wrong.
    """


class Verdict(str, Enum):
    """What to do about a purchase order."""

    CLAIM = "claim"
    """The business was overcharged by more than it is worth chasing."""

    DISPUTE = "dispute"
    """The business was overcharged, and the amount is worth raising,
    but not worth a credit note on its own."""

    MONITOR = "monitor"
    """Nothing to claim, but something worth watching."""

    OK = "ok"
    """The price is the agreed price. Nothing to do."""

    UNDERCHARGED = "undercharged"
    """The business was charged less than it agreed to pay. The
    invoice is wrong, and somebody should know before it is reversed."""


@dataclass(frozen=True)
class ContractLine:
    """The price the business agreed, for one part with one supplier.

    A line is a *price for a quantity*, not a price. Suppliers discount
    for volume, so a single agreed price is a fiction that a business
    with any volume at all does not live in.
    """

    #: The part.
    part: str

    #: The quantity this line is the price for.
    quantity: float

    #: The agreed unit price at that quantity.
    unit_price: float

    #: The supplier the price was agreed with.
    supplier: str = ""

    #: A free-text note, for the reader.
    note: str = ""

    def __post_init__(self) -> None:
        if self.quantity <= 0:
            raise ValueError("a contracted quantity must be positive")
        if self.unit_price < 0:
            raise ValueError("a contracted unit price cannot be negative")


@dataclass(frozen=True)
class PurchaseOrder:
    """One purchase order: what was ordered, and what it was charged."""

    #: The purchase order number, for the reader.
    reference: str

    #: The part that was ordered.
    part: str

    #: The supplier that was charged.
    supplier: str

    #: The quantity ordered.
    quantity: float

    #: The unit price the business was charged.
    charged_unit_price: float

    #: The contract line this order should have been priced from, if
    #: there is one. None means the order has no agreed price behind
    #: it.
    contract: ContractLine | None = None

    #: Whether the order was delivered in full. A short delivery is
    #: billed short, and the difference between a short delivery and
    #: a short payment is not the business's to decide.
    delivered_quantity: float | None = None

    def __post_init__(self) -> None:
        if self.quantity <= 0:
            raise ValueError("an ordered quantity must be positive")
        if self.charged_unit_price < 0:
            raise ValueError("a charged unit price cannot be negative")
        if self.delivered_quantity is not None:
            if self.delivered_quantity < 0:
                raise ValueError("a delivered quantity cannot be negative")
            if self.delivered_quantity > self.quantity:
                raise ValueError("cannot deliver more than was ordered")


@dataclass(frozen=True)
class Policy:
    """What the business has told the tool.

    These are facts about the business that cannot be derived from a
    supplier's price list.
    """

    #: The money by which an overpayment must be worth before it is
    #: worth raising with the supplier.
    material_amount: float = 250.0

    #: The share of an overpayment the business expects to get back.
    #: Suppliers credit overcharges late, or not at all, and a tool
    #: that assumes the whole overpayment lands is a tool that
    #: overstates.
    recovery_rate: float = 0.85

    #: The share of the spend on orders that have no agreed price that
    #: the business expects to be in order. Anything above this and
    #: the gap is worth escalating as a process problem.
    unpriced_tolerance: float = 0.10

    def __post_init__(self) -> None:
        if self.material_amount < 0:
            raise ValueError("a material amount cannot be negative")
        if not 0.0 <= self.recovery_rate <= 1.0:
            raise ValueError("a recovery rate must be between 0 and 1")
        if not 0.0 <= self.unpriced_tolerance <= 1.0:
            raise ValueError("an unpriced tolerance must be between 0 and 1")


@dataclass(frozen=True)
class OrderVerdict:
    """What the tool worked out about one purchase order."""

    order: PurchaseOrder
    policy: Policy

    #: The agreed unit price, or None when the order has no contract
    #: line behind it.
    agreed_unit_price: float | None

    #: The difference per unit between the charged price and the
    #: agreed price. Positive means the business was overcharged.
    unit_variance: float | None

    #: The whole difference across the order. Positive means the
    #: business was overcharged.
    total_variance: float | None

    #: The money the business expects to get back, after the recovery
    #: rate. Zero when there is nothing to recover.
    recoverable: float

    #: What kind of difference this is.
    kind: VarianceKind

    #: The units that were invoiced but never delivered, and what they
    #: were worth. Zero when the delivery was complete.
    undelivered_quantity: float

    #: The money paid for units that were never delivered.
    undelivered_value: float

    #: The plain-language reason for the verdict.
    reason_text: str

    @property
    def verdict(self) -> Verdict:
        """What to do about this order.

        An overpayment the business will not bother to collect is not
        a claim. The material amount is what the business says an
        overpayment has to be worth before it is worth the email, and
        one below it is reported as worth raising but not worth a
        credit note on its own.

        Units that were invoiced but never delivered are money the
        business can get back whatever the price was, so they are
        checked before the price is. An order where the price agreed
        and the goods did not arrive is not an order with nothing to
        do.
        """
        if self.kind is VarianceKind.UNPRICED:
            return Verdict.MONITOR
        if self.undelivered_value > 0:
            if self.recoverable >= self.policy.material_amount:
                return Verdict.CLAIM
            return Verdict.DISPUTE
        if self.kind is VarianceKind.UNDERPAY:
            return Verdict.UNDERCHARGED
        if self.kind is VarianceKind.NONE:
            return Verdict.OK
        if self.recoverable >= self.policy.material_amount:
            return Verdict.CLAIM
        return Verdict.DISPUTE
