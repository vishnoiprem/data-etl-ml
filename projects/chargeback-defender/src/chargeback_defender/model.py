"""The data model for chargeback defence.

A cardholder disputes a transaction. The card scheme gives the merchant a
window to respond -- usually about 45 days -- and the money moves back to
the cardholder by default unless the merchant answers in time. The
merchant's job is to assemble an evidence pack that answers the specific
reason code the issuer raised, and to file it before the deadline.

Three things decide how a dispute goes:

* Whether the deadline has been met. Missing it loses the case before the
  evidence is read.
* Whether the evidence is complete for the reason code. A pack that
  addresses authentication but not delivery does not defend a delivery
  dispute.
* Whether the dispute is worth fighting at all. A 12 GBP dispute is not
  worth 40 GBP of evidence gathering, and a merchant who fights every
  small dispute spends more than they save.

The model here captures the dispute, the evidence, the deadlines and the
policy that says which disputes are worth defending.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from enum import Enum


class ReasonCode(str, Enum):
    """Why the cardholder says they disputed the transaction.

    The scheme's reason code decides what evidence is expected. A pack
    that answers the wrong question does not defend the case.
    """

    FRAUDULENT = "fraudulent"
    PRODUCT_NOT_RECEIVED = "product_not_received"
    PRODUCT_UNSATISFACTORY = "product_unsatisfactory"
    SUBSCRIPTION_CANCELLED = "subscription_cancelled"
    DUPLICATE = "duplicate"
    CREDIBILITY = "credibility"
    UNRECOGNISED = "unrecognised"

    @property
    def label(self) -> str:
        return {
            "fraudulent": "Fraudulent",
            "product_not_received": "Product not received",
            "product_unsatisfactory": "Product unsatisfactory",
            "subscription_cancelled": "Subscription cancelled",
            "duplicate": "Duplicate processing",
            "credibility": "Transaction not credible",
            "unrecognised": "Unrecognised transaction",
        }[self.value]

    @property
    def requires_delivery_proof(self) -> bool:
        """Whether this reason code is answered by proof of delivery."""
        return self in (
            ReasonCode.PRODUCT_NOT_RECEIVED,
            ReasonCode.PRODUCT_UNSATISFACTORY,
        )

    @property
    def requires_authentication(self) -> bool:
        """Whether this reason code is answered by proof the cardholder
        authorised the transaction."""
        return self in (
            ReasonCode.FRAUDULENT,
            ReasonCode.UNRECOGNISED,
            ReasonCode.CREDIBILITY,
        )


class EvidenceType(str, Enum):
    """A piece of evidence a merchant can put in a pack."""

    #: Proof the goods arrived. Signed delivery note, courier tracking,
    #: photo of the parcel at the door.
    DELIVERY_PROOF = "delivery_proof"
    #: Proof the cardholder authorised it. 3-D Secure result, one-time
    #: password, device fingerprint, AVS/CVV match.
    AUTHENTICATION = "authentication"
    #: Proof the order was what the cardholder says it was not.
    ORDER_DETAILS = "order_details"
    #: Proof the customer knew they were paying. Receipt, invoice,
    #: signed terms, welcome email.
    CUSTOMER_COMMUNICATION = "customer_communication"
    #: Proof the customer cancelled and was refunded.
    CANCELLATION_PROOF = "cancellation_proof"
    #: Proof the transaction was processed once.
    DUPLICATE_PROOF = "duplicate_proof"
    #: A record of the customer, the account and the history.
    CUSTOMER_HISTORY = "customer_history"

    @property
    def label(self) -> str:
        return {
            "delivery_proof": "Proof of delivery",
            "authentication": "Authentication evidence",
            "order_details": "Order details",
            "customer_communication": "Customer communication",
            "cancellation_proof": "Cancellation and refund record",
            "duplicate_proof": "Duplicate processing record",
            "customer_history": "Customer history",
        }[self.value]


class EvidenceQuality(str, Enum):
    """How strong a piece of evidence is."""

    STRONG = "strong"
    ADEQUATE = "adequate"
    WEAK = "weak"

    @property
    def label(self) -> str:
        return {
            "strong": "Strong",
            "adequate": "Adequate",
            "weak": "Weak",
        }[self.value]

    @property
    def points(self) -> int:
        """How much this piece of evidence is worth."""
        return {"strong": 3, "adequate": 2, "weak": 1}[self.value]


class DisputeStatus(str, Enum):
    """Where the dispute is in its life."""

    OPEN = "open"
    EVIDENCE_SUBMITTED = "evidence_submitted"
    WON = "won"
    LOST = "lost"
    WITHDRAWN = "withdrawn"
    EXPIRED = "expired"

    @property
    def label(self) -> str:
        return {
            "open": "Open",
            "evidence_submitted": "Evidence submitted",
            "won": "Won",
            "lost": "Lost",
            "withdrawn": "Withdrawn by the issuer",
            "expired": "Expired, no response",
        }[self.value]

    @property
    def is_closed(self) -> bool:
        return self in (
            DisputeStatus.WON,
            DisputeStatus.LOST,
            DisputeStatus.WITHDRAWN,
            DisputeStatus.EXPIRED,
        )


class DisputeReason(str, Enum):
    """The outcome the issuer reached, once known."""

    NONE = "none"
    MERCHANT_WON = "merchant_won"
    MERCHANT_LOST = "merchant_lost"
    ISSUER_WITHDREW = "issuer_withdrew"
    NO_RESPONSE = "no_response"

    @property
    def label(self) -> str:
        return {
            "none": "Not yet decided",
            "merchant_won": "Won by the merchant",
            "merchant_lost": "Lost by the merchant",
            "issuer_withdrew": "Withdrawn by the issuer",
            "no_response": "No response filed",
        }[self.value]


class Outcome(str, Enum):
    """What the merchant should do about a dispute."""

    #: File the pack. The deadline is still reachable and the evidence
    #: answers the reason code.
    FILE = "file"
    #: Gather the missing evidence. The deadline is still reachable but
    #: the pack cannot be filed yet.
    GATHER_EVIDENCE = "gather_evidence"
    #: Do not file. The dispute is not worth the cost.
    ACCEPT_LOSS = "accept_loss"
    #: Too late to file anything. The money has already gone.
    EXPIRED = "expired"

    @property
    def label(self) -> str:
        return {
            "file": "File the evidence",
            "gather_evidence": "Gather the missing evidence",
            "accept_loss": "Accept the loss",
            "expired": "Expired",
        }[self.value]

    @property
    def needs_work(self) -> bool:
        """Whether the outcome is to collect more evidence."""
        return self is Outcome.GATHER_EVIDENCE


@dataclass(frozen=True)
class Evidence:
    """One document in the pack."""

    evidence_type: EvidenceType
    quality: EvidenceQuality
    #: When the evidence was collected. Some schemes will not accept
    #: evidence that predates the dispute.
    collected_on: date
    #: A one-line note on what the evidence is. The analyst reading the
    #: pack needs to know which document is which.
    description: str = ""

    def __post_init__(self) -> None:
        if not self.description.strip():
            raise ValueError(
                f"the {self.evidence_type.label.lower()} needs a description"
            )

    def age_in_days(self, as_of: date) -> int:
        """How old the document is, in days, as of the given date.

        Evidence collected in the future has an age of zero rather than
        a negative number. A negative age would make a stale-evidence
        check pass by accident.
        """
        return max(0, (as_of - self.collected_on).days)

    def is_stale(self, as_of: date, max_age_days: int) -> bool:
        """Whether the document is too old to count.

        A courier tracking number from eight months ago is not proof of
        delivery for an order that was delivered last week. The scheme
        wants a response to the dispute, and a document from before the
        goods moved cannot be one.
        """
        return self.age_in_days(as_of) > max_age_days


@dataclass(frozen=True)
class Dispute:
    """A chargeback the merchant has to answer."""

    dispute_id: str
    order_id: str
    merchant_name: str
    cardholder_name: str
    #: What the cardholder paid.
    amount: float
    #: The currency the transaction was in.
    currency: str
    reason_code: ReasonCode
    #: When the issuer raised the dispute.
    raised_on: date
    #: When the merchant must have responded by.
    respond_by: date
    #: The evidence collected so far.
    evidence: tuple[Evidence, ...] = ()
    status: DisputeStatus = DisputeStatus.OPEN
    outcome: DisputeReason = DisputeReason.NONE
    #: How much it costs the merchant to gather the evidence. Not every
    #: dispute is worth this much work.
    defence_cost: float = 25.0
    #: The merchant's history with the issuer on this reason code.
    win_rate: float = 0.0

    def __post_init__(self) -> None:
        if not self.dispute_id.strip():
            raise ValueError("the dispute id cannot be empty")
        if self.amount <= 0:
            raise ValueError(f"{self.dispute_id}: the amount must be positive")
        if self.raised_on > self.respond_by:
            raise ValueError(
                f"{self.dispute_id}: the deadline cannot be before the dispute "
                "was raised"
            )
        if self.defence_cost < 0:
            raise ValueError(
                f"{self.dispute_id}: the defence cost cannot be negative"
            )
        if not 0.0 <= self.win_rate <= 1.0:
            raise ValueError(f"{self.dispute_id}: the win rate must be between 0 and 1")
        if self.status.is_closed and self.outcome is DisputeReason.NONE:
            raise ValueError(
                f"{self.dispute_id}: a closed dispute needs an outcome"
            )

    @property
    def days_remaining(self) -> int:
        """Business days left to file, as of today."""
        return business_days_between(today(), self.respond_by)

    @property
    def deadline_passed(self) -> bool:
        return today() > self.respond_by

    def evidence_predates_dispute(self, evidence: Evidence) -> bool:
        """Whether the evidence was collected before the dispute.

        Evidence that predates the dispute cannot have been made in
        response to it, so it does not answer the reason code. A courier
        tracking number from eight months ago is not proof of delivery
        for an order that was disputed last week.
        """
        return evidence.collected_on < self.raised_on


@dataclass(frozen=True)
class DefencePolicy:
    """What the merchant will and will not spend on a dispute."""

    name: str = "Standard chargeback policy"

    #: The minimum amount worth defending. Below this, the cost of the
    #: evidence gathering is more than the money at stake.
    min_amount_to_defend: float = 50.0

    #: The maximum the merchant will spend gathering evidence for one
    #: dispute. A dispute that costs more than this to defend is not
    #: fought on cost alone -- it is fought when the expected gain is
    #: large enough to justify the overrun.
    max_defence_cost: float = 200.0

    #: The multiple of the defence cost the expected gain has to reach
    #: before a dispute is worth fighting even if it overruns the cap.
    #: One means break even; two means the merchant wants to double its
    #: money.
    min_gain_multiple: float = 1.0

    #: Below this win rate the merchant does not bother fighting, however
    #: large the dispute.
    min_win_rate: float = 0.30

    #: The number of business days before the deadline at which the
    #: dispute is flagged as urgent.
    urgent_within_days: int = 5

    #: Evidence quality below this does not count towards a pack being
    #: complete.
    minimum_quality: EvidenceQuality = EvidenceQuality.ADEQUATE

    #: How old a piece of evidence may be, in days, measured against
    #: today. Evidence older than this is stale and is not counted.
    #:
    #: This is a different question from
    #: ``evidence_max_days_after_raised``. That one asks how long
    #: after the dispute was raised the evidence was gathered -- a
    #: window that only closes if the dispute is recent. This one asks
    #: how old the document itself is, and it closes even when the
    #: dispute is old.
    #:
    #: The two together catch both ways a pack goes stale. A courier
    #: tracking number from eight months ago is not proof of delivery
    #: for an order disputed last week -- that is caught by the
    #: "predates the dispute" check and by this one. A document
    #: gathered twenty days after a dispute raised seven hundred days
    #: ago passes that check, and passes the window, and is still
    #: nearly two years old. Only this limit catches it.
    #:
    #: The setting used to exist and be validated without ever being
    #: read: a merchant who tightened it to, say, 90 days saw no
    #: effect and no error.
    evidence_max_age_days: int = 365

    #: The maximum number of days after the dispute was raised that
    #: evidence can have been collected and still be accepted. A pack
    #: assembled months after the dispute is not a response to it.
    evidence_max_days_after_raised: int = 120

    def __post_init__(self) -> None:
        if self.min_amount_to_defend < 0:
            raise ValueError("the minimum amount cannot be negative")
        if self.max_defence_cost < 0:
            raise ValueError("the maximum defence cost cannot be negative")
        if self.min_gain_multiple < 0:
            raise ValueError("the minimum gain multiple cannot be negative")
        if not 0.0 <= self.min_win_rate <= 1.0:
            raise ValueError("the minimum win rate must be between 0 and 1")
        if self.urgent_within_days < 0:
            raise ValueError("the urgent window cannot be negative")
        if self.evidence_max_age_days <= 0:
            raise ValueError("the evidence age limit has to be positive")
        if self.evidence_max_days_after_raised < 0:
            raise ValueError("the evidence window cannot be negative")


@dataclass(frozen=True)
class Assessment:
    """What the engine concluded about one dispute."""

    dispute: Dispute
    outcome: Outcome
    #: Whether the evidence in the pack answers the reason code.
    evidence_complete: bool
    #: The strength of the pack, as a score.
    strength: int
    #: The maximum the pack could score.
    max_strength: int
    #: Why the outcome is what it is.
    reasons: tuple[str, ...] = ()
    #: What is missing from the pack.
    gaps: tuple[str, ...] = ()
    #: The evidence that was accepted.
    accepted: tuple[Evidence, ...] = ()
    #: Why any evidence was not accepted.
    unusable: tuple[str, ...] = ()

    @property
    def is_worth_fighting(self) -> bool:
        """Whether this is a dispute the merchant is going to fight.

        Both filing a ready pack and gathering the last pieces of one
        are worth fighting. Accepting the loss and letting one expire
        are not.
        """
        return self.outcome in (Outcome.FILE, Outcome.GATHER_EVIDENCE)

    def is_urgent(self, policy: DefencePolicy) -> bool:
        """Whether the dispute is close enough to its deadline to worry.

        A dispute with no days left is always urgent. One inside the
        policy's warning window is urgent too.
        """
        if self.dispute.deadline_passed:
            return False
        return self.dispute.days_remaining <= policy.urgent_within_days

    @property
    def expected_gain(self) -> float:
        """What the merchant expects to get back.

        The amount at stake, weighted by how often the merchant wins
        this kind of dispute.
        """
        return self.dispute.amount * self.dispute.win_rate

    @property
    def net_value(self) -> float:
        """What the merchant gets by winning.

        Negative when the defence costs more than the dispute is worth,
        which is the calculation that decides whether to fight at all.
        """
        return self.expected_gain - self.dispute.defence_cost


def business_days_between(start: date, end: date) -> int:
    """The business days from start to end.

    A deadline that falls on a weekend moves to the working day before
    it, and the days in between that are not working days do not count
    towards the time the merchant has.
    """
    if end <= start:
        return 0
    days = 0
    current = start
    while current < end:
        current += timedelta(days=1)
        if current.weekday() < 5:
            days += 1
    return days


def _today() -> date:
    """The current date. Overridden in tests."""
    return datetime.now().date()


def today() -> date:
    """The date the engine is running on."""
    return _today()
