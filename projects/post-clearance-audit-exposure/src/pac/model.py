"""The inputs: the entries, and what the business believes about them.

An entry is released by the authority at the moment it is filed. A
post-clearance audit happens months or years later, and it re-assesses
the entry from the records rather than from what was declared.

The business can do the same re-assessment itself, before the
authority asks. That is the whole point of this tool.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class Basis(str, Enum):
    """How the duty on an entry was worked out.

    The audit looks at how the entry was made, not at whether the
    goods were the right goods.
    """

    #: The value is the price actually paid.
    TRANSACTION_VALUE = "transaction_value"

    #: The value is the price of the goods, without freight and
    #: insurance.
    CIF = "cif"

    #: The value is the price of the goods, without anything else
    #: either.
    FOB = "fob"

    #: The value is the price of the goods at the time of the entry,
    #: rather than at the time of the sale.
    FIRST_SALE = "first_sale"


class ErrorKind(str, Enum):
    """A way an entry could be re-assessed.

    These are the things the authority looks at when it audits.
    """

    #: The value declared was not the price actually paid.
    VALUE_UNDERSTATED = "value_understated"

    #: The value included something that does not belong in it.
    VALUE_OVERSTATED = "value_overstated"

    #: The entry claimed a preference it was not entitled to.
    PREFERENCE_NOT_ENTITLED = "preference_not_entitled"

    #: The entry was a split to get under a threshold.
    SPLIT_SHIPMENT = "split_shipment"


@dataclass(frozen=True, slots=True)
class Entry:
    """One import entry that has been released.

    Each entry says what was declared, what the business now believes
    is right, and how the two were worked out.
    """

    #: The business's own reference for the entry.
    entry_number: str

    #: The date the entry was released.
    released_on: date

    #: The duty paid on the entry.
    duty_paid: float

    #: The value the business declared on the entry.
    declared_value: float

    #: The value the business now believes was correct.
    correct_value: float

    #: How the duty was worked out.
    basis: Basis = Basis.TRANSACTION_VALUE

    #: Whether the entry claimed a preferential rate.
    claimed_preference: bool = False

    #: Whether the entry claimed a preferential rate it was not
    #: entitled to.
    preference_entitled: bool = True

    #: Whether the goods came from more than one shipment under one
    #: declaration.
    part_of_split: bool = False

    #: Whether the business has already been audited on this entry.
    already_audited: bool = False

    #: The duty the business now believes should have been paid.
    correct_duty: float = 0.0


@dataclass(frozen=True, slots=True)
class Policy:
    """The business's own assumptions.

    These are the numbers the business sets, not the numbers the law
    sets, and they are the numbers the report is written against.
    """

    #: How long the authority can audit an entry after it is released.
    audit_window_days: int = 1095

    #: The chance the authority audits any given entry inside the
    #: window.
    audit_rate: float = 0.08

    #: The penalty the authority adds on duty it re-assesses, as a
    #: share of the shortfall.
    penalty_rate: float = 0.50

    #: The penalty the authority adds on the duty of an entry it
    #: audits for a reason it finds, as a share of the duty.
    flat_penalty_rate: float = 0.10

    #: What it costs the business to audit an entry itself, as a
    #: share of the duty on the entry.
    self_audit_cost_rate: float = 0.08

    #: The values the severity bands are cut at.
    critical_value: float = 500_000.0
    high_value: float = 200_000.0
    medium_value: float = 50_000.0

    #: The date the review is done as at.
    as_at: date | None = None


@dataclass(frozen=True, slots=True)
class Book:
    """The book of entries and the policy they are judged against."""

    entries: tuple[Entry, ...]
    policy: Policy = field(default_factory=Policy)


class RiskKind(str, Enum):
    """A way an entry is exposed to an audit.

    These are the things the authority looks at when it re-assesses an
    entry. Each one is a risk the business can find for itself, on one
    entry's own facts.
    """

    VALUE_UNDERSTATED = "value_understated"
    VALUE_OVERSTATED = "value_overstated"
    PREFERENCE_NOT_ENTITLED = "preference_not_entitled"
    SPLIT_SHIPMENT = "split_shipment"
    ALREADY_AUDITED = "already_audited"
    OUT_OF_WINDOW = "out_of_window"


class Severity(str, Enum):
    """How much an entry is worth worrying about."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class Risk:
    """One thing wrong with an entry."""

    kind: RiskKind
    entry_number: str
    severity: Severity
    reason_text: str
    action_text: str


@dataclass(frozen=True, slots=True)
class EntryAssessment:
    """What the tool worked out about one entry."""

    entry: Entry
    risks: tuple[Risk, ...]
    duty_paid: float
    shortfall: float
    excess: float
    exposure: float
    self_audit_cost: float
    penalty_avoided: float
    severity: Severity
    days_remaining: int

    @property
    def worth_self_auditing(self) -> bool:
        """Whether auditing this entry itself is cheaper than waiting.

        The business pays a small share of the duty to find the problem
        itself. The authority charges a penalty on top. When the
        penalty avoided is worth more than the cost of looking, looking
        is the cheaper answer.

        The comparison is between two certain figures: the penalty the
        business avoids by looking first, and the cost of looking. The
        exposure is *not* the yardstick -- it is the penalty weighted
        by the chance of an audit, so comparing it against a certain
        cost would answer "wait" almost every time.
        """
        return self.penalty_avoided > self.self_audit_cost > 0.0
