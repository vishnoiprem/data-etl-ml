"""The inputs, and the policy, for a customs valuation exposure.

A customs authority decides what an import is worth, and it does not
have to take the importer's word for it. Where the seller and the buyer
are related, the authority is entitled to test the price, and where it
finds the price is not the price an unrelated buyer would have paid, it
revalues the goods.

That revaluation is not a dispute about the past. It changes the base
on which **every duty on the shipment is charged** -- the anti-dumping
duty, the countervailing duty, the ordinary customs duty -- and the
difference is owed on top of what has already been paid.

There are five separate numbers here, and they are easy to confuse:

- the **declared price**, which is what the business paid;
- the **adjustments**, which the authority adds to a price to arrive at
  a customs value: assists, royalties, packing, selling commissions;
- the **fair value**, which is what the goods would have fetched from
  an unrelated buyer, and which the authority substitutes when it will
  not accept the declared price;
- the **reconstructed value**, which is the fair value worked backwards
  from the price the business charges its own customers, for the case
  where there was no sale to value in the first place; and
- the **customs value**, which is the one the duty is charged on.

The rule that runs through all of it: **every figure says which of
these it is.** A report that shows "the value" without saying which
value produces a number nobody can check against a customs bill.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class Status(Enum):
    """Where one shipment stands."""

    #: The declared price is accepted as the customs value.
    CLEAR = "clear"

    #: The valuation is accepted but the duty has not been paid.
    UNDER_PAID = "under_paid"

    #: The authority has revalued the goods and the duty is larger.
    REVALUED = "revalued"

    #: The relationship between buyer and seller has not been tested.
    UNSUPPORTED = "unsupported"

    #: There was no sale to value, so the value has to be rebuilt.
    RECONSTRUCTED = "reconstructed"

    #: Not enough is known to say.
    UNKNOWN = "unknown"


class Severity(Enum):
    """How much it matters."""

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


class Method(Enum):
    """The ways a customs value can be arrived at.

    They are tried in order. The first one that works is the one used,
    and the order is not a matter of preference: the authority has to
    work down the list, and a business that jumps to a later method
    has usually jumped past a higher one that would have served it
    better.
    """

    #: The price actually paid or payable, for goods sold for export.
    TRANSACTION_VALUE = "transaction_value"

    #: The price of identical goods sold to unrelated buyers.
    IDENTICAL = "identical"

    #: The price of similar goods sold to unrelated buyers.
    SIMILAR = "similar"

    #: The price the buyer charges, worked backwards through margins.
    DEDUCTIVE = "deductive"

    #: The price built up from the cost of the goods and a profit.
    COMPUTED = "computed"

    #: The way out when nothing else works.
    FALLBACK = "fallback"


#: The order the methods are tried in.
METHOD_ORDER: tuple[Method, ...] = (
    Method.TRANSACTION_VALUE,
    Method.IDENTICAL,
    Method.SIMILAR,
    Method.DEDUCTIVE,
    Method.COMPUTED,
    Method.FALLBACK,
)


@dataclass(frozen=True)
class Adjustments:
    """What the authority adds to a price to reach a customs value.

    These are additions, so they raise the customs value and the duty
    with it. A business that has been absorbing a royalty in its own
    margin has been under-declaring without knowing it.
    """

    #: What the seller paid for the goods and the buyer is treated as
    #: having paid too: assists with tooling, engineering, artwork.
    assists: float = 0.0

    #: Royalties and licence fees the buyer has to pay to use the
    #: goods.
    royalties: float = 0.0

    #: The cost of packing the goods for the journey.
    packing: float = 0.0

    #: Selling commissions paid by the buyer to a third party.
    selling_commissions: float = 0.0

    #: Selling commissions paid by the buyer to a third party.
    assistances: float = 0.0

    def total(self) -> float:
        """Everything added to the price."""
        return (
            self.assists
            + self.royalties
            + self.packing
            + self.selling_commissions
            + self.assistances
        )

    def __post_init__(self) -> None:
        for name in (
            "assists",
            "royalties",
            "packing",
            "selling_commissions",
            "assistances",
        ):
            if getattr(self, name) < 0:
                raise ValueError(f"{name.replace('_', ' ')} cannot be negative")


@dataclass(frozen=True)
class Valuation:
    """One shipment's valuation, and what the authority might do to it.

    The declared price is what the business paid. The adjustments are
    what the authority adds. The fair value is what it substitutes if
    it will not accept the declared price. The duty rate is the rate
    the customs value will be charged at, which is a percentage of the
    customs value and nothing else.
    """

    #: The reference for this shipment.
    valuation_id: str

    #: What it is, for the reader.
    description: str = ""

    #: The country the goods come from.
    origin_country: str = ""

    #: The tariff code, for the reader.
    tariff_code: str = ""

    #: Whether the buyer and the seller are related. Where they are,
    #: the price is not taken on trust.
    related_party: bool = False

    #: The unit price on the invoice.
    declared_unit_price: float = 0.0

    #: The units in the shipment.
    quantity: float = 0.0

    #: What the authority adds to the price.
    adjustments: Adjustments = field(default_factory=Adjustments)

    #: What an unrelated buyer would have paid, per unit. Zero when the
    #: business does not know.
    fair_unit_value: float = 0.0

    #: The duty rate, as a percentage of the customs value.
    duty_rate: float = 0.0

    #: What the business charges its own customers for the goods, per
    #: unit. Used to work the fair value backwards.
    resale_unit_price: float = 0.0

    #: The business's gross margin on the resale, as a percentage of
    #: the resale price. Used to work the fair value backwards.
    resale_margin: float = 0.0

    #: The duty already paid on this shipment, collected at the border.
    duty_paid: float = 0.0

    #: The day the shipment is dated.
    shipped_on: date = date(2026, 6, 30)

    #: The business's own note, for the reader.
    note: str = ""

    def __post_init__(self) -> None:
        if not self.valuation_id:
            raise ValueError("a valuation needs an id")
        if self.declared_unit_price < 0:
            raise ValueError("a declared price cannot be negative")
        if self.quantity < 0:
            raise ValueError("a quantity cannot be negative")
        if self.fair_unit_value < 0:
            raise ValueError("a fair value cannot be negative")
        if self.duty_rate < 0:
            raise ValueError("a duty rate cannot be negative")
        if self.resale_unit_price < 0:
            raise ValueError("a resale price cannot be negative")
        if not 0.0 <= self.resale_margin <= 1.0:
            raise ValueError("a resale margin has to be between zero and one")
        if self.duty_paid < 0:
            raise ValueError("a duty paid cannot be negative")

    @property
    def declared_value(self) -> float:
        """What the business paid, on the invoice."""
        return self.declared_unit_price * self.quantity

    @property
    def adjustment_total(self) -> float:
        """What the authority adds to the price, over the whole shipment."""
        return self.adjustments.total() * self.quantity


@dataclass(frozen=True)
class Policy:
    """The settings a business chooses."""

    #: How far the fair value may sit above the declared price before
    #: the revaluation is treated as a certain cost rather than a
    #: possibility.
    revaluation_threshold: float = 1.05

    #: How far the fair value may sit above the declared price before
    #: the price cannot be used at all and the shipment has to be held
    #: back.
    credibility_threshold: float = 1.25

    #: The share of the liability the duty already paid has to reach
    #: before the exposure is worth acting on.
    cover_threshold: float = 0.50

    #: Whether the authority is assumed to test a related-party price.
    #: A business that has never been asked should not be told it has
    #: a problem, and one that is asked every time should not be told
    #: it does not.
    related_party_scrutiny: bool = True

    def __post_init__(self) -> None:
        if self.revaluation_threshold <= 1.0:
            raise ValueError("a revaluation threshold has to be above one")
        if self.credibility_threshold <= self.revaluation_threshold:
            raise ValueError(
                "the credibility threshold has to be above the revaluation threshold"
            )
        if not 0.0 <= self.cover_threshold <= 1.0:
            raise ValueError("a cover threshold has to be between zero and one")


@dataclass(frozen=True)
class Exposure:
    """What one shipment is exposed to."""

    #: The shipment it is about.
    valuation: Valuation

    #: Where it stands.
    status: Status = Status.UNKNOWN

    #: How much it matters.
    severity: Severity = Severity.NONE

    #: Which method the authority would use.
    method: Method = Method.TRANSACTION_VALUE

    #: The price on the invoice, for the whole shipment.
    declared_value: float = 0.0

    #: What the authority adds to the price.
    adjustments: float = 0.0

    #: The customs value: the declared price plus the adjustments.
    customs_value: float = 0.0

    #: The value the authority would substitute if it will not accept
    #: the declared price.
    fair_value: float = 0.0

    #: The duty on the customs value.
    duty_at_declared: float = 0.0

    #: The duty on the authority's value.
    duty_at_fair: float = 0.0

    #: What is owed on top of the duty already paid.
    shortfall: float = 0.0

    #: The share of the liability the duty paid covers.
    cover: float = 0.0

    #: The authority's value over the declared one.
    revaluation_ratio: float = 1.0

    #: Why it is what it is, in a sentence.
    reason_text: str = ""

    #: What to do about it.
    action_text: str = ""

    @property
    def quantity(self) -> float:
        """The units in the shipment."""
        return self.valuation.quantity
