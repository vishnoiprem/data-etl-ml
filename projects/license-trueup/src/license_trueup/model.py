"""The inputs and the rules of a licence true-up.

A true-up is the moment the bill catches up with reality. The customer
bought a number of seats on a term; a period later they are using a
different number, and somebody has to work out what the difference is
worth and who has to be asked for it.

This module holds what the contract says and what the telemetry says.
It holds no opinions about what the difference is worth -- that is the
engine's job.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum

#: Money is rounded to the cent.
CENT = Decimal("0.01")


class BillingBasis(str, Enum):
    """What the seat price is per."""

    PER_SEAT = "per-seat"
    FLAT = "flat"
    #: A flat price for a band of seats, with the next band costing
    #: more per seat.
    BANDED = "banded"


class TrueUpKind(str, Enum):
    """How the true-up is settled."""

    #: The customer pays the difference for the seats they used.
    INVOICE = "invoice"
    #: The seats are added to the next term's commitment.
    RENEW = "renew"
    #: The seats are given for nothing and the customer keeps them.
    ABSORB = "absorb"


class UsageSource(str, Enum):
    """How confident the number of active seats is."""

    #: A count of signed-in users over the period.
    LOGIN = "login"
    #: A count of distinct users who did something billable.
    ACTIVITY = "activity"
    #: A count taken from the customer's own system.
    CUSTOMER_REPORTED = "customer-reported"
    #: An estimate from a model, with a confidence.
    ESTIMATED = "estimated"


@dataclass(frozen=True)
class PriceBand:
    """One band of a banded licence.

    Attributes:
        upto: The top of the band, in seats. The band runs from the
            bottom of the previous band to here.
        price_per_seat: What a seat in this band costs.
    """

    upto: int
    price_per_seat: Decimal

    def __post_init__(self) -> None:
        if self.upto <= 0:
            raise ValueError("upto must be positive")
        if self.price_per_seat < 0:
            raise ValueError("price_per_seat cannot be negative")


@dataclass(frozen=True)
class Commitment:
    """What the customer committed to for the term.

    Attributes:
        seats: The committed number of seats.
        price_per_seat: What a committed seat costs, for a term price.
        term_months: How long the term is.
        term_value: The whole value of the term.
        minimum_spend: A floor on what the customer pays whatever
            they use.
        committed_from: The day the term started.
        true_up_window_days: How long after the term the true-up can
            be invoiced.
        grace_seats: Seats above the commitment that are not
            charged, as a hedge against the count being wrong.
    """

    seats: int = 0
    price_per_seat: Decimal = Decimal("0")
    term_months: int = 12
    term_value: Decimal = Decimal("0")
    minimum_spend: Decimal = Decimal("0")
    committed_from: str = ""
    true_up_window_days: int = 30
    grace_seats: int = 0

    def __post_init__(self) -> None:
        if self.seats < 0:
            raise ValueError("seats cannot be negative")
        if self.price_per_seat < 0:
            raise ValueError("price_per_seat cannot be negative")
        if self.term_months <= 0:
            raise ValueError("term_months must be positive")
        if self.term_value < 0:
            raise ValueError("term_value cannot be negative")
        if self.minimum_spend < 0:
            raise ValueError("minimum_spend cannot be negative")
        if self.true_up_window_days < 0:
            raise ValueError("true_up_window_days cannot be negative")
        if self.grace_seats < 0:
            raise ValueError("grace_seats cannot be negative")


@dataclass(frozen=True)
class Usage:
    """What the customer actually used.

    Attributes:
        period_end: The last day of the period.
        active_seats: The number of seats actually in use.
        peak_seats: The highest concurrent seat count.
        source: How the count was arrived at.
        confidence: How much the count can be trusted, from 0 to 1.
        reported_seats: The count the customer says they used, when
            there is one.
    """

    period_end: str
    active_seats: int
    peak_seats: int = 0
    source: UsageSource = UsageSource.ACTIVITY
    confidence: Decimal = Decimal("1")
    reported_seats: int | None = None

    def __post_init__(self) -> None:
        if self.active_seats < 0:
            raise ValueError("active_seats cannot be negative")
        if self.peak_seats < 0:
            raise ValueError("peak_seats cannot be negative")
        if not 0 <= self.confidence <= 1:
            raise ValueError("confidence must be between 0 and 1")
        if self.reported_seats is not None and self.reported_seats < 0:
            raise ValueError("reported_seats cannot be negative")


@dataclass(frozen=True)
class Account:
    """One customer account.

    Attributes:
        account_id: A stable identifier.
        name: Who the customer is.
        segment: What kind of customer it is.
        billing_basis: What the seat price is per.
        price_bands: The bands, for a banded licence.
        commitment: What they committed to.
        auto_renew: Whether the commitment renews.
        churn_probability: The chance the customer leaves at the end of
            the term.
    """

    account_id: str
    name: str
    segment: str = ""
    billing_basis: BillingBasis = BillingBasis.PER_SEAT
    price_bands: tuple[PriceBand, ...] = ()
    commitment: Commitment = field(default_factory=Commitment)
    auto_renew: bool = True
    churn_probability: Decimal = Decimal("0")

    def __post_init__(self) -> None:
        if not self.account_id.strip():
            raise ValueError("account_id cannot be empty")
        if not self.name.strip():
            raise ValueError("name cannot be empty")
        if not 0 <= self.churn_probability <= 1:
            raise ValueError("churn_probability must be between 0 and 1")
        thresholds = [band.upto for band in self.price_bands]
        if thresholds != sorted(thresholds):
            raise ValueError("price bands must be in ascending order")


@dataclass(frozen=True)
class Policy:
    """The business's rules on true-ups.

    These are the *business's* rules and not the customer's. The
    seller decides what they will absorb and what they will chase.

    Attributes:
        true_up_kind: How a true-up is settled by default.
        overage_multiplier: What an overage seat costs, as a multiple
            of the committed seat price. A multiplier of 1.5 means
            half again as much. This is the **total**, not an
            addition: adding it would make every overage seat cost
            two and a half times the committed price.
        discount_multiplier: What the churned revenue is worth, as a
            multiple of the annual contract value. The discount is
            what the business expects to lose by keeping a customer
            who is overcharged, so it is compared against the
            overage before the overage is chased.
        minimum_churn_worth: The overage at which it is worth having
            the conversation at all.
        max_overage_share: The most of the contract value the
            overage may be, past which the customer is more likely to
            leave than the overage is worth.
        dispute_threshold: The overage above which the business wants
            a person rather than a letter.
        max_confidence: The confidence below which the count is not
            good enough to bill on.
    """

    true_up_kind: TrueUpKind = TrueUpKind.INVOICE
    overage_multiplier: Decimal = Decimal("1.5")
    discount_multiplier: Decimal = Decimal("1")
    minimum_churn_worth: Decimal = Decimal("500")
    max_overage_share: Decimal = Decimal("0.25")
    dispute_threshold: Decimal = Decimal("20000")
    max_confidence: Decimal = Decimal("0.9")

    def __post_init__(self) -> None:
        if self.overage_multiplier < 1:
            raise ValueError("overage_multiplier must be at least 1")
        if self.discount_multiplier < 0:
            raise ValueError("discount_multiplier cannot be negative")
        if self.minimum_churn_worth < 0:
            raise ValueError("minimum_churn_worth cannot be negative")
        if not 0 <= self.max_overage_share <= 1:
            raise ValueError("max_overage_share must be between 0 and 1")
        if self.dispute_threshold < 0:
            raise ValueError("dispute_threshold cannot be negative")
        if not 0 <= self.max_confidence <= 1:
            raise ValueError("max_confidence must be between 0 and 1")
