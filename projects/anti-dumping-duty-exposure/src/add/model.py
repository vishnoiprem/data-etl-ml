"""The inputs, and the policy, for an anti-dumping exposure.

An anti-dumping duty is a percentage of the **declared value** of the
goods. That makes it different from a tariff-rate quota and different
from an ordinary duty in one important way: the base is a number the
business chooses, at least until the authority decides otherwise. A
business that has been declaring its goods cheaply is exposed on a much
larger base than it thinks it is.

There are three numbers in an anti-dumping order, and they are
different numbers:

- the **cash deposit rate**, which is collected when the goods cross
  the border;
- the **final assessment rate**, which is what the authority decides
  the goods were really worth, and against which the deposit is
  trued up; and
- the **deposit already paid**, which reduces what is still owed.

A tool that applies the cash deposit rate and stops there is telling
the business the least bad of the two numbers.

Two more things sit on top. A **volume cap** limits how much of the
period's quantity can come in at the low duty rate; the goods over the
cap are charged at the full rate. And the **declared value** may be
wrong, which is not a modelling choice but a liability: the difference
between the declared value and the value the authority works out is
itself dutiable.

The rule that runs through all of it: **every figure says which base it
is on**. A rate, an amount and a total are three different things, and
a report that mixes them produces a number nobody can check.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class MeasureKind(Enum):
    """How a measure cuts the quantity."""

    #: The measure applies to every unit from the origin.
    ALL = "all"

    #: The measure applies only to the units over a volume cap.
    OVER_CAP = "over_cap"

    #: The measure applies only to the units under a volume cap.
    UNDER_CAP = "under_cap"


class Basis(Enum):
    """What a rate is a rate on."""

    #: The rate is a percentage of the declared value.
    DECLARED_VALUE = "declared_value"

    #: The rate is a percentage of the value the authority worked out.
    AUTHORITY_VALUE = "authority_value"


class Status(Enum):
    """Where one measure stands."""

    #: The exposure is settled and understood.
    CLEAR = "clear"

    #: The deposit will not cover the final assessment.
    UNDER_DEPOSITED = "under_deposited"

    #: The final rate could go up and there is no cover.
    EXPOSURE = "exposure"

    #: The authority's value is far above the declared value.
    REPRICING = "repricing"

    #: The business cannot have done what the order says.
    UNKNOWN = "unknown"


class Severity(Enum):
    """How much the exposure matters."""

    #: Nothing at stake.
    NONE = "none"

    #: Worth knowing.
    LOW = "low"

    #: Worth watching.
    MEDIUM = "medium"

    #: Worth acting on.
    HIGH = "high"

    #: The business is about to be presented with a bill it has not
    #: budgeted for.
    CRITICAL = "critical"


@dataclass(frozen=True)
class Order:
    """One anti-dumping or countervailing order."""

    #: The order's reference.
    order_id: str

    #: What it is called, for the reader.
    description: str

    #: The country it applies to.
    origin_country: str = ""

    #: The tariff code it applies to.
    tariff_code: str = ""

    #: The cash deposit rate, as a percentage of the value.
    cash_deposit_rate: float = 0.0

    #: The rate the authority has assessed, as a percentage of the
    #: value. It is the rate the business will finally pay.
    final_rate: float = 0.0

    #: The rate that applies to the units **under** the volume cap.
    #: A capped measure charges the low rate up to the cap and the
    #: full rate on everything over it, so an order with a cap has
    #: two rates and a shipment that crosses the cap is charged at
    #: both.
    under_cap_rate: float = 0.0

    #: What the authority has worked out the goods are worth, per
    #: unit. It is zero when the authority has not said.
    authority_unit_value: float = 0.0

    #: The quantity in the period that can come in at the low rate.
    #: Zero when the order has no volume cap.
    cap_quantity: float = 0.0

    #: The day the order's period ends.
    period_end: date = date(2026, 12, 31)

    #: The day the order came into force.
    period_start: date = date(2026, 1, 1)

    def __post_init__(self) -> None:
        if not self.order_id:
            raise ValueError("an order needs an id")
        if self.cash_deposit_rate < 0:
            raise ValueError("a deposit rate cannot be negative")
        if self.final_rate < 0:
            raise ValueError("a final rate cannot be negative")
        if self.under_cap_rate < 0:
            raise ValueError("an under-cap rate cannot be negative")
        if self.cap_quantity > 0 and self.under_cap_rate > self.final_rate:
            # The units under the cap get the lower rate. An order
            # where they get the higher one is not a capped measure.
            raise ValueError(
                "the rate under the cap cannot be above the rate over it"
            )
        if self.authority_unit_value < 0:
            raise ValueError("an authority value cannot be negative")
        if self.cap_quantity < 0:
            raise ValueError("a cap cannot be negative")
        if self.period_end <= self.period_start:
            raise ValueError("an order period has to end after it starts")


@dataclass(frozen=True)
class Shipment:
    """One shipment against an order."""

    #: The order it is against.
    order: Order

    #: The units in it.
    quantity: float = 0.0

    #: What the business declared the units are worth, per unit.
    declared_unit_value: float = 0.0

    #: Money already put up against the duty on this shipment that the
    #: cash deposit does **not** cover.
    #:
    #: The cash deposit is collected automatically when the goods cross
    #: the border, so it is not repeated here. This field is for the
    #: other money: a deposit paid on an earlier shipment and trued up
    #: against this one, a voluntary payment, or an amount written off
    #: by the authority.
    #:
    #: A figure that repeats the cash deposit is counted twice, and the
    #: business is told it has paid more than it has.
    deposit_paid: float = 0.0

    #: The units that have already been used up of the order's cap.
    #: These come before this shipment.
    cap_used_before: float = 0.0

    #: The day the shipment is dated.
    shipped_on: date = date(2026, 6, 30)

    #: The business's own note, for the reader.
    note: str = ""

    def __post_init__(self) -> None:
        if self.quantity < 0:
            raise ValueError("a quantity cannot be negative")
        if self.declared_unit_value < 0:
            raise ValueError("a declared value cannot be negative")
        if self.deposit_paid < 0:
            raise ValueError("a deposit cannot be negative")
        if self.cap_used_before < 0:
            raise ValueError("a cap already used cannot be negative")


@dataclass(frozen=True)
class Policy:
    """The settings a business chooses."""

    #: The share of the authority's value over the declared value that
    #: counts as a repricing risk. At 1.10, a declared value 10% below
    #: the authority's is the threshold.
    repricing_threshold: float = 1.10

    #: The share of the final liability the cash deposit has to cover
    #: for the exposure to be worth acting on.
    cover_threshold: float = 0.80

    #: The share over which the authority's value is not credible, and
    #: the shipment has to be held back.
    credibility_threshold: float = 1.50

    #: The value of the goods in a shipment at or below which the
    #: authority will not investigate it.
    de_minimis_value: float = 0.0

    def __post_init__(self) -> None:
        if self.repricing_threshold <= 1.0:
            raise ValueError("a repricing threshold has to be above one")
        if not 0.0 < self.cover_threshold <= 1.0:
            raise ValueError("a cover threshold has to be between zero and one")
        if self.credibility_threshold <= 1.0:
            raise ValueError("a credibility threshold has to be above one")
        if self.de_minimis_value < 0:
            raise ValueError("a de minimis value cannot be negative")


@dataclass(frozen=True)
class Exposure:
    """What one shipment is exposed to."""

    #: The shipment it is about.
    shipment: Shipment

    #: Where it stands.
    status: Status = Status.UNKNOWN

    #: How much it matters.
    severity: Severity = Severity.NONE

    #: The declared value of the whole shipment.
    declared_value: float = 0.0

    #: The value the authority would work out.
    authority_value: float = 0.0

    #: The deposit the cash rate would collect.
    cash_deposit: float = 0.0

    #: The duty the final rate would come to.
    final_duty: float = 0.0

    #: What is owed on top of the deposit already paid.
    shortfall: float = 0.0

    #: The units that get the low rate.
    units_under_cap: float = 0.0

    #: The units that get the full rate.
    units_over_cap: float = 0.0

    #: The share of the final liability the deposit covers.
    cover: float = 0.0

    #: Everything already put up against the duty: the cash deposit
    #: collected on this shipment plus anything already paid.
    covered: float = 0.0

    #: The duty on the units under the cap, at the low rate.
    duty_under_cap: float = 0.0

    #: The duty on the units over the cap, at the full rate.
    duty_over_cap: float = 0.0

    #: The authority's value over the declared value.
    repricing_ratio: float = 1.0

    #: Why it is what it is, in a sentence.
    reason_text: str = ""

    #: What to do about it.
    action_text: str = ""

    @property
    def order(self) -> Order:
        """The order it is against."""
        return self.shipment.order

    @property
    def quantity(self) -> float:
        """The units in the shipment."""
        return self.shipment.quantity
