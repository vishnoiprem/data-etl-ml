"""Tariff classification exposure.

What is wrong with the tariff codes a business has been filing under,
and what a wrong code costs before the authority finds it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


def _words(text: str) -> set[str]:
    """The words in a description.

    Case, spacing and punctuation do not matter. The authority
    compares what was filed with what was declared, and a filing that
    says the same thing in a different order is the same filing.
    """
    cleaned = "".join(character if character.isalnum() else " " for character in text)
    return {word for word in cleaned.lower().split() if word}


def _same_goods(left: str, right: str) -> bool:
    """Whether two descriptions are about the same goods."""
    return _words(left) == _words(right)


class RiskKind(str, Enum):
    """A way a product's classification is exposed.

    These are the reasons a classification stops being defensible.
    """

    #: The product has changed since it was classified, so the code
    #: that described the old product no longer describes this one.
    PRODUCT_CHANGED = "product_changed"

    #: A ruling has said this product belongs in a different code.
    CONTRADICTED_BY_RULING = "contradicted_by_ruling"

    #: The classification has been in place longer than the ruling
    #: history it rests on, so a recent ruling may have moved it.
    STALE_CLASSIFICATION = "stale_classification"

    #: The product is used in several ways, and the code only covers
    #: one of them.
    MULTIPLE_USE = "multiple_use"

    #: The business has no ruling of its own on a product where the
    #: duty spread makes one worth getting.
    NO_BINDING_RULING = "no_binding_ruling"

    #: Duty was paid above what was owed, and the money only comes
    #: back if the business claims it.
    OVERPAID_DUTY = "overpaid_duty"

    #: The description filed does not match the one the
    #: classification was made against.
    DESCRIPTION_DRIFT = "description_drift"


class Severity(str, Enum):
    """How much a classification problem is worth worrying about."""

    #: Nothing is wrong.
    NONE = "none"

    #: Worth knowing, not worth the work.
    LOW = "low"

    #: Worth working towards.
    MEDIUM = "medium"

    #: A meaningful amount is at stake.
    HIGH = "high"

    #: A lot of duty is at stake.
    CRITICAL = "critical"


@dataclass(frozen=True, slots=True)
class Product:
    """A product the business imports, and the code it files under.

    The classification is the code the business is using, the
    description is the product description on the declaration, and
    `classified_description` is the description the classification was
    made against. Those two descriptions drift apart as the product
    changes, and the drift is what the authority looks at.
    """

    #: The business's own name for the product.
    name: str

    #: The tariff code the business files under.
    classification: str

    #: The product description on the declaration.
    description: str

    #: The description the classification was originally made against.
    classified_description: str

    #: When the classification was made.
    classified_on: date

    #: Whether the product has changed since it was classified.
    changed_since_classification: bool = False

    #: What the product is used for, when it has several uses.
    primary_use: str | None = None

    #: The other uses, when it has several.
    other_uses: tuple[str, ...] = ()

    #: Whether the business holds a binding ruling on this product.
    has_binding_ruling: bool = False


@dataclass(frozen=True, slots=True)
class Ruling:
    """A ruling from the authority on how something is classified.

    A ruling is either one the business holds, or one that has been
    issued to somebody else and is public. A public ruling that
    contradicts the business's own classification is the strongest
    signal there is, because it says the authority has already decided
    the matter.
    """

    #: The ruling's reference.
    reference: str

    #: The code the ruling says the product belongs in.
    classification: str

    #: The description the ruling was given against.
    description: str

    #: When the ruling was issued.
    issued_on: date

    #: Whether the business holds this ruling.
    held_by_business: bool = False

    #: The product the ruling is about. A ruling about a different
    #: product says nothing about this one, so the tool matches the
    #: ruling's subject against the product rather than taking the
    #: caller's word for it.
    subject: str = ""

    def concerns(self, product: Product) -> bool:
        """Whether this ruling is about the given product.

        The ruling's subject is matched against the product's
        classification description, which is what the ruling was
        given against. A ruling with no subject says nothing about
        anything, so it is about nothing.
        """
        return _same_goods(self.subject, product.classified_description)


@dataclass(frozen=True, slots=True)
class Classification:
    """One code, and what the duty on it is.

    The rate is what the code normally attracts, and `alternative_rate`
    is what the same goods attract under the code they probably
    belong in. The difference between the two is what a wrong
    classification costs, per unit of value.
    """

    #: The tariff code.
    code: str

    #: The normal rate, as a fraction of the value.
    rate: float

    #: The rate under the code the product probably belongs in.
    alternative_rate: float | None = None

    #: The code the product probably belongs in.
    alternative_code: str | None = None


@dataclass(frozen=True, slots=True)
class Policy:
    """The business's own assumptions.

    These are all facts about the business, not about the tariff, so
    the tool is told them rather than guessing them.
    """

    #: How long a classification is treated as settled, in days. Past
    #: this, the business is asked whether anything has moved.
    classification_horizon_days: int = 1095

    #: The duty spread per unit of value below which a ruling is not
    #: worth getting.
    ruling_worth_minimum_spread: float = 0.01

    #: The cost of getting a binding ruling.
    ruling_cost: float = 1_500.0

    #: The rate at which a classification that is challenged is
    #: actually found wrong.
    challenge_success_rate: float = 0.60

    #: The rate at which a business's own files are found wrong, for
    #: an audit that is not about this product.
    audit_detection_rate: float = 0.04

    #: The value thresholds that decide the severity.
    critical_value: float = 500_000.0
    high_value: float = 200_000.0
    medium_value: float = 50_000.0

    #: The date the report is as at.
    as_at: date | None = None

    def __post_init__(self) -> None:
        """Refuse assumptions that cannot be true."""
        if self.classification_horizon_days <= 0:
            raise ValueError("the classification horizon must be a positive number of days")
        for name in ("challenge_success_rate", "audit_detection_rate"):
            value = getattr(self, name)
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be between 0 and 1")
        if self.ruling_cost < 0.0:
            raise ValueError("the cost of a ruling cannot be negative")


@dataclass(frozen=True, slots=True)
class Risk:
    """One way a product's classification is exposed."""

    #: What is wrong.
    kind: RiskKind

    #: The product it is wrong about.
    product_name: str

    #: How much it is worth worrying about.
    severity: Severity

    #: Why it matters, in words.
    reason_text: str

    #: What to do about it.
    action_text: str


@dataclass(frozen=True, slots=True)
class ProductAssessment:
    """What the tool worked out about one product."""

    #: The product.
    product: Product

    #: Everything wrong with its classification.
    risks: tuple[Risk, ...] = ()

    #: The value of the goods imported under this product.
    annual_value: float = 0.0

    #: The duty paid on it at the classification the business uses.
    duty_paid: float = 0.0

    #: The duty that would have been paid on the right code.
    duty_at_correct_rate: float = 0.0

    #: The duty the business would owe if the authority found it
    #: wrong and backdated the correction.
    exposure: float = 0.0

    #: Whether the exposure is worth working on.
    worth_acting: bool = False

    #: Whether a binding ruling is worth getting.
    ruling_worth_getting: bool = False

    #: What a ruling would cost to get.
    ruling_cost: float = 0.0

    #: What the ruling saves against the exposure, if the challenge
    #: succeeds.
    ruling_saving: float = 0.0


@dataclass(frozen=True, slots=True)
class Book:
    """Everything the tool was given to work on."""

    #: The products.
    products: tuple[Product, ...] = field(default_factory=tuple)

    #: The classifications, by code.
    classifications: tuple[Classification, ...] = field(default_factory=tuple)

    #: The rulings the tool knows about.
    rulings: tuple[Ruling, ...] = field(default_factory=tuple)

    #: The value imported per product, by product name.
    value_by_product: dict[str, float] = field(default_factory=dict)

    #: The policy.
    policy: Policy = field(default_factory=Policy)
