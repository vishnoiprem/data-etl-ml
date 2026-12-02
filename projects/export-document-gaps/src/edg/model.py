"""The inputs and the policy.

Everything the tool is told, and everything it decides against, lives
here. The judgement itself is in `engine.py` and the page the reader
sees is in `report.py`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class DocumentKind(str, Enum):
    """A document that can go into a shipment's file.

    The kinds are kept apart rather than lumped into "papers", because
    the authority asks for different ones and a file that has some of
    them is not the same as a file that has all of them.
    """

    #: The export entry: the declaration filed when the goods left.
    EXPORT_ENTRY = "export_entry"

    #: The exit confirmation: proof the goods physically crossed the
    #: border. The export entry says what was declared; this says it
    #: happened.
    EXIT_CONFIRMATION = "exit_confirmation"

    #: The transport document: the bill of lading or airway bill.
    TRANSPORT_DOCUMENT = "transport_document"

    #: The certificate of origin, where the scheme needs one.
    CERTIFICATE_OF_ORIGIN = "certificate_of_origin"


class DocumentStatus(str, Enum):
    """What is known about one document.

    `HELD` means the business has it. `REQUESTED` means it has asked
    for it and it has not arrived. `MISSING` means it never asked, or
    the ask has lapsed.
    """

    HELD = "held"
    REQUESTED = "requested"
    MISSING = "missing"


class GapKind(str, Enum):
    """A way a shipment's file falls short.

    These are the reasons the authority gives for refusing a claim, and
    each one is a thing the business can fix before it files.
    """

    #: No export entry at all: there is no declaration of the export.
    NO_EXPORT_ENTRY = "no_export_entry"

    #: The export entry has no number, so it cannot be identified.
    NO_EXPORT_ENTRY_NUMBER = "no_export_entry_number"

    #: No exit confirmation: the goods are declared to have left but
    #: there is no evidence they did.
    NO_EXIT_CONFIRMATION = "no_exit_confirmation"

    #: No transport document.
    NO_TRANSPORT_DOCUMENT = "no_transport_document"

    #: The export entry does not reference the import entry, so the
    #: authority cannot tell the claim is against that import.
    NO_IMPORT_LINKAGE = "no_import_linkage"

    #: The export entry names a different import from the one claimed.
    WRONG_IMPORT_LINKAGE = "wrong_import_linkage"

    #: The goods described on the export entry are not the goods
    #: described on the import entry.
    DESCRIPTION_MISMATCH = "description_mismatch"

    #: More was exported than was imported.
    QUANTITY_EXCEEDS_IMPORT = "quantity_exceeds_import"

    #: The export is dated before the import, which cannot happen.
    EXPORT_BEFORE_IMPORT = "export_before_import"

    #: The export is dated outside the window in which the claim may
    #: still be made.
    #:
    #: This one is about the *timing*, not about the paperwork. The
    #: file can be perfectly complete and this gap can still be on it,
    #: and that is a different fault with a different remedy from a
    #: missing document.
    OUTSIDE_CLAIM_WINDOW = "outside_claim_window"

    #: The certificate of origin the scheme needs is not held.
    MISSING_CERTIFICATE_OF_ORIGIN = "missing_certificate_of_origin"

    #: The destination on the export entry is not the destination the
    #: goods actually went.
    DESTINATION_MISMATCH = "destination_mismatch"


class Severity(str, Enum):
    """How much a gap matters.

    A gap that would get the whole claim refused is not the same as a
    gap that would only slow it down, and the reader needs to be told
    which is which before they decide what to spend the morning on.
    """

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


#: The severity order, worst first.
SEVERITY_ORDER = (
    Severity.CRITICAL,
    Severity.HIGH,
    Severity.MEDIUM,
    Severity.LOW,
    Severity.NONE,
)


@dataclass(frozen=True)
class Import:
    """An import the shipment draws on.

    Only the facts a claim needs to be checked against: what came in,
    when, and under what description.
    """

    #: What the goods are called on the import entry.
    description: str

    #: The import entry's number.
    entry_number: str

    #: The quantity that came in.
    quantity: float

    #: The day the goods arrived.
    imported_on: date

    #: Whether the import entry was itself referenced properly.
    entry_referenced: bool = True


@dataclass(frozen=True)
class Document:
    """One document in the shipment's file."""

    kind: DocumentKind

    status: DocumentStatus

    #: The document's own reference, where it has one.
    reference: str | None = None

    #: The date on the document, where it has one.
    dated_on: date | None = None

    #: A note, for the reader.
    note: str | None = None


@dataclass(frozen=True)
class Shipment:
    """One export, and the file that goes with it.

    The shipment carries the facts that are not documents: what was
    exported, where it went, when, and which import it draws on.
    """

    #: The shipment's own reference, so a reader can match a row on
    #: the page to a row in the file.
    shipment_id: str

    #: What the goods are called on the export entry.
    description: str

    #: Where the goods went.
    destination: str

    #: How much went.
    quantity: float

    #: The day the goods left.
    exported_on: date

    #: The import this shipment draws on.
    source_import: Import | None = None

    #: The export entry's number.
    export_entry_number: str | None = None

    #: The import entry the export entry references.
    linked_import_number: str | None = None

    #: The documents held, requested or missing.
    documents: tuple[Document, ...] = field(default_factory=tuple)

    #: Whether the shipment needs a certificate of origin.
    needs_certificate_of_origin: bool = False

    def document(self, kind: DocumentKind) -> Document | None:
        """The document of the given kind, if there is one."""
        for document in self.documents:
            if document.kind is kind:
                return document
        return None


@dataclass(frozen=True)
class Policy:
    """The business's own assumptions.

    The tool does not know how long a claim may be made after the
    export, or how hard the business is willing to work. Both are
    facts about the business, so both are set here.
    """

    #: How long after the export a claim may still be made.
    claim_window_days: int = 365

    #: The smallest file that is worth working on at all.
    minimum_file_value: float = 1_000.0

    #: The cost of chasing one missing document.
    recovery_cost: float = 250.0

    #: The share of the claims that succeed.
    recovery_rate: float = 0.80

    #: The file value at which a gap is critical.
    critical_file_value: float = 20_000.0

    #: The file value at which a gap is high.
    high_file_value: float = 10_000.0

    #: The file value at which a gap is medium.
    medium_file_value: float = 2_000.0

    #: The day the book is judged as at.
    #:
    #: Whether a claim can still be made depends on what day it is,
    #: which would make the tool's answer change with the wall clock.
    #: The date is the business's to set, and the default is the day
    #: it was asked for.
    as_at: date | None = None

    def __post_init__(self) -> None:
        """Check the policy makes sense."""
        if self.claim_window_days <= 0:
            raise ValueError("the claim window must be a positive number of days")
        if not 0.0 <= self.recovery_rate <= 1.0:
            raise ValueError("the recovery rate must be between 0 and 1")
        if self.recovery_cost < 0.0:
            raise ValueError("the cost of recovering cannot be negative")


@dataclass(frozen=True)
class Gap:
    """One way a shipment's file falls short."""

    kind: GapKind

    #: The shipment the gap was found on.
    shipment_id: str

    #: How much it matters.
    severity: Severity

    #: What the gap is, in a sentence.
    reason_text: str

    #: What to do about it.
    action_text: str


@dataclass(frozen=True)
class ShipmentAssessment:
    """Everything the tool worked out about one shipment."""

    shipment: Shipment

    #: The gaps found, worst first.
    gaps: tuple[Gap, ...]

    #: Whether the paperwork itself is complete.
    #:
    #: This is about the documents, not about the claim. A file can be
    #: complete and still be too late to claim on.
    file_complete: bool

    #: The duty at stake in the claim this file supports.
    duty_at_stake: float

    #: What comes back once the gaps are closed.
    net_recovery: float

    #: Whether the work is worth doing.
    worth_acting: bool

    #: The day the claim window closes.
    claim_deadline: date | None
