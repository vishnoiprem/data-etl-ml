"""The inputs and the policy: what the business has to tell the tool.

Everything in this module is a *fact about a shipment*. The judgements
live in `engine.py`; the reading lives in `report.py`.

A freight bill is not one number. It is a base freight charge plus a
set of **accessorials** -- charges the carrier adds for things that
happened to the container rather than to the goods: the box sat at the
terminal too long, the paperwork arrived late, the pallet was the wrong
size. Each one is a real cost, and each one is charged at a rate the
shipper agreed to somewhere in a tariff nobody reads.

The vocabulary:

- a **charge** is one line on the bill, with a code and an amount;
- a **charge kind** says what the line is for -- base freight,
  demurrage, detention, and so on;
- a **free time** allowance is how long the carrier will hold the box
  before charging, and a **tolerance** is the slack the carrier allows
  before it starts;
- and a **bill** is the set of charges for one shipment.

The distinction the whole tool turns on: a charge that is **contracted**
is what the business agreed to pay, and a charge that is **not** is a
question. Most of the money is in the charges nobody checked.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ChargeKind(str, Enum):
    """What kind of charge a line on the bill is."""

    BASE = "base"
    """The freight itself: getting the container from one place to
    another."""

    DEMURRAGE = "demurrage"
    """The box was at the port longer than the free time allowed."""

    DETENTION = "detention"
    """The box was outside the port longer than the free time allowed,
    usually because the shipper could not collect it."""

    PORT = "port"
    """Terminal and wharfage handling, and the local charges that go
    with it."""

    DOCUMENTATION = "documentation"
    """Bills of lading, certificates, customs paperwork."""

    FUEL = "fuel"
    """A surcharge tied to the price of fuel."""

    SECURITY = "security"
    """A security or screening charge at the terminal."""

    CUSTOMS = "customs"
    """Customs clearance and brokerage."""

    OTHER = "other"
    """Anything the carrier has not explained."""


#: The kinds of charge that are **not** base freight -- the extras that
#: are worth checking, because each one is a rate somebody agreed to
#: somewhere and a number somebody else checked.
ACCESSORIAL_KINDS: frozenset[ChargeKind] = frozenset(
    {
        ChargeKind.DEMURRAGE,
        ChargeKind.DETENTION,
        ChargeKind.PORT,
        ChargeKind.DOCUMENTATION,
        ChargeKind.FUEL,
        ChargeKind.SECURITY,
        ChargeKind.CUSTOMS,
    }
)


class Verdict(str, Enum):
    """What to do about a bill."""

    ACCEPT = "accept"
    """Every charge on the bill is one the business agreed to pay."""

    DISPUTE = "dispute"
    """A charge on the bill is not one the business agreed to pay, and
    the amount is worth having back."""

    DISPUTE_SMALL = "dispute_small"
    """A charge on the bill is not one the business agreed to pay, but
    the amount is too small to be worth the argument."""

    UNDERCHARGED = "undercharged"
    """The charge is below the agreed rate. There is no money to get
    back, but the rate used is not the rate the business agreed to,
    and a carrier that under-charges one line gets it back on
    another.

    It is a verdict about a **charge**, not about a bill. A bill can
    be under-charged on one line and over-charged on another, and
    then it is the charge that carries the finding."""

    UNEXPLAINED = "unexplained"
    """There is no agreed rate for this charge, so nothing can be
    checked against it. It is not a charge that is fine -- it is a
    charge nobody checked."""

    REVIEW = "review"
    """The bill is worth a second look. Either a charge is out of
    step with the rest of the book, or the carrier has not explained
    a charge. A charge with no agreed rate is not a charge that is
    agreed."""

    NONE = "none"
    """There is nothing to judge."""


@dataclass(frozen=True)
class Rate:
    """The rate for one kind of charge.

    A rate is a price for one unit of something, and a bill that
    cannot be checked is a bill that cannot be checked because
    somebody did not write down the unit.
    """

    #: What the rate is for.
    kind: ChargeKind

    #: The price for one unit.
    amount: float

    #: What one unit is. "day", "container", "shipment".
    unit: str

    #: How many units the carrier is allowed to charge before it needs
    #: to explain itself. Zero means there is no limit. A rate with no
    #: cap is a rate that can run away, and a cap is what makes a bill
    #: checkable.
    cap: float | None = None

    def __post_init__(self) -> None:
        if self.amount < 0:
            raise ValueError("a rate cannot be negative")
        if self.cap is not None and self.cap < 0:
            raise ValueError("a cap cannot be negative")


@dataclass(frozen=True)
class Charge:
    """One line on a freight bill."""

    #: A reference, for the reader.
    reference: str

    #: What kind of charge it is.
    kind: ChargeKind

    #: What the carrier called it.
    description: str

    #: What was charged.
    amount: float

    #: How many units it was charged for. The bill says so, and the
    #: bill is the thing being checked.
    units: float = 1.0

    #: The rate the business agreed to pay for this kind of charge.
    #: None means there is no agreed rate -- which is itself a finding.
    agreed_rate: float | None = None

    #: The number of units the business was given for free, and the
    #: number it was allowed to be over by before the charge started.
    #: Both are zero when the charge does not have them.
    free_units: float = 0.0
    tolerance_units: float = 0.0

    def __post_init__(self) -> None:
        if self.amount < 0:
            raise ValueError("a charge cannot be negative")
        if self.units < 0:
            raise ValueError("a charge cannot be for a negative number of units")
        if self.free_units < 0:
            raise ValueError("free units cannot be negative")
        if self.tolerance_units < 0:
            raise ValueError("tolerance units cannot be negative")
        if self.agreed_rate is not None and self.agreed_rate < 0:
            raise ValueError("an agreed rate cannot be negative")

    @property
    def chargeable_units(self) -> float:
        """The units that can actually be charged for.

        The free allowance comes off first, and then the tolerance.
        A carrier that charges for the free days is charging for
        something that was free.
        """
        return max(0.0, self.units - self.free_units - self.tolerance_units)


@dataclass(frozen=True)
class Shipment:
    """One shipment, and the bill for it."""

    #: A reference, for the reader.
    reference: str

    #: What was shipped.
    description: str

    #: The carrier that billed it.
    carrier: str

    #: The route, for the reader.
    route: str

    #: The charges on the bill.
    charges: tuple[Charge, ...] = ()

    #: The shipment's own freight bill is not what is being checked --
    #: the base freight is agreed as part of the contract, and it is
    #: here only so that the bill adds up to a total.
    base_freight: float = 0.0

    def __post_init__(self) -> None:
        if self.base_freight < 0:
            raise ValueError("base freight cannot be negative")


@dataclass(frozen=True)
class Policy:
    """What the business has told the tool.

    These are facts about the business that cannot be derived from a
    tariff schedule.
    """

    #: The money by which a dispute must be worth before it is worth
    #: making.
    material_amount: float = 100.0

    #: The share of a disputed charge the business expects to win.
    #: Accessorials are the carrier's own numbers, and a business that
    #: assumes every one of them is recoverable overstates.
    recovery_rate: float = 0.60

    #: The largest gap between a charge's rate and the rate used
    #: elsewhere in the book, as a share, before the rate is worth a
    #: second look.
    rate_tolerance: float = 0.20

    #: The share of the bill above which a carrier that has not
    #: explained itself is worth a second look.
    unexplained_threshold: float = 0.05

    def __post_init__(self) -> None:
        if self.material_amount < 0:
            raise ValueError("a material amount cannot be negative")
        if not 0.0 <= self.recovery_rate <= 1.0:
            raise ValueError("a recovery rate must be between 0 and 1")
        if not 0.0 <= self.rate_tolerance <= 1.0:
            raise ValueError("a rate tolerance must be between 0 and 1")
        if not 0.0 <= self.unexplained_threshold <= 1.0:
            raise ValueError("an unexplained threshold must be between 0 and 1")


@dataclass(frozen=True)
class ChargeVerdict:
    """What the tool worked out about one charge."""

    charge: Charge
    shipment: Shipment
    policy: Policy

    #: What the charge should have cost, given the agreed rate and the
    #: units that can be charged for. It is None when there is no
    #: agreed rate to check against.
    expected_amount: float | None

    #: The difference between the amount charged and the amount
    #: expected. Positive means the business was charged too much.
    #: It is None when there is nothing to compare against.
    excess: float | None

    #: The money the business expects to get back if it disputes this
    #: charge.
    recoverable: float

    #: Why this charge is what it is, in a sentence.
    reason_text: str

    #: Whether the charge's rate is out of step with the rest of the
    #: book.
    rate_out_of_step: bool = False

    #: The rate the rest of the book used for this kind of charge.
    book_rate: float | None = None

    @property
    def verdict(self) -> Verdict:
        """What to do about this charge.

        A dispute the business will not bother to make is not a
        dispute. The material amount is what the business says a
        difference has to be worth before it is worth the argument,
        and one below it is reported but not escalated.

        A charge with **no agreed rate** is not a charge that is
        fine. It is a charge nobody checked, and it is reported as
        unexplained.

        A charge **below** the agreed rate is not a favour. The rate
        used is not the rate the business agreed to.
        """
        if self.expected_amount is None:
            return Verdict.UNEXPLAINED
        if self.excess is not None and self.excess > 0:
            if self.recoverable >= self.policy.material_amount:
                return Verdict.DISPUTE
            return Verdict.DISPUTE_SMALL
        if self.excess is not None and self.excess < 0:
            return Verdict.UNDERCHARGED
        return Verdict.ACCEPT


@dataclass(frozen=True)
class BillVerdict:
    """What the tool worked out about one shipment's bill."""

    shipment: Shipment
    policy: Policy

    #: The verdict for every charge on the bill.
    charge_verdicts: tuple[ChargeVerdict, ...]

    #: What the bill came to.
    billed_total: float

    #: What it should have come to.
    expected_total: float

    #: The difference between the two.
    excess: float

    #: The money the business expects to get back.
    recoverable: float

    #: The charges that are not one the business agreed to pay.
    unexplained_amount: float

    #: Why the verdict is what it is, in a sentence.
    reason_text: str

    @property
    def verdict(self) -> Verdict:
        """What to do about this bill.

        A charge that is not one the business agreed to pay is the
        more urgent finding, so it is the one the verdict leads with.
        A bill that adds up but carries an unexplained charge, a rate
        nobody else is paying, or a charge billed below the agreed
        rate, is worth a second look.
        """
        if not self.charge_verdicts:
            return Verdict.NONE
        if any(v.verdict is Verdict.DISPUTE for v in self.charge_verdicts):
            return Verdict.DISPUTE
        if any(v.verdict is Verdict.DISPUTE_SMALL for v in self.charge_verdicts):
            return Verdict.DISPUTE_SMALL
        if any(v.verdict is Verdict.UNEXPLAINED for v in self.charge_verdicts):
            return Verdict.REVIEW
        if any(v.rate_out_of_step for v in self.charge_verdicts):
            return Verdict.REVIEW
        if any(v.verdict is Verdict.UNDERCHARGED for v in self.charge_verdicts):
            return Verdict.UNDERCHARGED
        return Verdict.ACCEPT


@dataclass(frozen=True)
class Book:
    """Every bill, and what to do about them."""

    #: The verdicts, biggest dispute first.
    verdicts: tuple[BillVerdict, ...]

    #: The policy the book was run under.
    policy: Policy

    @property
    def total_billed(self) -> float:
        """What the carriers billed, across every bill."""
        return sum(v.billed_total for v in self.verdicts)

    @property
    def total_excess(self) -> float:
        """What the bills add up to more than they should.

        This is the gross figure: what the business was charged
        beyond what it agreed to pay. It is not what the business will
        get back.
        """
        return sum(v.excess for v in self.verdicts if v.excess > 0)

    @property
    def total_excess_worthwhile(self) -> float:
        """What the bills worth disputing add up to, above the agreed
        rates.

        This is a share of `total_excess`, and it is the share the
        expected-back figure is worked out from. Adding the two to
        each other would double-count, so the report says which is
        which.
        """
        return sum(v.excess for v in self.worth_disputing if v.excess > 0)

    @property
    def total_recoverable(self) -> float:
        """What the business expects to get back from disputing.

        This is the money from the bills worth disputing, and only
        those. It is the figure the "worth disputing" list adds up
        to, and a reader who adds the list and compares it with this
        number will find they agree.
        """
        return sum(v.recoverable for v in self.worth_disputing)

    @property
    def total_undercharged(self) -> float:
        """What the charges add up to *below* the agreed rates.

        This is money the business is not being charged. It is not a
        saving, because a charge at the wrong rate is a charge
        somebody has to explain.

        It is measured across the **charges**, not across the bills.
        An under-charge is a fact about a rate, and a rate belongs to
        a charge. A bill can be under-charged on one line and
        over-charged on another, and it is the charge that carries
        the finding -- adding up the bills would net the two off and
        lose it.
        """
        return sum(
            abs(c.excess)
            for v in self.verdicts
            for c in v.charge_verdicts
            if c.excess is not None and c.excess < 0
        )

    @property
    def total_excess_small(self) -> float:
        """What the bills whose differences are too small to argue
        over add up to, above what was agreed.

        These are not in the figure the business expects back, because
        the business will not make the argument. They are reported
        separately so that the two figures cannot be confused.
        """
        return sum(
            v.excess
            for v in self.verdicts
            if v.verdict is Verdict.DISPUTE_SMALL and v.excess > 0
        )

    @property
    def total_unexplained(self) -> float:
        """What the bills carry in charges the business has no agreed
        rate for."""
        return sum(v.unexplained_amount for v in self.verdicts)

    @property
    def total_accessorials(self) -> float:
        """What the accessorial charges came to, across every bill.

        This is the money the business did not agree a rate for and
        mostly did not check.
        """
        return sum(
            c.charge.amount
            for v in self.verdicts
            for c in v.charge_verdicts
            if c.charge.kind in ACCESSORIAL_KINDS
        )

    @property
    def accessorial_share(self) -> float:
        """Accessorials as a share of what the carriers billed.

        The number a shipping manager is asked about: what share of
        the bill is extras rather than freight.
        """
        billed = self.total_billed
        if billed <= 0:
            return 0.0
        return self.total_accessorials / billed

    @property
    def worth_disputing(self) -> tuple[BillVerdict, ...]:
        """The bills the tool says to dispute."""
        return tuple(v for v in self.verdicts if v.verdict is Verdict.DISPUTE)

    @property
    def worth_disputing_total(self) -> float:
        """What the bills worth disputing would bring in."""
        return sum(v.recoverable for v in self.worth_disputing)

    @property
    def worth_reviewing(self) -> tuple[BillVerdict, ...]:
        """The bills worth a second look."""
        return tuple(v for v in self.verdicts if v.verdict is Verdict.REVIEW)
