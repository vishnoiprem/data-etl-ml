"""The inputs and the policy: what the business has to tell the tool.

Everything in this module is a *fact about a shipment*. The judgements
live in `engine.py`; the reading lives in `report.py`.

The subject is a distinction that buyers routinely blur: the **price
of the goods** and the **landed cost** of the goods. Between them sit
freight, duty, insurance, and handling -- and each of those is either
a real cost the business bears, or a number that is claimed to be a
cost and is not.

The vocabulary:

- the **goods value** is what the goods themselves cost;
- the **landed cost** is everything it takes to get them there and
  make them sellable;
- **duty** is a tax on the value of the goods, and the rate depends
  on where they came from and what they are;
- and a **landed quote** is what somebody said the total would be. It
  is a claim, and it is checked here against the arithmetic.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class CostKind(str, Enum):
    """What kind of cost an element is."""

    GOODS = "goods"
    """The goods themselves. This is the base the other costs sit on."""

    FREIGHT = "freight"
    """Getting the goods there. Sometimes fixed per shipment, sometimes
    per unit, and sometimes not charged at all."""

    DUTY = "duty"
    """A tax on the value of the goods, charged at a rate that depends
    on the origin and the classification."""

    INSURANCE = "insurance"
    """Cover on the goods in transit."""

    HANDLING = "handling"
    """Ports, terminals, customs agents, and the cost of getting the
    goods off the ship and into the warehouse."""


class Verdict(str, Enum):
    """What to do about a shipment."""

    ACCEPT = "accept"
    """The quoted landed cost adds up and is worth paying."""

    CHALLENGE = "challenge"
    """The quoted landed cost does not add up. The business is being
    asked to pay more than the parts are worth."""

    CHALLENGE_SMALL = "challenge_small"
    """The quoted landed cost does not add up, but the difference is
    too small to be worth the argument."""

    UNDERQUOTED = "underquoted"
    """The quoted landed cost is *below* the parts, by enough to matter.
    There is no money to get back, but a quote that does not add up is
    a quote the business should not rely on -- something is missing
    from it, or it is wrong."""

    UNDERQUOTED_SMALL = "underquoted_small"
    """The quoted landed cost is below the parts, but by too little to
    be worth a second look."""

    REVIEW = "review"
    """The quote adds up, but something about it is worth a second
    look -- a freight rate that is out of step with the rest of the
    book."""

    NONE = "none"
    """There is nothing to judge."""


@dataclass(frozen=True)
class Tariff:
    """The duty rules for one origin and one classification.

    A tariff is a rate and the things the rate applies to. Duty is
    charged on the **goods value**, never on the freight or the
    insurance, and a tool that charges it on the landed cost is
    charging duty on duty.
    """

    #: Where the goods came from, for the reader.
    origin: str

    #: What the goods are, for the reader.
    classification: str

    #: The duty rate, as a share of the goods value.
    rate: float

    #: The threshold below which no duty is charged, in the currency
    #: of the shipment. Some countries de minimis.
    de_minimis: float = 0.0

    def __post_init__(self) -> None:
        if not 0.0 <= self.rate <= 1.0:
            raise ValueError("a duty rate must be between 0 and 1")
        if self.de_minimis < 0:
            raise ValueError("a de minimis cannot be negative")


@dataclass(frozen=True)
class Shipment:
    """One shipment of goods, and what was quoted for it.

    Every element of the landed cost is here: what the goods cost, and
    what each of the additional charges is. The quoted total is what
    somebody said it would be, and it is checked against the sum of
    the parts.
    """

    #: A reference, for the reader.
    reference: str

    #: What the goods are.
    description: str

    #: The quantity being shipped.
    quantity: int

    #: The value of the goods, before anything is added to them.
    goods_value: float

    #: The freight charge for the shipment.
    freight: float = 0.0

    #: The insurance charge for the shipment.
    insurance: float = 0.0

    #: The handling charge for the shipment.
    handling: float = 0.0

    #: What somebody quoted as the landed cost. The claim being
    #: checked.
    quoted_landed_cost: float | None = None

    #: The duty rule that applies, if any.
    tariff: Tariff | None = None

    #: The exchange rate applied to the goods value, if the goods were
    #: bought in another currency. One means no conversion.
    exchange_rate: float = 1.0

    def __post_init__(self) -> None:
        if self.quantity <= 0:
            raise ValueError("a shipped quantity must be positive")
        if self.goods_value < 0:
            raise ValueError("a goods value cannot be negative")
        for name in ("freight", "insurance", "handling"):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} cannot be negative")
        if self.exchange_rate <= 0:
            raise ValueError("an exchange rate must be positive")


@dataclass(frozen=True)
class Policy:
    """What the business has told the tool.

    These are facts about the business that cannot be derived from a
    tariff schedule.
    """

    #: The money by which a challenge must be worth before it is
    #: worth making.
    material_amount: float = 100.0

    #: The share of a challenge the business expects to win. Freight
    #: quotes are negotiated and duties are not, and a tool that
    #: assumes the whole of a challenge is recoverable overstates.
    recovery_rate: float = 0.70

    #: The largest gap between a shipment's freight rate and the
    #: rate used elsewhere in the book, as a share, before the rate
    #: is worth a second look.
    rate_tolerance: float = 0.15

    def __post_init__(self) -> None:
        if self.material_amount < 0:
            raise ValueError("a material amount cannot be negative")
        if not 0.0 <= self.recovery_rate <= 1.0:
            raise ValueError("a recovery rate must be between 0 and 1")
        if not 0.0 <= self.rate_tolerance <= 1.0:
            raise ValueError("a rate tolerance must be between 0 and 1")


@dataclass(frozen=True)
class ShipmentVerdict:
    """What the tool worked out about one shipment."""

    shipment: Shipment
    policy: Policy

    #: The goods value in the currency of the shipment.
    goods_value: float

    #: The duty charged, computed from the tariff.
    duty: float

    #: Every element of the landed cost, in the order it is added.
    elements: tuple[tuple[CostKind, float], ...]

    #: The landed cost the parts add up to.
    computed_landed_cost: float

    #: What was quoted, or None when nothing was quoted.
    quoted_landed_cost: float | None

    #: The difference between the quote and the computed cost.
    #: Positive means the business is being asked for more than the
    #: parts are worth.
    gap: float | None

    #: The money the business expects to get back if it challenges.
    recoverable: float

    #: The plain-language reason for the verdict.
    reason_text: str

    #: The freight rate for this shipment, as a share of its goods
    #: value. It is None when the shipment has no freight, because a
    #: rate with nothing to divide by is not a rate.
    freight_rate: float | None = None

    #: The freight rate the rest of the book used. It is None when
    #: there is no other shipment to compare against.
    book_freight_rate: float | None = None

    #: Whether this shipment's freight rate is out of step with the
    #: book's. A shipment whose quote adds up perfectly can still be
    #: worth a second look, because a freight rate nobody else is
    #: paying is a freight rate worth asking about.
    rate_out_of_step: bool = False

    @property
    def verdict(self) -> Verdict:
        """What to do about this shipment.

        A challenge the business will not bother to make is not a
        challenge. The material amount is what the business says a
        difference has to be worth before it is worth the argument,
        and one below it is reported but not escalated.

        A quote **below** the parts is not the business's favour. It
        is a quote that does not add up, in the other direction, and
        the money is not there to get back -- so it is reported as
        underquoted rather than accepted.
        """
        if self.quoted_landed_cost is None:
            return Verdict.NONE
        if self.gap is not None and self.gap > 0:
            if self.recoverable >= self.policy.material_amount:
                return Verdict.CHALLENGE
            return Verdict.CHALLENGE_SMALL
        if self.gap is not None and self.gap < 0:
            if abs(self.gap) >= self.policy.material_amount:
                return Verdict.UNDERQUOTED
            return Verdict.UNDERQUOTED_SMALL
        if self.rate_out_of_step:
            return Verdict.REVIEW
        return Verdict.ACCEPT
