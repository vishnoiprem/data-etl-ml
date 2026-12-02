"""The inputs: what the business shipped, and what it could have
claimed.

A business with a trade agreement in force is entitled to a lower duty
rate on goods that qualify. It does not get that rate automatically:
the preference has to be **claimed**, and it has to be **qualified**.

Getting the claim wrong costs money in two opposite directions, and a
tool that only looks at one of them is looking in the wrong place:

- a claim that was made and does not qualify is money **at risk**, and
  that is what `rules-of-origin-exposure` is for; and
- a claim that **could** have been made and was not is money **overpaid**,
  which is recoverable, and it is invisible until somebody checks.

This package is about the second. It works out, for each shipment, what
duty the business paid, what duty it should have paid, and whether the
difference is something it can go and get back.

The distinction that matters is between a shipment that **qualifies** and
one that **does not**. Only the first can be recovered: telling a
business it can reclaim duty on goods that never qualified is worse
than telling it nothing, because it will spend money proving a claim
that cannot succeed.

The three numbers are kept apart, because they are three different
numbers and a report that merges them cannot be checked against a
customs bill:

- the **duty paid**, which is a fact about what happened;
- the **duty at the preferential rate**, which is what the business
  should have paid if it had claimed and qualified; and
- the **duty at the standard rate**, which is what it should have paid
  if it had not claimed and did not qualify.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class ClaimKind(Enum):
    """How a shipment came to be treated at the border.

    The kind says what the business did, which is a fact about the
    shipment. It is not the same thing as whether the business was
    entitled to what it did.
    """

    #: The preference was claimed and it was allowed.
    CLAIMED_ALLOWED = "claimed_allowed"

    #: The preference was claimed and it was refused. The duty was
    #: paid at the standard rate and the claim may be appealable.
    CLAIMED_REFUSED = "claimed_refused"

    #: The preference was not claimed at all. The goods were declared
    #: at the standard rate. Nothing was lost unless the goods
    #: qualified, and whether they did is a separate question.
    NOT_CLAIMED = "not_claimed"


class Status(Enum):
    """Where the shipment stands."""

    #: The business claimed the preference and got it. Nothing to do.
    RECOVERED = "recovered"

    #: The business could have claimed the preference and did not. The
    #: money is recoverable.
    RECOVERABLE = "recoverable"

    #: The business could have claimed the preference, did not, and has
    #: already asked for the money back. The money is in flight rather
    #: than available, so it is not counted as money still to be won.
    RECOVERABLE_CLAIMED = "recoverable_claimed"

    #: The business claimed the preference, it was refused, and the
    #: claim can be appealed.
    APPEALABLE = "appealable"

    #: The business claimed the preference, it was refused, and the
    #: refusal has already been appealed. The claim is in flight.
    APPEALABLE_APPEALED = "appealable_appealed"

    #: The goods do not qualify. The duty paid was the duty owed.
    QUALIFIES_NOT = "qualifies_not"

    #: Not enough is known to say.
    UNKNOWN = "unknown"


class Severity(Enum):
    """How much it matters."""

    #: The money is back and the claim was refused: an appeal is
    #: worth pursuing.
    CRITICAL = "critical"

    #: The money can be recovered and it is worth the work.
    HIGH = "high"

    #: Worth working towards.
    MEDIUM = "medium"

    #: Worth knowing, not worth the work.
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
class Qualification:
    """Whether the goods on a shipment qualify for a preference.

    This is a fact about the goods, not about the claim. It is what
    makes the difference between money that can be recovered and money
    that was never there.
    """

    #: Whether the goods qualify for the preference.
    qualifies: bool = False

    #: Why they do or do not. The reader needs to know which, and on
    #: what grounds, because an appeal is argued on the grounds.
    reason: str = ""

    #: The date the qualification was established. A qualification that
    #: was established after the shipment does not help with it.
    established_on: date | None = None


@dataclass(frozen=True)
class Agreement:
    """A trade agreement, and the preference it offers.

    The preferential rate and the standard rate are two different
    numbers. The whole value of a claim is the difference between them.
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

    #: The date the preference became available. A shipment that
    #: arrived before it does not qualify under it.
    effective_from: date | None = None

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
    """One shipment, and what was done with it.

    The facts are separated deliberately. Whether a claim was made is a
    fact about the shipment. Whether the goods qualify is a fact about
    the goods. What was paid is a fact about the bill. Keeping them
    apart is what lets the tool say precisely what went wrong.
    """

    #: The shipment's identifier.
    shipment_id: str = ""

    #: What the goods are.
    description: str = ""

    #: The product's tariff heading.
    tariff_code: str = ""

    #: The country the goods came from.
    origin: str = ""

    #: The value of the goods.
    value: float = 0.0

    #: The duty that was actually paid.
    duty_paid: float = 0.0

    #: How the shipment was treated at the border.
    claim_kind: ClaimKind = ClaimKind.NOT_CLAIMED

    #: Whether the goods qualify for the preference.
    qualification: Qualification = field(default_factory=Qualification)

    #: The agreement the business could have claimed under.
    agreement: Agreement | None = None

    #: The date the shipment was declared.
    declared_on: date | None = None

    #: Whether the business has already asked for the money back.
    claim_submitted: bool = False

    #: Anything the business wants said about this shipment.
    note: str = ""

    def __post_init__(self) -> None:
        if self.value < 0:
            raise ValueError("a value cannot be negative")
        if self.duty_paid < 0:
            raise ValueError("duty paid cannot be negative")


@dataclass(frozen=True)
class Policy:
    """How the business wants this judged."""

    #: The duty rate the business is assumed to have paid when the
    #: shipment says nothing. Used when the shipment has no agreement
    #: and no stated rate.
    default_standard_rate: float = 0.0

    #: The value below which a recovery is not worth the work.
    #:
    #: This decides whether a recovery is **worth acting on**, and
    #: nothing else. It never decides whether the goods qualify or
    #: whether money is owed: those are facts about the shipment, and a
    #: threshold that decides them would hide real money. It also never
    #: sets the severity bands -- those have their own scale, because a
    #: band built out of this number by multiplication would mean that
    #: raising the threshold also raised the bar for the worst cases.
    minimum_recovery_value: float = 0.0

    #: How much the business charges itself for the work of claiming a
    #: refund. A recovery that costs more than it returns is not a
    #: recovery.
    recovery_cost: float = 0.0

    #: The share of a recovery that is actually recovered. An appeal
    #: that is allowed two times in three does not return everything.
    recovery_rate: float = 1.0

    #: The net recovery at or above which a recovery is critical.
    critical_recovery_value: float = 0.0

    #: The net recovery at or above which a recovery is high.
    high_recovery_value: float = 0.0

    #: The net recovery at or above which a recovery is medium. Below
    #: this, but at or above the minimum, it is low.
    medium_recovery_value: float = 0.0

    def __post_init__(self) -> None:
        if not 0.0 <= self.default_standard_rate <= 1.0:
            raise ValueError("a standard rate has to be between zero and one")
        if self.minimum_recovery_value < 0:
            raise ValueError("a minimum recovery value cannot be negative")
        if self.recovery_cost < 0:
            raise ValueError("a recovery cost cannot be negative")
        if not 0.0 <= self.recovery_rate <= 1.0:
            raise ValueError("a recovery rate has to be between zero and one")
        if self.critical_recovery_value < 0:
            raise ValueError("a critical recovery value cannot be negative")
        if self.high_recovery_value < 0:
            raise ValueError("a high recovery value cannot be negative")
        if self.medium_recovery_value < 0:
            raise ValueError("a medium recovery value cannot be negative")
        if self.medium_recovery_value > self.high_recovery_value:
            raise ValueError(
                "a medium recovery value cannot be above the high one -- the bands"
                " have to be in order"
            )
        if self.high_recovery_value > self.critical_recovery_value:
            raise ValueError(
                "a high recovery value cannot be above the critical one -- the bands"
                " have to be in order"
            )


@dataclass(frozen=True)
class Recovery:
    """What one shipment is worth getting back."""

    #: The shipment.
    shipment: Shipment = field(default_factory=Shipment)

    #: Where the shipment stands.
    status: Status = Status.UNKNOWN

    #: How much it matters.
    severity: Severity = Severity.NONE

    #: The duty that was paid.
    duty_paid: float = 0.0

    #: The rate the preference would have applied at. Zero when there is
    #: no preference available.
    preferential_rate: float = 0.0

    #: The rate the standard duty applies at. This is the agreement's
    #: own standard rate, or the policy's default when the shipment has
    #: no agreement.
    standard_rate: float = 0.0

    #: The duty that should have been paid under the preference.
    duty_at_preferential: float = 0.0

    #: The duty that should have been paid without the preference.
    duty_at_standard: float = 0.0

    #: The duty that was paid that should not have been. This is the
    #: gross amount overpaid, before the cost of getting it back.
    #:
    #: It is bounded by what was actually paid and by what the
    #: preference is worth. A business that under-declared and paid
    #: less than the standard rate has not overpaid the difference: it
    #: has simply not paid it, and there is nothing to get back.
    overpaid: float = 0.0

    #: The duty paid above the standard rate. This is not a recovery --
    #: it is a customs debt, and the business owes it. It is reported
    #: because it is money, and because a report that hides a liability
    #: behind a recovery figure is not a report the reader can trust.
    over_declared: float = 0.0

    #: The duty on the declaration that was never paid. This is also a
    #: customs debt, and it is the mirror image of the over-declaration.
    #: A business that paid half the duty has not saved anything: it
    #: owes the other half, and a report that shows only the recovery
    #: would be telling it that nothing is wrong.
    under_declared: float = 0.0

    #: Whether this recovery is worth the work of chasing.
    #:
    #: This is the policy's threshold applied to the net recovery. It
    #: is a separate question from whether money is owed: a shipment
    #: can owe money that is too small to be worth claiming.
    worth_acting: bool = False

    #: Whether the business has already asked for this money back.
    #: Money already in flight is not money still to be won.
    submitted: bool = False

    #: The money that comes back after the cost of the work and the
    #: share of appeals that succeed. This is what the business can
    #: actually bank.
    net_recovery: float = 0.0

    #: Why it is what it is, in a sentence.
    reason_text: str = ""

    #: What to do about it.
    action_text: str = ""
