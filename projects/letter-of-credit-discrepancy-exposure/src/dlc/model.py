"""The inputs: the credits, the documents, and what the business knows.

An importer pays for goods by letter of credit. The bank checks the
documents against the terms of the credit before it pays, and if the
documents do not match the credit it says so. When the bank says so,
the importer has two choices: get the discrepancy waived, or pay.

Paying early is not free. The whole point of a letter of credit is that
the importer does not pay until the documents are in order, so pulling
the payment forward costs the importer the use of the money for the
period it has been pulled forward. That cost is what this tool works
out, along with the cost of getting the discrepancy waived.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum


class DocumentKind(str, Enum):
    """The kinds of document a credit can call for.

    Which document a discrepancy is on decides how much trouble it is.
    A discrepancy on the commercial invoice is a dispute about the
    goods themselves. A discrepancy on a packing list is a dispute
    about paperwork that nobody will read.
    """

    #: The invoice for the goods.
    INVOICE = "invoice"

    #: The transport document -- the bill of lading or the air waybill.
    BILL_OF_LADING = "bill_of_lading"

    #: The certificate of origin.
    CERTIFICATE_OF_ORIGIN = "certificate_of_origin"

    #: The insurance policy.
    INSURANCE_POLICY = "insurance_policy"

    #: The packing list.
    PACKING_LIST = "packing_list"

    #: Any other document the credit calls for.
    OTHER = "other"

    @property
    def name(self) -> str:
        """The document's name, as a reader would say it.

        The raw enum value is a machine name -- ``bill_of_lading`` --
        which is not something to put in front of a person. The name
        is what the document is called in a letter of credit.
        """
        return _DOCUMENT_NAMES[self]

    @property
    def article(self) -> str:
        """The word to put in front of the document's name.

        "An invoice", "a bill of lading", "an insurance policy". The
        article depends on how the name starts, not on the name
        itself, so it is worked out from the first sound of the name.
        """
        first_letter = self.name[0].lower()
        if first_letter in "aeiou":
            return "an"
        return "a"


#: What each document is called in a letter of credit. The enum value
#: is a machine name; this is the name a person would use.
_DOCUMENT_NAMES = {
    DocumentKind.INVOICE: "invoice",
    DocumentKind.BILL_OF_LADING: "bill of lading",
    DocumentKind.CERTIFICATE_OF_ORIGIN: "certificate of origin",
    DocumentKind.INSURANCE_POLICY: "insurance policy",
    DocumentKind.PACKING_LIST: "packing list",
    DocumentKind.OTHER: "document",
}


class DiscrepancyKind(str, Enum):
    """What is wrong with the presentation.

    The kinds are not all the same. A missing document is a hole in the
    presentation. A mismatch is a document that says something other
    than what the credit says. The two time-based kinds are separate
    again, because they are about the calendar rather than about the
    paperwork.
    """

    #: A document the credit calls for was not presented.
    MISSING_DOCUMENT = "missing_document"

    #: A document says something other than what the credit says.
    MISMATCH = "mismatch"

    #: The documents were presented after the credit expired.
    EXPIRED = "expired"

    #: The goods shipped after the latest shipment date in the credit.
    LATE_SHIPMENT = "late_shipment"


class Waivable(str, Enum):
    """Whether a discrepancy can be waived, and on what terms.

    This is the judgement the tool exists to make, so it is worth
    being careful about it.
    """

    #: The discrepancy can be waived. The bank may accept the documents
    #: at the applicant's request.
    WAIVABLE = "waivable"

    #: The discrepancy can be waived, but only within a fixed number of
    #: days of the latest shipment date. Past that the bank must
    #: refuse, whatever the applicant says.
    WAIVABLE_WITHIN_LATE_WINDOW = "waivable_within_late_window"

    #: The discrepancy cannot be waived at all.
    NOT_WAIVABLE = "not_waivable"


class Resolution(str, Enum):
    """What the business did, or should do, about a discrepancy."""

    #: Present the documents as they are. There is nothing wrong with
    #: them, so the bank will pay as the credit says.
    PROCEED = "proceed"

    #: Get the discrepancy waived. The credit is honoured and the
    #: payment stays where the credit says it is.
    WAIVE = "waive"

    #: Pay the goods now. The credit is worthless as a source of
    #: deferred payment.
    PAY_NOW = "pay_now"

    #: Do not present the documents at all. Some credits are worth
    #: more left alone than presented and refused.
    DO_NOT_PRESENT = "do_not_present"


class Severity(str, Enum):
    """How much a credit is worth worrying about."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class Credit:
    """One letter of credit.

    The terms are what the bank will check the documents against.
    """

    #: The business's own reference for the credit.
    credit_number: str

    #: The face value of the credit.
    amount: float

    #: The date the credit expires. Documents must be presented by it.
    expiry: date

    #: The latest date the goods may ship under this credit.
    latest_shipment: date

    #: The documents the credit calls for.
    required_documents: tuple[DocumentKind, ...]

    #: The wording the documents must carry, where the credit says so.
    #: The key is the document, the value is the wording.
    required_wording: dict[DocumentKind, str] = field(default_factory=dict)

    #: The port the goods must ship from, where the credit says so.
    required_port: str | None = None

    #: The description of the goods the credit carries.
    goods_description: str = ""

    #: The days after the latest shipment date within which a late
    #: shipment may still be waived.
    late_shipment_window_days: int = 21


@dataclass(frozen=True, slots=True)
class PresentedDocument:
    """One document the business is presenting.

    This is what is actually in the folder, as opposed to what the
    credit calls for.
    """

    #: The kind of document this is.
    kind: DocumentKind

    #: The date the document is dated. A document dated after the
    #: latest shipment date is a late-shipped document.
    dated_on: date | None = None

    #: The wording the document carries, where it carries any.
    wording: str = ""

    #: The port the document says the goods shipped from.
    port: str | None = None

    #: The amount the document says, where it says one.
    amount: float | None = None


@dataclass(frozen=True, slots=True)
class Presentation:
    """The documents as presented, on one credit.

    This is the folder the bank is about to look at.
    """

    #: The credit the documents are presented under.
    credit: Credit

    #: The documents in the folder.
    documents: tuple[PresentedDocument, ...]

    #: The date the documents are presented.
    presented_on: date

    #: The date the goods actually shipped.
    shipped_on: date | None = None

    def document_for(self, kind: DocumentKind) -> PresentedDocument | None:
        """The document of this kind in the folder, if there is one."""
        for document in self.documents:
            if document.kind is kind:
                return document
        return None


@dataclass(frozen=True, slots=True)
class Policy:
    """The business's own assumptions.

    These are the numbers the business sets, not the numbers the law
    sets, and they are the numbers the report is written against.
    """

    #: What the business earns on the money while it is waiting for
    #: the credit to be honoured. A rate rather than a figure, because
    #: the business earns this on whatever money it is holding.
    financing_rate: float = 0.08

    #: What the bank charges for handling a presentation that has a
    #: discrepancy on it.
    discrepancy_fee: float = 750.0

    #: What the bank charges for a request to waive a discrepancy.
    waiver_fee: float = 400.0

    #: How many days the bank takes to deal with a waiver request, on
    #: top of the days the discrepancy itself costs.
    waiver_delay_days: int = 5

    #: How many days the bank takes to pay a clean presentation, from
    #: the day the documents are presented.
    payment_days: int = 90

    #: The value bands the severity is cut at.
    critical_value: float = 500_000.0
    high_value: float = 200_000.0
    medium_value: float = 50_000.0

    #: The date the review is done as at.
    as_at: date | None = None


@dataclass(frozen=True, slots=True)
class Book:
    """The presentations and the policy they are judged against."""

    presentations: tuple[Presentation, ...]
    policy: Policy = field(default_factory=Policy)


@dataclass(frozen=True, slots=True)
class Discrepancy:
    """One thing wrong with a presentation."""

    kind: DiscrepancyKind
    document: DocumentKind | None
    waivable: Waivable
    #: Why the discrepancy is or is not waivable.
    reason_text: str
    #: What the business has to do about it.
    action_text: str
    #: The days between the presentation and the payment falling due,
    #: which is how long the money has been pulled forward for.
    days_pulled_forward: int
    #: The date by which a waiver has to be asked for, where there is
    #: one.
    waiver_deadline: date | None = None


@dataclass(frozen=True, slots=True)
class CreditAssessment:
    """What the tool worked out about one credit."""

    presentation: Presentation
    discrepancies: tuple[Discrepancy, ...]

    #: What the business should do about this credit.
    resolution: Resolution

    #: The money the business loses if it pays now: the cost of the
    #: money pulled forward, plus the bank's charges.
    pay_now_cost: float

    #: The money the business spends if it gets the discrepancies
    #: waived: the bank's waiver charge and the delay in negotiating.
    waiver_cost: float

    #: What the credit is worth.
    severity: Severity

    #: Whether the credit can be presented at all.
    presentable: bool

    @property
    def exposure(self) -> float:
        """What is at stake on this credit.

        This is the money the business loses if it pays now, and it is
        never added to the waiver cost. The two are two ways of
        answering the same question, not two bills.
        """
        return self.pay_now_cost

    @property
    def amount_at_stake(self) -> float:
        """What the reader should weigh this credit by.

        This is the face value of the credit, and it is the face value
        whether or not the credit can be presented.

        It is tempting to use the cost of paying early here instead,
        because that is the number the business is choosing between.
        But that number is a percentage of the credit's value by
        construction -- eight percent of ninety days is about two
        percent -- so it says the same thing about every credit on the
        book and cannot tell a reader which one to open. Worse, it is
        only available at all for a credit that can be presented: on a
        credit the bank will refuse there is no payment to pull
        forward, so the figure would have to be something else, and
        the reader would be comparing two different measures under one
        heading.

        The face value is the one number that means the same thing on
        every credit. The costs are in the credit's own block, and in
        the totals at the top, where they belong.
        """
        return self.presentation.credit.amount

    @property
    def better_to_waive(self) -> bool:
        """Whether getting the discrepancies waived is the cheaper way out.

        This is a comparison of two costs, not a judgement about the
        paperwork. When the credit has expired there is nothing to
        waive, so there is no comparison to make.
        """
        if not self.presentable:
            return False
        if not self.discrepancies:
            return False
        return self.waiver_cost < self.pay_now_cost
