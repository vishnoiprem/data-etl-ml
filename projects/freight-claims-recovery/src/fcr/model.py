"""What the reader tells the tool.

A loss in transit has two routes to the money. The carrier is liable for
the goods it carries, under whichever convention governs the carriage
contract. The insurer may cover the loss under a cargo insurance policy.
Both claims can be made, but the two together cannot exceed the loss:
insurance is indemnity, not profit.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class Regime(str, Enum):
    """The convention that governs the carriage contract.

    Each regime caps the carrier's liability differently and sets its own
    time bar for claiming. Treating them as interchangeable is how a tool
    promises money the carrier will never pay.
    """

    HAGUE_VISBY = "hague_visorby"
    CMA = "cma"
    COGSA = "cogsa"
    CMR = "cmr"
    ENGLISH_LAW = "english_law"


class LossType(str, Enum):
    """What kind of loss it is.

    The kind decides the time bar. Damage must be claimed in days; a
    wrong delivery can be claimed on for a year.
    """

    APPARENT_DAMAGE = "apparent_damage"
    CONCEALED_DAMAGE = "concealed_damage"
    SHORT_DELIVERY = "short_delivery"
    DELAY = "delay"
    LOSS = "loss"
    CONTAMINATION = "contamination"
    TEMPERATURE = "temperature"


class Fault(str, Enum):
    """Whose fault the loss was.

    Under the sea conventions and CMR, the shipper's own fault reduces the
    carrier's liability. Under CMR the carrier's fault with a maritime
    peril reduces it too, by half.
    """

    NONE = "none"
    SHIPPER = "shipper"
    CARRIER = "carrier"
    CARRIER_WITH_PERIL = "carrier_with_peril"


class Evidence(str, Enum):
    """How well the claim is supported."""

    NONE = "none"
    WEAK = "weak"
    STRONG = "strong"


class CarrierRoute(str, Enum):
    """How the carrier's liability is settled."""

    #: The carrier pays up to the convention's cap.
    CONVENTION = "convention"

    #: The carrier pays the full value. The carrier has agreed to waive
    #: its limitation, which happens more often than anyone expects.
    UNLIMITED = "unlimited"


class Resolution(str, Enum):
    """What has to be done about the carrier claim."""

    NOTHING_TO_DO = "nothing_to_do"
    PRESS_THE_CARRIER = "press_the_carrier"
    CLAIM_BEFORE_THE_TIME_BAR = "claim_before_the_time_bar"
    CLAIM_THE_CARRIER = "claim_the_carrier"
    COMPLETE_THE_EVIDENCE = "complete_the_evidence"
    CLAIM_ON_THE_INSURER = "claim_on_the_insurer"
    CLAIM_ON_THE_INSURER_AFTER_THE_BAR = "claim_on_the_insurer_after_the_bar"
    DO_NOT_CLAIM = "do_not_claim"


class Severity(str, Enum):
    """The band, cut on the money that can still be recovered."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class Claim:
    """One loss in transit."""

    #: The claim's own reference.
    reference: str

    #: What kind of loss it is. This sets the time bar.
    loss_type: LossType

    #: Whose fault the loss was.
    fault: Fault

    #: The value of the goods that were lost or damaged.
    goods_value: float

    #: The number of packages the goods were shipped in. The sea
    #: conventions cap the carrier's liability per package.
    packages: int

    #: The gross weight of the goods in kilograms. The sea conventions
    #: also cap the carrier's liability per kilogram, and the higher of
    #: the two limits is the one that applies.
    weight_kg: float

    #: When the goods were delivered.
    delivered_on: date

    #: When the claim was notified to the carrier. A claim notified late
    #: is a claim the carrier can refuse.
    notified_on: date | None = None

    #: How well the claim is supported.
    evidence: Evidence = Evidence.STRONG

    #: A note for the reader.
    note: str = ""

    def __post_init__(self) -> None:
        if self.packages < 0:
            raise ValueError("a claim cannot have a negative number of packages")
        if self.weight_kg < 0.0:
            raise ValueError("a claim cannot have a negative weight")
        if self.goods_value < 0.0:
            raise ValueError("a claim cannot have a negative value")


@dataclass(frozen=True, slots=True)
class Policy:
    """The cargo insurance policy, and the settings the tool needs.

    A policy of None means there is no cargo insurance on this shipment,
    so the carrier is the only route to the money.
    """

    #: The date the book is read as at.
    as_at: date

    #: Whether the shipment has cargo insurance on it.
    insured: bool = True

    #: The deductible the insurer will not pay.
    deductible: float = 0.0

    #: Whether the policy covers the loss at all. A policy can be in
    #: force and still not cover a particular loss.
    covers_loss: bool = True

    #: The rate the SDR is converted at, to give the cap in the money the
    #: book is read in. The IMF fixes it; it moves.
    sdr_rate: float = 1.30

    #: The rate the gold franc is converted at, for CMR. The CMR works in
    #: gold francs.
    gold_franc_rate: float = 1.40

    #: How much of the carrier claim it costs to bring. Chasing a carrier
    #: is not free, and the cost is the same whether the claim is big or
    #: small, so it has to be weighed against what is at stake.
    claim_cost: float = 500.0

    #: The value above which a loss is critical.
    critical_value: float = 100_000.0

    #: The value above which a loss is high.
    high_value: float = 25_000.0

    #: The value above which a loss is medium.
    medium_value: float = 5_000.0

    #: How many days before the time bar the claim starts to be urgent.
    lead_days: int = 30


@dataclass(frozen=True, slots=True)
class CarrierTerms:
    """The terms of the carriage contract.

    These are the facts about the particular carriage, which are not the
    same as the facts about the book of claims.
    """

    #: The convention that governs the carriage.
    regime: Regime = Regime.HAGUE_VISBY

    #: How the carrier's liability is settled.
    route: CarrierRoute = CarrierRoute.CONVENTION

    #: Whether the carrier has agreed to waive its limitation.
    cap_waived: bool = False


@dataclass(frozen=True, slots=True)
class ClaimAssessment:
    """What the tool has worked out about one claim."""

    #: The claim.
    claim: Claim

    #: The terms of the carriage.
    terms: CarrierTerms

    #: The policy.
    policy: Policy

    #: The carrier's liability before the shipper's fault is taken off.
    cap: float

    #: The share of the carrier's liability that the fault takes off. The
    #: shipper's own fault takes off two thirds; a maritime peril under
    #: the CMR takes off a half. Zero when the carrier is at fault,
    #: because the burden of showing it was not is on the carrier.
    fault_reduction: float

    #: What the carrier owes, after the fault reduction and the cap. This
    #: is zero on a claim that has run out of time: the carrier can refuse
    #: it outright, so the carrier owes nothing.
    carrier_recovery: float

    #: The carrier's share of the loss that has been lost because the
    #: claim ran out of time. This is money the shipper is out of pocket
    #: for and the carrier will never pay.
    carrier_lost: float

    #: What the insurer owes. This is the loss less what the carrier
    #: owes, because insurance is indemnity: the insurer makes the
    #: shipper whole, and the shipper has already been made whole by
    #: the carrier.
    insurance_recovery: float

    #: Everything the two routes pay between them.
    total_recovered: float

    #: The part of the loss the shipper keeps under the deductible. This
    #: is not lost. The shipper chose to carry it.
    deductible_retained: float

    #: The money that cannot be recovered by either route.
    unrecovered: float

    #: The days left before the time bar. Negative means it has passed.
    #: None where there is no convention bar, which is the case under
    #: English law: the limitation period applies there, and that is a
    #: different thing from a convention bar.
    days_to_time_bar: int | None

    #: The date the claim must be made by. None where there is no
    #: convention bar, for the same reason.
    time_bar_on: date | None

    #: Whether the time bar has been missed.
    time_bar_missed: bool

    #: Whether the evidence holds the claim up.
    evidence_holds: bool

    #: The resolution.
    resolution: Resolution

    #: The band.
    severity: Severity

    @property
    def amount_at_stake(self) -> float:
        """What the claim is worth if it is put right."""
        return self.total_recovered
