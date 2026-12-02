"""The inputs: what the business knows about a shipment and where it
came from.

A preferential origin claim is a claim that the goods qualify for the
lower duty rate a trade agreement offers. Getting it right needs three
things, and they are three different things:

- the **rule** that the agreement applies to this particular product,
  which is usually a rule about how much of the value has to come from
  the goods' own country;
- the **facts** about this shipment: how much of the value was added
  in that country, and where the inputs came from; and
- the **evidence** that supports the claim, which is a different thing
  again from the facts.

A business can have the facts and not the evidence, or the evidence and
not the facts. Either way the claim is not safe, and the difference
between the two is what the business has to go and do about it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class RuleKind(Enum):
    """How an agreement decides that goods qualify.

    The kind of rule decides what has to be true of the shipment, and
    therefore what has to be checked.
    """

    #: Wholly obtained: the goods are the product of the country.
    WHOLLY_OBTAINED = "wholly_obtained"

    #: A minimum share of the value has to come from the country.
    VALUE_TOLERANCE = "value_tolerance"

    #: A change of tariff heading has to have happened.
    TARIFF_CHANGE = "tariff_change"

    #: The production has to have happened in the country.
    DIRECT_TRANSPORT = "direct_transport"


class Status(Enum):
    """Where a claim stands."""

    #: The rule is met on the facts, the evidence is on file, and
    #: nothing is outstanding.
    QUALIFIED = "qualified"

    #: The rule is met on the facts but the evidence is not on file.
    EVIDENCE_MISSING = "evidence_missing"

    #: The rule is not met on the facts.
    NOT_MET = "not_met"

    #: The rule is met on the facts, but something about the shipment
    #: puts the claim at risk -- the goods did not come straight
    #: through, or the claim was made after the agreement had gone.
    AT_RISK = "at_risk"

    #: Not enough is known to say.
    UNKNOWN = "unknown"


class Severity(Enum):
    """How much it matters."""

    #: The business is about to be presented with a bill it has not
    #: budgeted for.
    CRITICAL = "critical"

    #: The exposure has to be set aside.
    HIGH = "high"

    #: Worth watching.
    MEDIUM = "medium"

    #: Worth knowing, not worth acting on.
    LOW = "low"

    #: Nothing here is wrong.
    NONE = "none"


#: The severities in the order they are worked down the list.
SEVERITY_ORDER: dict[Severity, int] = {
    Severity.CRITICAL: 0,
    Severity.HIGH: 1,
    Severity.MEDIUM: 2,
    Severity.LOW: 3,
    Severity.NONE: 4,
}


@dataclass(frozen=True)
class Rule:
    """The rule an agreement applies to one product.

    The rule is a fact about the agreement, not about the shipment.
    """

    #: The rule's identifier.
    rule_id: str = ""

    #: What the rule is called.
    description: str = ""

    #: The kind of rule it is.
    kind: RuleKind = RuleKind.WHOLLY_OBTAINED

    #: The share of the value that has to come from the goods' own
    #: country. Only used by a value tolerance rule.
    domestic_value_share: float = 1.0

    #: The tariff heading the goods have to move to. Only used by a
    #: tariff change rule.
    required_tariff_code: str = ""

    #: The date the rule stops applying.
    expires_on: date | None = None

    def __post_init__(self) -> None:
        if not 0.0 <= self.domestic_value_share <= 1.0:
            raise ValueError("a domestic value share has to be between zero and one")
        if self.kind is RuleKind.TARIFF_CHANGE and not self.required_tariff_code:
            raise ValueError("a tariff change rule needs the heading it changes to")


@dataclass(frozen=True)
class Agreement:
    """A trade agreement, and the preference it offers.

    The preferential rate and the ordinary rate are two different
    numbers. The whole value of a claim is the difference between
    them, and that difference is what the business loses when the
    claim fails.
    """

    #: The agreement's identifier.
    agreement_id: str = ""

    #: What it is called.
    description: str = ""

    #: The duty rate without the preference.
    standard_rate: float = 0.0

    #: The duty rate with the preference.
    preferential_rate: float = 0.0

    #: The date the preference stops being available.
    expires_on: date | None = None

    #: The rules, by product.
    rules: tuple[Rule, ...] = ()

    def rule_for(self, tariff_code: str) -> Rule | None:
        """The rule that applies to this product, if there is one."""
        for rule in self.rules:
            if rule.required_tariff_code == tariff_code:
                return rule
        return None

    def __post_init__(self) -> None:
        if not 0.0 <= self.preferential_rate <= 1.0:
            raise ValueError("a preferential rate has to be between zero and one")
        if not 0.0 <= self.standard_rate <= 1.0:
            raise ValueError("a standard rate has to be between zero and one")
        if self.preferential_rate > self.standard_rate:
            raise ValueError(
                "a preferential rate cannot be above the standard rate -- the"
                " preference has to be worth something"
            )


@dataclass(frozen=True)
class Shipment:
    """One shipment, and the claim made on it."""

    #: The shipment's identifier.
    shipment_id: str = ""

    #: What the goods are.
    description: str = ""

    #: The product's tariff heading.
    tariff_code: str = ""

    #: The country the goods are claimed to originate in.
    claimed_origin: str = ""

    #: The country the goods were shipped from. Where the goods were
    #: shipped from is not always where they came from.
    shipped_from: str = ""

    #: The value of the goods.
    value: float = 0.0

    #: The duty paid on the shipment.
    duty_paid: float = 0.0

    #: The share of the value that was added in the claimed country.
    domestic_value_share: float = 1.0

    #: The tariff heading the goods had before they were made. Only
    #: used by a tariff change rule.
    origin_tariff_code: str = ""

    #: Whether the evidence supporting the claim is on file.
    evidence_on_file: bool = False

    #: Whether a preferential origin claim was actually made on this
    #: shipment.
    #:
    #: This is a fact about the shipment, not about the agreement. A
    #: shipment that was declared at the standard rate has nothing at
    #: stake, whatever rate the agreement would have offered. The
    #: difference between the two rates on such a shipment is an
    #: opportunity, not an exposure, and a report that calls it an
    #: exposure tells the business it has a problem it does not have.
    claim_made: bool = True

    #: The agreement the claim is made under.
    agreement: Agreement | None = None

    #: The date the claim was made.
    claimed_on: date | None = None

    #: Anything the business wants said about this shipment.
    note: str = ""

    def __post_init__(self) -> None:
        if self.value < 0:
            raise ValueError("a value cannot be negative")
        if self.duty_paid < 0:
            raise ValueError("duty paid cannot be negative")
        if not 0.0 <= self.domestic_value_share <= 1.0:
            raise ValueError("a domestic value share has to be between zero and one")

    @property
    def rule(self) -> Rule | None:
        """The rule that applies to this shipment, if there is one."""
        if self.agreement is None:
            return None
        return self.agreement.rule_for(self.tariff_code)


@dataclass(frozen=True)
class Policy:
    """How the business wants this judged."""

    #: The share of the value that has to come from the goods' own
    #: country for a value tolerance rule to be met. This is the
    #: business's own tolerance, and it can be tighter or looser than
    #: the rule's. The stricter of the two is what is applied: the
    #: business may hold itself to a higher standard than the
    #: agreement, but it may not claim a preference the agreement does
    #: not give.
    domestic_value_tolerance: float = 0.40

    #: The value of the goods below which no duty is collected at all.
    #:
    #: Below the de minimis there is no duty to pay and no preference
    #: to claim, whatever the agreement would have offered. This is a
    #: rule about the existence of the duty, not about how serious the
    #: exposure is.
    de_minimis_value: float = 0.0

    #: Whether the direct transport rule is applied.
    direct_transport_required: bool = True

    #: How much of the preference has to be at stake before a shipment
    #: is worth acting on.
    value_threshold: float = 0.0

    def __post_init__(self) -> None:
        if not 0.0 <= self.domestic_value_tolerance <= 1.0:
            raise ValueError("a tolerance has to be between zero and one")
        if self.de_minimis_value < 0:
            raise ValueError("a de minimis value cannot be negative")
        if self.value_threshold < 0:
            raise ValueError("a value threshold cannot be negative")


@dataclass(frozen=True)
class Exposure:
    """What one shipment is exposed to."""

    #: The shipment.
    shipment: Shipment = field(default_factory=Shipment)

    #: Where the claim stands.
    status: Status = Status.UNKNOWN

    #: How much it matters.
    severity: Severity = Severity.NONE

    #: The duty that was paid, at the preferential rate.
    duty_at_preferential: float = 0.0

    #: The duty that would have been paid without the preference.
    duty_at_standard: float = 0.0

    #: What the preference was worth on this shipment.
    #:
    #: This is the difference between the two rates, and it is only
    #: worth anything if a preference was actually claimed under a rule.
    #: On a shipment where nothing was claimed, or where no rule
    #: exists, there is no preference to be worth anything, and the
    #: figure is zero.
    duty_saved: float = 0.0

    #: What is at stake if the claim fails.
    duty_at_risk: float = 0.0

    #: Why it is what it is, in a sentence.
    reason_text: str = ""

    #: What to do about it.
    action_text: str = ""
