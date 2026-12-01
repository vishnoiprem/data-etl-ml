"""What poor quality costs, and whose fault it is.

A business buys goods. Some of them arrive defective. The cost of
that is not one number, and the tool that measures it has to be
careful about two things.

**A defect is not one number.** What happens to a defective unit
depends on what the defect is and what the business does about it:

- **Scrap.** The unit is thrown away. The business paid for it and
  gets nothing, and the customer waits.
- **Rework.** The unit is fixed and sold. The business paid for the
  unit *and* for the fixing, and the unit eats margin it will never
  see.
- **Return.** The unit goes back to the supplier. The money comes back
  eventually, but the freight goes both ways and nobody buys the
  space it took.
- **Claim.** The unit is shipped and fails at the customer. The
  business pays for the replacement and the call-out, and the
  customer's patience runs out.

**A defect found at the customer is not a defect found at the
door.** The same defect rate, caught on incoming inspection, is a
scrap and a rework. Caught by the customer, it is a replacement, a
call-out and a lost account. So where each defect was found is part
of what it costs.

The pieces:

- `Disposition`: what happens to a defective unit
- `Cause`: whose fault the defect is
- `Defect`: one defect record, and what it costs
- `Shipment`: goods received, and the defects found in them
- `Supplier`: a supplier's book of shipments, and what it adds up to
- `Policy`: what the business knows about its own costs
- `Quality`: the verdict on one supplier
- `Outcome`: what to do about one supplier
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class Disposition(str, Enum):
    """What happens to a defective unit."""

    #: Thrown away. The business paid for it and gets nothing.
    SCRAP = "scrap"
    #: Fixed and sold. The business paid for the unit and for the
    #: fixing, and the unit eats margin it will never see.
    REWORK = "rework"
    #: Sent back to the supplier. The money comes back eventually, but
    #: the freight goes both ways and the space is lost.
    RETURN = "return"
    #: Shipped and failed at the customer. The business pays for the
    #: replacement, the call-out, and the goodwill.
    CLAIM = "claim"


class Cause(str, Enum):
    """Whose fault the defect is."""

    #: The goods did not meet the specification. The supplier's fault,
    #: and the only cause the supplier can be charged for.
    SUPPLIER = "supplier"
    #: Damaged in transit. The carrier's fault, or the supplier's
    #: packing. Either way, not the business's own doing, and not
    #: charged to the supplier by default.
    TRANSIT = "transit"
    #: The specification itself was wrong. The business's fault, and
    #: the most expensive mistake in the book: it is paid for on
    #: every shipment until somebody fixes it.
    SPECIFICATION = "specification"
    #: The business damaged them itself, in storage or in handling.
    HANDLING = "handling"


class Outcome(str, Enum):
    """What to do about one supplier."""

    #: Nothing to do. The goods come as specified.
    GOOD = "good"
    #: The quality is acceptable and worth watching.
    WATCH = "watch"
    #: The quality is bad and it is costing real money.
    FIX = "fix"
    #: The quality is bad and nothing can be done about it.
    REPLACE = "replace"
    #: There is not enough in the book to say anything.
    NOT_ENOUGH_TO_SAY = "not_enough_to_say"


@dataclass(frozen=True)
class Defect:
    """One defect record: what was wrong, how much of it, and where it
    was found.

    The record carries the **value** of the defective goods, not just
    a count, because the value rate and the unit rate are the same
    number only when every unit in the shipment is worth the same.
    They differ exactly when the defects are concentrated in the
    expensive goods, which is the case that matters: the business is
    losing the money, not the count.
    """

    #: The order's own reference.
    defect_id: str
    #: Which supplier the goods came from.
    supplier_name: str
    #: How many units were defective.
    quantity: int = 0
    #: What the defective units cost the business to buy.
    defective_value: float = 0.0
    #: What happened to them.
    disposition: Disposition = Disposition.SCRAP
    #: Whose fault it is.
    cause: Cause = Cause.SUPPLIER
    #: Where the defect was found. A defect found at the customer
    #: costs far more than one caught at the door, and the difference
    #: is the whole argument for inspecting.
    found_at: str = "incoming"
    #: The date the defect was found.
    found_date: date = date(2026, 1, 1)

    def __post_init__(self) -> None:
        if self.quantity < 0:
            raise ValueError(f"a defect quantity cannot be negative, got {self.quantity}")
        if self.defective_value < 0:
            raise ValueError(
                f"a defective value cannot be negative, got {self.defective_value}"
            )

    @property
    def is_supplier_fault(self) -> bool:
        """Whether the supplier can be charged for this defect."""
        return self.cause is Cause.SUPPLIER

    @property
    def is_customer_fault(self) -> bool:
        """Whether this defect was found at the customer.

        A defect caught at the door is a cost of inspection. A defect
        that reaches the customer is a cost of quality, and it is much
        the larger one.
        """
        return self.found_at.lower() == "customer"

    def as_text(self) -> str:
        """The defect, the way a quality report writes it."""
        return f"{self.quantity} {self.disposition.value}"


@dataclass(frozen=True)
class Shipment:
    """Goods received from a supplier, and the defects found in them.

    The shipment carries what was bought — the units and their value
    — so the defect rates have a denominator. Without it the tool can
    say how many units were defective but not what share, and the
    share is the number that means something.
    """

    #: The order's own reference.
    shipment_id: str
    #: Which supplier it came from.
    supplier_name: str
    #: How many units were received.
    units_received: int = 0
    #: What the units cost the business to buy.
    goods_value: float = 0.0
    #: The defects found in this shipment.
    defects: tuple[Defect, ...] = ()
    #: When the goods arrived.
    received_date: date = date(2026, 1, 1)

    def __post_init__(self) -> None:
        if self.units_received < 0:
            raise ValueError(
                f"units received cannot be negative, got {self.units_received}"
            )
        if self.goods_value < 0:
            raise ValueError(
                f"a goods value cannot be negative, got {self.goods_value}"
            )

    @property
    def unit_cost(self) -> float:
        """What one unit cost, on average."""
        if self.units_received <= 0:
            return 0.0
        return self.goods_value / self.units_received

    @property
    def defective_units(self) -> int:
        """How many units were defective."""
        return sum(d.quantity for d in self.defects)

    @property
    def defective_value(self) -> float:
        """What the defective units cost the business to buy."""
        return sum(d.defective_value for d in self.defects)

    @property
    def good_units(self) -> int:
        """How many units arrived fit to sell."""
        return max(0, self.units_received - self.defective_units)

    @property
    def defect_rate(self) -> float:
        """The share of units that were defective."""
        if self.units_received <= 0:
            return 0.0
        return self.defective_units / self.units_received

    @property
    def defect_value_rate(self) -> float:
        """The share of the money that was defective."""
        if self.goods_value <= 0:
            return 0.0
        return self.defective_value / self.goods_value

    def as_text(self) -> str:
        """The shipment, the way a quality report writes it."""
        return f"{self.units_received} units"


@dataclass(frozen=True)
class Policy:
    """What the business knows about its own costs.

    Every rate here is a fact about the business that cannot be
    derived from a list of shipments: what a rework costs per unit,
    what a call-out costs, what a return costs in freight, what the
    margin is on the goods, and what the money costs.

    Where the business has not said, the tool says nothing rather than
    guessing. A cost that is not known is reported as not known, not
    as zero, because zero is a number that says "this cost nothing".
    """

    #: What it costs to rework one defective unit.
    rework_cost: float = 0.0
    #: What it costs to send one defective unit back, in freight and
    #: handling. The money comes back; the freight does not.
    return_freight: float = 0.0
    #: What it costs to send someone out to a customer whose goods
    #: have failed. The replacement goods are not in here: they are
    #: derived from the value of the goods that failed.
    callout_cost: float = 0.0
    #: The margin the business makes on the goods. If it is given, a
    #: reworked unit carries the cost of the margin it will never
    #: see. If it is not, the rework costs what it costs.
    #:
    #: **None means "not known"; zero means "no margin".** A business
    #: that sells at cost has a margin of zero, and zero is a real
    #: answer: its reworked units earn nothing. A business that has
    #: not said what its margin is has no answer here, and the two
    #: must not be confused: charging a known margin of zero and
    #: charging no margin at all are the same number, but only one
    #: of them is a claim the business has made.
    margin: float | None = None
    #: The cost of money.
    cost_of_money: float = 0.08
    #: How many days the money is out on a returned unit, when the
    #: supplier pays later. The cost of money for those days is the
    #: cost of waiting.
    return_days: int = 30

    def __post_init__(self) -> None:
        for name in ("rework_cost", "return_freight", "callout_cost"):
            value = getattr(self, name)
            if value < 0:
                raise ValueError(f"{name.replace('_', ' ')} cannot be negative, got {value}")
        if self.margin is not None and self.margin < 0:
            raise ValueError(f"a margin cannot be negative, got {self.margin}")
        if self.cost_of_money < 0:
            raise ValueError(f"a cost of money cannot be negative, got {self.cost_of_money}")
        if self.return_days < 0:
            raise ValueError(f"return days cannot be negative, got {self.return_days}")

    @property
    def knows_margin(self) -> bool:
        """Whether the business has said what the margin is.

        Zero is a real answer — a business that sells at cost has no
        margin — so the only way of not knowing is to leave the
        margin out of the policy altogether.
        """
        return self.margin is not None


@dataclass(frozen=True)
class Supplier:
    """A supplier, its book of shipments, and what it sells.

    The demand figure is what makes the inspection cost computable.
    A business that inspects its incoming goods pays for every unit
    it inspects, and the units come from the supplier's shipments.
    """

    #: The supplier's name.
    supplier_name: str
    #: The shipments received from them.
    shipments: tuple[Shipment, ...] = ()
    #: The share of units the business inspects, as a fraction. Zero
    #: means it inspects nothing, and finds out at the customer.
    inspection_rate: float = 0.0
    #: What it costs to inspect one unit.
    inspection_cost: float = 0.0

    def __post_init__(self) -> None:
        if not 0.0 <= self.inspection_rate <= 1.0:
            raise ValueError(
                f"an inspection rate is a share of the units, got {self.inspection_rate}"
            )
        if self.inspection_cost < 0:
            raise ValueError(
                f"an inspection cost cannot be negative, got {self.inspection_cost}"
            )

    @property
    def defects(self) -> list[Defect]:
        """Every defect found in this supplier's shipments."""
        return [d for s in self.shipments for d in s.defects]

    @property
    def units_received(self) -> int:
        """How many units the supplier has delivered."""
        return sum(s.units_received for s in self.shipments)

    @property
    def goods_value(self) -> float:
        """What the business has bought from this supplier."""
        return sum(s.goods_value for s in self.shipments)

    @property
    def defective_units(self) -> int:
        """How many units were defective."""
        return sum(s.defective_units for s in self.shipments)

    @property
    def defective_value(self) -> float:
        """What the defective units cost the business to buy."""
        return sum(s.defective_value for s in self.shipments)

    @property
    def defect_rate(self) -> float:
        """The share of units that were defective."""
        if self.units_received <= 0:
            return 0.0
        return self.defective_units / self.units_received

    @property
    def defect_value_rate(self) -> float:
        """The share of the money that was defective."""
        if self.goods_value <= 0:
            return 0.0
        return self.defective_value / self.goods_value

    @property
    def units_inspected(self) -> float:
        """How many units the business inspected."""
        return self.units_received * self.inspection_rate

    @property
    def inspection_cost_total(self) -> float:
        """What the inspection cost the business."""
        return self.units_inspected * self.inspection_cost

    def as_text(self) -> str:
        """The supplier's name and what it is bought for."""
        return self.supplier_name


@dataclass(frozen=True)
class Quality:
    """One supplier's quality record, and what to do about it.

    The costs are kept apart because they are different kinds of
    number:

    - `defect_cost` is the money lost on the defects. A bill for
      what happened.
    - `escape_cost` is the money lost on the defects that reached the
      customer. A bill for what happened, but a much bigger one.
    - `inspection_cost` is the money spent looking for the defects. A
      standing cost, every time, for as long as the quality is in
      doubt.
    """

    supplier: Supplier
    #: What the business told the tool it costs. The report needs it
    #: to say whether a cost that was not priced is missing.
    policy: Policy = Policy()
    #: The verdict.
    outcome: Outcome = Outcome.GOOD
    #: The number of shipments received.
    shipment_count: int = 0
    #: The share of units that were defective.
    defect_rate: float = 0.0
    #: The share of the money that was defective.
    defect_value_rate: float = 0.0
    #: The share of units that were defective **and the supplier's
    #: fault**. This is the rate the verdict is judged on, because a
    #: defect the business caused itself is not the supplier's to be
    #: judged on.
    supplier_fault_rate: float = 0.0
    #: The share of the money that was defective **and the supplier's
    #: fault**.
    supplier_fault_value_rate: float = 0.0
    #: The average number of days late the defects were found.
    average_days_to_detect: float = 0.0
    #: How many **units** reached the customer. Units, not records:
    #: three widgets that failed at three customers is three escapes,
    #: and counting it as one understates the exposure threefold.
    escapes: int = 0
    #: The money lost on the defects the business found itself.
    defect_cost: float = 0.0
    #: The money lost on the defects that reached the customer.
    escape_cost: float = 0.0
    #: What the inspection cost the business.
    inspection_cost: float = 0.0
    #: The money tied up in goods that cannot be sold.
    unsellable_value: float = 0.0
    #: The cost of money on that money.
    holding_cost: float = 0.0
    #: What the supplier should be held to: the cost of the defects
    #: that are the supplier's fault. Nothing else.
    supplier_fault_cost: float = 0.0
    #: The cost of the defects that were the business's own doing.
    own_fault_cost: float = 0.0
    #: The cost that belongs to neither party: the inspection, and the
    #: cost of money on goods nobody can sell. It is the price of not
    #: knowing, and it is not a bill for anybody.
    unattributed_cost: float = 0.0
    #: Why the outcome is what it is.
    reason: str = ""

    @property
    def total_cost(self) -> float:
        """What the quality costs the business.

        Four pieces, and they are different kinds of number:

        - **The defects.** What the units the business found itself
          cost to deal with.
        - **The escapes.** What the units that reached the customer
          cost. These are the largest by a long way, and they are the
          argument for inspecting.
        - **The inspection.** What looking for the defects costs,
          every time.
        - **The holding.** The cost of money on the goods that cannot
          be sold.

        The business pays all four, so the total is what the supplier
        is worth fixing by.
        """
        return (
            self.defect_cost
            + self.escape_cost
            + self.inspection_cost
            + self.holding_cost
        )

    @property
    def defect_bill(self) -> float:
        """The bills for the defects themselves.

        The defects the business found, plus the defects that reached
        the customer. The inspection and the holding are not defects,
        so they are not in this: this is what the quality problem
        itself cost.
        """
        return self.defect_cost + self.escape_cost

    @property
    def attributable_bill(self) -> float:
        """Every cost that belongs to somebody.

        The defect bill, plus the cost of money on the goods the
        defects made unsellable. The inspection is not in here: it
        belongs to nobody, so it is not in a share of the blame.

        This is the right denominator for "whose fault is this". A
        share that could come out above one hundred percent is not a
        share of anything.
        """
        return self.defect_bill + self.holding_cost

    @property
    def supplier_fault_share(self) -> float:
        """How much of the blame is the supplier's.

        A business with a bad specification can have a book of
        defects and none of them the supplier's doing. This says how
        much of the mess to put on the supplier's bill.

        The denominator is the **attributable bill**, not the total
        cost: the inspection belongs to nobody and would otherwise
        quietly dilute the answer.
        """
        if self.attributable_bill <= 0:
            return 0.0
        return self.supplier_fault_cost / self.attributable_bill

    @property
    def own_fault_share(self) -> float:
        """How much of the blame was the business's own doing."""
        if self.attributable_bill <= 0:
            return 0.0
        return self.own_fault_cost / self.attributable_bill

    @property
    def is_good(self) -> bool:
        """Whether the supplier's quality is acceptable."""
        return self.outcome in (Outcome.GOOD, Outcome.WATCH)


@dataclass
class Plan:
    """The whole book of suppliers, and where the money is going.

    The point is the ranking. A business buys from thirty suppliers
    and cannot fix all of them. The question worth answering is which
    two or three are worth a conversation, and the answer is the ones
    whose quality is costing the most money.
    """

    #: The verdict on each supplier.
    qualities: list[Quality] = field(default_factory=list)
    #: What the business knows about its own costs.
    policy: Policy = Policy()
    #: The goods received across the whole book.
    goods_received: float = 0.0
    #: The money tied up in goods that cannot be sold.
    unsellable_value: float = 0.0
    #: What the business's own doing cost it: the defects caused by
    #: its own specification and its own handling. This is money the
    #: business spent on itself.
    own_fault_cost: float = 0.0
    #: What belongs to neither party across the book: the inspection
    #: and the cost of money on goods nobody can sell.
    unattributed_cost: float = 0.0
    #: Why the plan is what it is.
    reason: str = ""

    @property
    def worth_fixing(self) -> list[Quality]:
        """The suppliers worth a conversation, most expensive first.

        **A supplier whose defects reached the customer comes first,
        whatever the money says.** A defect that escapes to a customer
        costs a replacement, a call-out and the account; there is no
        point negotiating a specification with a supplier that has
        already cost the business a customer.

        **A supplier who is not at fault is not on the list at all.**
        A defect the business caused itself is worth a conversation
        with the business, not with the supplier.
        """
        return sorted(
            (
                q
                for q in self.qualities
                if q.outcome in (Outcome.FIX, Outcome.REPLACE)
                and q.supplier_fault_cost > 0
            ),
            key=lambda q: (q.escapes > 0, q.total_cost),
            reverse=True,
        )

    @property
    def total_cost(self) -> float:
        """What the whole book's quality costs."""
        return sum(q.total_cost for q in self.qualities)

    @property
    def total_escapes(self) -> int:
        """How many units reached customers across the book."""
        return sum(q.escapes for q in self.qualities)

    @property
    def total_supplier_fault_cost(self) -> float:
        """What the suppliers should be held to across the book."""
        return sum(q.supplier_fault_cost for q in self.qualities)

    @property
    def total_defect_bill(self) -> float:
        """What the defects themselves cost across the book.

        The bills for the defects the business found and the defects
        that reached the customer. The inspection and the holding are
        not in here: they are not the quality problem, they are what
        the quality problem costs to live with.
        """
        return sum(q.defect_bill for q in self.qualities)

    @property
    def total_attributable_bill(self) -> float:
        """Every cost across the book that belongs to somebody."""
        return sum(q.attributable_bill for q in self.qualities)

    @property
    def own_fault_share(self) -> float:
        """How much of the blame was the business's own doing.

        The denominator is the attributable bill, not the total cost,
        so the inspection does not quietly dilute the answer.
        """
        if self.total_attributable_bill <= 0:
            return 0.0
        return self.own_fault_cost / self.total_attributable_bill
