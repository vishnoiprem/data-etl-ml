"""The inputs and the policy: what a drawback claim is made of.

A business imports goods, pays duty on them, and then exports them.
The duty it paid is refundable: that is drawback. The business does not
get the money automatically -- a claim has to be made, on the right
basis, before the deadline, with the evidence attached.

This package holds what a claim is made of:

- :class:`Import` -- what was imported and what duty was paid on it;
- :class:`Export` -- what was exported, when, and on what basis;
- :class:`Policy` -- the business's own thresholds and cost assumptions.

and what came of judging them:

- :class:`Claim` -- what was claimed, on what basis, and when;
- :class:`Recovery` -- where one export stands, with the money.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class DrawbackBasis(str, Enum):
    """The basis a drawback claim is made on.

    The basis decides two things: how much of the duty comes back, and
    what has to be proved. The two are not separable, so they are one
    value here rather than a rate and a rule set that could disagree.
    """

    #: The imported goods themselves were exported. The duty comes back
    #: at the unused-merchandise rate, which is most, but not all, of
    #: the duty paid -- the authority keeps a retention.
    UNUSED_MERCHANDISE = "unused_merchandise"

    #: The imported goods were used to make the exported goods. The
    #: duty comes back at the rate actually paid on the input.
    MANUFACTURING = "manufacturing"

    #: The exported goods contained an imported input that was not the
    #: one actually used. The duty comes back on the input that was
    #: substituted for.
    SUBSTITUTION = "substitution"


class Status(str, Enum):
    """Where one export stands.

    The names say what the business can do about it, not what the
    paperwork says, because the business acts on these.
    """

    #: The drawback has been claimed and allowed. The money is already
    #: back, and there is nothing to chase.
    RECOVERED = "recovered"

    #: The goods were exported and the duty can be claimed back. The
    #: money is there to be won.
    RECOVERABLE = "recoverable"

    #: The drawback can be claimed but has not been, and a claim has
    #: already been filed. The money is in flight.
    RECOVERABLE_CLAIMED = "recoverable_claimed"

    #: A claim was filed and refused. The refusal can be appealed.
    APPEALABLE = "appealable"

    #: The refusal has been appealed and the appeal is in flight.
    APPEALABLE_APPEALED = "appealable_appealed"

    #: There is no import to draw back against, so there is no duty
    #: that could be claimed. The goods may well have been exported;
    #: they were not made from anything that was imported.
    NO_SOURCE_IMPORT = "no_source_import"

    #: The import was dutiable but no duty was paid on it, so there
    #: is nothing to draw back. This is a different fact from having
    #: no import at all, and it reads differently on the page.
    NO_DUTY_PAID = "no_duty_paid"

    #: The claim is too late. The authority will not entertain it.
    EXPIRED = "expired"

    #: Not enough is known to say.
    UNKNOWN = "unknown"


class Severity(str, Enum):
    """How much it matters."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


#: The severities, worst first. Used to pick the worst in a book.
SEVERITY_ORDER: dict[Severity, int] = {
    Severity.CRITICAL: 0,
    Severity.HIGH: 1,
    Severity.MEDIUM: 2,
    Severity.LOW: 3,
    Severity.NONE: 4,
}


@dataclass(frozen=True)
class Import:
    """One import, and the duty paid on it.

    The duty that comes back is the duty that was **paid**, so this
    carries what was actually paid rather than what the rate would
    have come to. A business that was relieved of some duty at the
    border has not paid it, and cannot draw it back.
    """

    #: What the import was, for the reader.
    description: str

    #: The tariff code the import was entered under.
    tariff_code: str

    #: The country the goods came from.
    origin: str

    #: The value of the goods on the import entry.
    value: float

    #: The duty that was actually paid on this import.
    duty_paid: float

    #: The date the import was entered.
    imported_on: date | None = None


@dataclass(frozen=True)
class Export:
    """One export, and the import it is drawn back against.

    A drawback claim is not about an export in the abstract: it is about
    an export and the import whose duty is being drawn back. The two
    are held together here, because a claim that cannot name the import
    cannot be made.
    """

    #: What the export was, for the reader.
    description: str

    #: The identifier a claim on this export is filed under.
    export_id: str

    #: The country the goods went to.
    destination: str

    #: The value of the exported goods.
    value: float

    #: The basis the drawback is claimed on.
    basis: DrawbackBasis

    #: The import whose duty is being drawn back.
    source_import: Import | None = None

    #: The share of the import that went into this export, from 0 to 1.
    #: A business that imported 100 units and exported 40 of them can
    #: only draw back the duty on 40.
    share_used: float = 1.0

    #: The date the goods left. The claim window runs from it.
    exported_on: date | None = None

    def __post_init__(self) -> None:
        """Check that the export makes sense."""
        if not 0.0 <= self.share_used <= 1.0:
            raise ValueError("the share used must be between 0 and 1")


@dataclass(frozen=True)
class Claim:
    """What was claimed, and what came of it.

    A claim that was filed is a claim the business is waiting on, so
    the outcome is carried on the same object rather than somewhere
    else.
    """

    #: The date the claim was filed.
    filed_on: date | None = None

    #: Whether the claim was allowed.
    allowed: bool | None = None

    #: Whether the claim has been appealed.
    appealed: bool = False

    #: Why the claim was refused, when it was.
    refusal_reason: str = ""


@dataclass(frozen=True)
class Policy:
    """The business's own assumptions and thresholds.

    Everything here is the business's decision, not the authority's.
    The authority sets the rules; this sets what is worth doing about
    them.
    """

    #: The share of the duty that comes back on unused merchandise.
    #: Most of it comes back, but not all, and the retention is the
    #: authority's rule rather than the business's.
    unused_merchandise_rate: float = 0.99

    #: The rate the manufacturing and substitution schemes refund at.
    manufacturing_rate: float = 1.0

    #: How long after the export a claim can still be filed, in days.
    claim_window_days: int = 365

    #: The smallest net recovery worth the work of claiming.
    #: This decides whether a recovery is **worth acting on**, and
    #: nothing else. It never decides whether money is owed: a claim
    #: can be worth money that is too small to be worth claiming, and
    #: those are two separate facts.
    minimum_recovery_value: float = 0.0

    #: What it costs the business to work up and file one claim.
    recovery_cost: float = 0.0

    #: The share of claims that are allowed when filed.
    recovery_rate: float = 1.0

    #: The net recovery at which a claim is critical.
    critical_recovery_value: float = 10_000.0

    #: The net recovery at which a claim is high.
    high_recovery_value: float = 5_000.0

    #: The net recovery at which a claim is medium.
    medium_recovery_value: float = 2_000.0

    #: The date the book is judged as at.
    #:
    #: The claim window runs from the export date, so whether a claim
    #: can still be made depends on what day it is. That would make
    #: the tool's answer change with the wall clock, which is how a
    #: test written today breaks tomorrow. So the date is the
    #: business's to set, and the default is the day it was asked
    #: for.
    as_at: date | None = None

    def __post_init__(self) -> None:
        """Check that the policy makes sense."""
        if not 0.0 <= self.unused_merchandise_rate <= 1.0:
            raise ValueError("the unused merchandise rate must be between 0 and 1")
        if not 0.0 <= self.manufacturing_rate <= 1.0:
            raise ValueError("the manufacturing rate must be between 0 and 1")
        if not 0.0 <= self.recovery_rate <= 1.0:
            raise ValueError("the recovery rate must be between 0 and 1")
        if self.claim_window_days < 0:
            raise ValueError("the claim window cannot be negative")
        if self.recovery_cost < 0.0:
            raise ValueError("the recovery cost cannot be negative")
        if (
            self.medium_recovery_value
            > self.high_recovery_value
            > self.critical_recovery_value
        ):
            raise ValueError(
                "the severity bands must run medium <= high <= critical"
            )


@dataclass(frozen=True)
class Recovery:
    """Where one export stands, and what it is worth.

    The money is carried as separate figures, because they are
    different numbers and a report that merges them cannot be checked
    against a customs bill:

    - ``duty_paid`` -- what was paid on the import;
    - ``duty_claimed`` -- what is being asked for, before the scheme's
      own rate is applied;
    - ``duty_recoverable`` -- what comes back after the scheme's rate;
    - ``net_recovery`` -- what the business can actually bank, after
      the cost of claiming it and the share of claims that succeed.
    """

    #: The export this is about.
    export: Export

    #: Where it stands.
    status: Status

    #: How much it matters.
    severity: Severity

    #: The duty actually paid on the source import.
    duty_paid: float

    #: The duty being asked for, before the scheme's rate.
    duty_claimed: float

    #: The duty that may actually be asked for.
    #: This is the claim, capped by what is left of the duty on the
    #: import after the other exports drawing on it have taken their
    #: share. The duty on an import can only be drawn back once.
    duty_allowed: float

    #: The part of the claim that exceeds what the import can support.
    #: It is not money: it is a claim the authority will not allow,
    #: and filing it risks the whole claim being refused.
    over_claimed: float

    #: The duty that comes back after the scheme's rate.
    duty_recoverable: float

    #: What the business can bank.
    net_recovery: float

    #: Whether the claim is worth the work of chasing.
    worth_acting: bool

    #: Whether a claim has already been filed.
    submitted: bool

    #: The rate the scheme refunds at.
    refund_rate: float

    #: Why it is what it is.
    reason_text: str

    #: What to do about it.
    action_text: str
