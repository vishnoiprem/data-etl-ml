"""The inputs: what was imported, and what is still on file.

The customs authority can ask for the supporting records for an
entry at any time inside the retention window. If the records are
gone, the entry cannot be defended -- even when the classification
and the value were right.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class DocumentKind(str, Enum):
    """A record the authority can ask for.

    These are the records an entry is made of. An entry without its
    supporting records is an entry nobody can prove.
    """

    #: The declaration itself.
    ENTRY = "entry"

    #: The commercial invoice.
    INVOICE = "invoice"

    #: The packing list.
    PACKING_LIST = "packing_list"

    #: The bill of lading or air waybill.
    TRANSPORT = "transport"

    #: The certificate of origin, when the entry claimed a preference.
    ORIGIN = "origin"

    #: A binding classification ruling the entry relied on.
    RULING = "ruling"


#: How much each missing record costs to replace, as a share of the
#: duty at stake. A missing invoice cannot be reconstructed at all; a
#: missing packing list can be rebuilt from the warehouse copy.
REPLACEMENT_EFFORT = {
    DocumentKind.ENTRY: 1.00,
    DocumentKind.INVOICE: 0.90,
    DocumentKind.TRANSPORT: 0.80,
    DocumentKind.ORIGIN: 0.70,
    DocumentKind.PACKING_LIST: 0.40,
    DocumentKind.RULING: 0.20,
}


@dataclass(frozen=True, slots=True)
class Entry:
    """One import entry made by the business.

    Each entry has a date, and each entry carries a set of records.
    The records that are missing are what the authority will ask for
    and not get.
    """

    #: The business's own reference for the entry.
    entry_number: str

    #: The date the entry was made. The clock for retention runs from
    #: here, not from the date the goods arrived.
    entered_on: date

    #: The duty paid on the entry.
    duty_paid: float

    #: The value of the goods on the entry.
    entry_value: float

    #: The records the business still holds for this entry.
    held: frozenset[DocumentKind] = field(default_factory=frozenset)

    #: The records that were needed and are gone.
    missing: frozenset[DocumentKind] = field(default_factory=frozenset)

    #: Whether the entry was made under a binding ruling the business
    #: holds. A ruling is a record, and it is the one record that
    #: cannot be replaced: the authority issues them, not the
    #: business.
    relied_on_ruling: bool = False

    #: Whether the entry was closed. An open entry is still being
    #: worked on, so it is not yet out of time.
    closed: bool = True

    def records_needed(self) -> set[DocumentKind]:
        """The records an entry of this kind is made of.

        An entry that relied on a ruling needs that ruling on file.
        Every entry needs the entry itself, the invoice and the
        transport document.
        """
        needed = {
            DocumentKind.ENTRY,
            DocumentKind.INVOICE,
            DocumentKind.TRANSPORT,
        }
        if self.relied_on_ruling:
            needed.add(DocumentKind.RULING)
        return needed


@dataclass(frozen=True, slots=True)
class Policy:
    """The business's own assumptions.

    These are the numbers the business sets, not the ones the law
    sets, and they are the numbers the report is written against.
    """

    #: How long records have to be kept.
    retention_days: int = 1825

    #: The chance the authority asks for the records of an entry
    #: inside the retention window.
    challenge_rate: float = 0.10

    #: The cost of reconstructing one record, as a share of the duty
    #: on the entry. It is a real cost -- the business pays for the
    #: work -- but it is not a penalty.
    reconstruction_cost_rate: float = 0.05

    #: The penalty the authority charges per entry whose records
    #: cannot be produced, as a share of the duty on the entry.
    penalty_rate: float = 0.25

    #: The values the severity bands are cut at. These are money at
    #: risk, not duty on the entry: an entry with nothing at stake on
    #: it is never critical, however large it is.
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
    """A way an entry is exposed.

    These are the reasons an entry cannot be defended, or cannot be
    defended for long.
    """

    #: The records for the entry have gone missing.
    RECORDS_MISSING = "records_missing"

    #: The entry is about to fall out of the retention window.
    NEAR_EXPIRY = "near_expiry"

    #: The entry has fallen out of the retention window, so it can no
    #: longer be challenged -- and no longer needs defending.
    EXPIRED = "expired"

    #: The entry relied on a ruling the business no longer holds.
    RULING_NOT_HELD = "ruling_not_held"

    #: The entry is still open, so the clock has not started.
    ENTRY_OPEN = "entry_open"


class Severity(str, Enum):
    """How much an entry is worth worrying about.

    Severity follows the duty on the entry, because that is what a
    challenge costs.
    """

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class EntryAssessment:
    """What the tool worked out about one entry."""

    entry: Entry
    risks: tuple[Risk, ...]
    duty_paid: float
    exposure: float
    severity: Severity
    days_remaining: int
    reconstruction_cost: float

    @property
    def defensible(self) -> bool:
        """Whether the entry can be defended as it stands."""
        return not any(
            risk.kind in (RiskKind.RECORDS_MISSING, RiskKind.RULING_NOT_HELD)
            for risk in self.risks
        )


@dataclass(frozen=True, slots=True)
class Risk:
    """One thing wrong with an entry."""

    kind: RiskKind
    entry_number: str
    severity: Severity
    reason_text: str
    action_text: str
