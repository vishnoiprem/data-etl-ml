"""The inputs and the policy.

A claim is an assertion that an insurer has to pay. What it is worth
depends on what the policy covers, what the evidence proves, and
whether the claim was filed in time.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum


class LossKind(str, Enum):
    """What went wrong with the goods."""

    DAMAGE = "damage"
    THEFT = "theft"
    LOSS = "loss"
    DELAY = "delay"
    CONTAMINATION = "contamination"
    TEMPERATURE = "temperature"


class Cause(str, Enum):
    """What caused it.

    The cause decides whether the policy covers it at all. A storm at
    sea is the carrier's fault and the insurer's cover; a packing
    error is the shipper's own and no insurer pays for it. A tool that
    does not separate the two will promise money that is not there.
    """

    CARRIER_FAULT = "carrier_fault"
    THEFT = "theft"
    STORM = "storm"
    ACCIDENT = "accident"
    NATURE = "nature"
    PACKING_ERROR = "packing_error"
    INADVERTENT_LOSS = "inadvertent_loss"
    DELAY_IN_TRANSIT = "delay_in_transit"
    STRIKE = "strike"
    UNINSURABLE = "uninsurable"


class Evidence(str, Enum):
    """What has been established about the loss.

    A claim is only as good as its evidence. A theft with no police
    report is not a theft the insurer will pay for; a damaged
    container with photographs and a survey is.
    """

    NONE = "none"
    WEAK = "weak"
    PARTIAL = "partial"
    STRONG = "strong"


class Document(str, Enum):
    """The papers a claim is built on."""

    INVOICE = "invoice"
    PACKING_LIST = "packing_list"
    BILL_OF_LADING = "bill_of_lading"
    POLICE_REPORT = "police_report"
    SURVEY_REPORT = "survey_report"
    PHOTOGRAPHS = "photographs"
    CUSTOMS_DOCUMENT = "customs_document"
    LETTER_OF_CREDIT = "letter_of_credit"


class Status(str, Enum):
    """Where the claim has got to."""

    OPEN = "open"
    FILED = "filed"
    PAID = "paid"
    DECLINED = "declined"
    NOT_APPLICABLE = "not_applicable"


class Severity(str, Enum):
    """How bad the claim's position is."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


class Resolution(str, Enum):
    """What has to be done about the claim."""

    NOTHING_TO_DO = "nothing_to_do"
    PRESS_THE_CLAIM = "press_the_claim"
    FILE_WITHIN_THE_DEADLINE = "file_within_the_deadline"
    COMPLETE_THE_EVIDENCE = "complete_the_evidence"
    RESUBMIT_THE_CLAIM = "resubmit_the_claim"
    CLAIM_FROM_THE_CARRIER = "claim_from_the_carrier"
    DO_NOT_CLAIM = "do_not_claim"


@dataclass(frozen=True, slots=True)
class Claim:
    """One claim against an insurer."""

    reference: str

    #: What went wrong with the goods.
    kind: LossKind

    #: What caused it. The cause decides whether the policy covers it.
    cause: Cause

    #: The date the loss happened.
    loss_on: date

    #: The date the claim was filed, if it has been.
    filed_on: date | None = None

    #: The date the claim was paid, if it has been.
    paid_on: date | None = None

    #: The status of the claim.
    status: Status = Status.OPEN

    #: What the goods were worth. This is the ceiling on what any
    #: claim can be worth.
    goods_value: float = 0.0

    #: What the insurer will pay on this claim if everything is in
    #: order.
    claimed_amount: float = 0.0

    #: What the insurer has actually paid.
    paid_amount: float = 0.0

    #: The papers the claim is built on.
    documents: tuple[Document, ...] = ()

    #: What the evidence establishes about the loss.
    evidence: Evidence = Evidence.NONE

    #: A note for the reader.
    note: str = ""


@dataclass(frozen=True, slots=True)
class Policy:
    """The rules the claims are judged against."""

    #: The date the book is read as at.
    as_at: date

    #: How long after the loss a claim has to be filed. After this the
    #: insurer can refuse it, so the window is the deadline.
    filing_days: int = 30

    #: How far ahead to look for claims that need action.
    lead_days: int = 14

    #: What it costs to put a claim right.
    remedy_cost: float = 500.0

    #: The money at which a claim becomes critical, high, medium or
    #: low.
    critical_value: float = 100_000.0
    high_value: float = 25_000.0
    medium_value: float = 5_000.0

    #: The papers each kind of loss needs before an insurer will pay.
    required_documents: tuple[tuple[LossKind, tuple[Document, ...]], ...] = ()

    #: The causes no policy covers.
    excluded_causes: tuple[Cause, ...] = ()


@dataclass(frozen=True, slots=True)
class ClaimAssessment:
    """What is wrong with one claim."""

    #: The claim.
    claim: Claim

    #: Whether the loss happened.
    occurred: bool

    #: Whether the cause is covered by the policy.
    covered: bool

    #: Whether the claim was filed within the deadline.
    filed_in_time: bool

    #: How many days there are until the filing deadline. Negative
    #: once it has passed.
    days_to_deadline: int

    #: How many days late the claim is, if it was filed late.
    days_late: int

    #: What is recoverable on the claim as it stands. This is zero for a
    #: claim that has not been filed yet, because nothing is recoverable
    #: until the insurer has the claim in front of it.
    recoverable_amount: float

    #: What the claim is worth if everything goes right. This is the
    #: money at stake: what the business stands to gain, or lose, by
    #: getting this claim right.
    amount_at_stake: float

    #: What has been lost that cannot be recovered.
    shortfall_amount: float

    #: Whether the claim has been declined.
    declined: bool

    #: What has to be done about the claim.
    resolution: Resolution

    #: How bad the claim's position is.
    severity: Severity
