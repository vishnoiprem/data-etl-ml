"""The inputs and the rules.

A bill of lading is a document that says one set of facts. The
commercial invoice and the packing list say the same facts. When they
do not agree, the cargo does not clear: the bank refuses to pay, or
the terminal holds the container until somebody fixes the paper.

This module holds what the tool is told: the documents, the rules the
bank applies when it checks them, and the tolerances that decide
whether a difference is a difference at all.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum


class DocumentKind(str, Enum):
    """Which document a fact came from."""

    BILL_OF_LADING = "bill_of_lading"
    COMMERCIAL_INVOICE = "commercial_invoice"
    PACKING_LIST = "packing_list"
    HOUSE_BILL = "house_bill"


class FieldKind(str, Enum):
    """Which fact on the documents is being compared.

    Each of these has its own rule. A description that does not match
    is one sort of problem; a quantity that does not match is another,
    and the tolerances only apply to some of them.
    """

    DESCRIPTION = "description"
    QUANTITY = "quantity"
    PACKAGES = "packages"
    WEIGHT = "weight"
    DATE_OF_SHIPMENT = "date_of_shipment"
    PARTIES = "parties"
    INCOTERM = "incoterm"
    PORT_OF_LOADING = "port_of_loading"
    PORT_OF_DISCHARGE = "port_of_discharge"
    FREIGHT_TERMS = "freight_terms"


class Effect(str, Enum):
    """What a discrepancy does to the cargo.

    This is the thing that matters. A discrepancy that will hold the
    cargo is a different kind of problem from one that will only cost
    the paperwork fee, and a tool that says "there is a discrepancy"
    without saying which kind has not told anybody anything they can
    act on.
    """

    #: The cargo is held until the paper is fixed.
    HOLD = "hold"

    #: The bank will not pay until the paper is fixed.
    HOLD_PAYMENT = "hold_payment"

    #: The paper has to be corrected, but nothing stops.
    CORRECT = "correct"

    #: The difference is inside a tolerance, so it is not a
    #: discrepancy at all.
    NOT_A_DISCREPANCY = "not_a_discrepancy"


class Resolution(str, Enum):
    """What has to be done about a discrepancy."""

    NOTHING_TO_DO = "nothing_to_do"
    ASK_THE_CARRIER_TO_AMEND = "ask_the_carrier_to_amend"
    ASK_THE_SHIPPER_TO_AMEND = "ask_the_shipper_to_amend"
    ACCEPT_AND_PROCEED = "accept_and_proceed"
    DISCLOSE_TO_THE_BANK = "disclose_to_the_bank"


class Severity(str, Enum):
    """The band, cut on the consequences."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class Rules:
    """The rules the checking bank applies.

    These are the rules in UCP 600 and the customs rules on the
    quantity and weight tolerances. They are the tool's input, not the
    tool's assumption: a bank that checks under a different set gets a
    different answer.
    """

    #: The percentage the quantity may differ by and still be accepted.
    #: None means no tolerance is available at all.
    quantity_tolerance_pct: float | None

    #: The percentage the weight may differ by and still be accepted.
    #: None means no tolerance is available at all.
    weight_tolerance_pct: float | None

    #: Whether a later date of shipment on the bill is a discrepancy.
    #: A bill dated later than the invoice is a discrepancy. A bill
    #: dated earlier is not, because the earlier date is the one the
    #: bank will pay against.
    later_date_is_discrepancy: bool

    #: Whether the description on the bill has to correspond with the
    #: invoice word for word, or only in substance.
    description_must_correspond: bool

    #: Whether the terms of payment and the Incoterm are checked
    #: together.
    incoterm_must_be_named: bool

    #: The days the bank has to examine the documents.
    examination_days: int

    #: The days the discrepancy has to be corrected before the goods
    #: can be released.
    cure_days: int

    #: The money at which a discrepancy is worth working this week.
    critical_value: float

    #: The money at which a discrepancy has to be worked this month.
    high_value: float

    #: The money at which a discrepancy is worth noting.
    medium_value: float

    #: The cost of asking for an amendment.
    amendment_cost: float

    #: The days a discrepancy has to be put right when the goods have
    #: already sailed. A discrepancy on cargo that is at sea cannot be
    #: fixed before it arrives, so the clock that matters is the one
    #: that starts on the arrival, not the one that starts now.
    cure_days_after_sailing: int = 30


@dataclass(frozen=True, slots=True)
class Value:
    """One fact on one document.

    A value is what the document says. It may be blank: a field that
    the document does not mention at all is not the same as a field
    that says the wrong thing, and the rules treat them differently.
    """

    #: The document the value is on.
    kind: DocumentKind

    #: The fact.
    field: FieldKind

    #: What the document says.
    value: str

    #: Whether the document mentions the fact at all.
    present: bool = True

    @classmethod
    def blank(cls, kind: DocumentKind, field: FieldKind) -> Value:
        """A field the document does not mention."""
        return cls(kind=kind, field=field, value="", present=False)


@dataclass(frozen=True, slots=True)
class Shipment:
    """The documents, put together.

    The bills carry the details of one shipment. This is the set of
    documents the bank is holding.
    """

    #: The shipment's own reference.
    reference: str

    #: The master bill of lading.
    master_bill: tuple[Value, ...]

    #: The house bill, where there is one.
    house_bill: tuple[Value, ...]

    #: The commercial invoice.
    invoice: tuple[Value, ...]

    #: The packing list.
    packing_list: tuple[Value, ...]

    def values(
        self,
        kind: DocumentKind,
        field: FieldKind,
    ) -> Value | None:
        """One fact on one document."""
        for value in self._for(kind):
            if value.field is field:
                return value
        return None

    def _for(self, kind: DocumentKind) -> tuple[Value, ...]:
        """The values on one document."""
        if kind is DocumentKind.BILL_OF_LADING:
            return self.master_bill
        if kind is DocumentKind.HOUSE_BILL:
            return self.house_bill
        if kind is DocumentKind.COMMERCIAL_INVOICE:
            return self.invoice
        return self.packing_list


@dataclass(frozen=True, slots=True)
class Policy:
    """What the business runs on."""

    #: The day the book is read as at.
    as_at: date

    #: The rules the checking bank applies.
    rules: Rules

    #: Whether the goods are already on the water. A discrepancy on a
    #: shipment that has sailed cannot be corrected before it arrives.
    #: A discrepancy on one still at the terminal can.
    shipment_has_sailed: bool

    #: The value of the goods under the bill, used to band the
    #: consequences.
    cargo_value: float


@dataclass(frozen=True, slots=True)
class Discrepancy:
    """One difference between two documents."""

    #: The fact that does not agree.
    field: FieldKind

    #: The document the rule compares from.
    against: DocumentKind

    #: The document it is compared with.
    compared_with: DocumentKind

    #: What the first document says.
    bill_value: str

    #: What the second document says.
    other_value: str

    #: The note on the difference.
    note: str = ""


@dataclass(frozen=True, slots=True)
class DiscrepancyAssessment:
    """What one difference is really worth.

    A difference is not a discrepancy until the rules have been applied
    to it. A quantity three per cent over is not a discrepancy when the
    invoice says the same thing, and it is when the invoice does not.
    The assessment is what the rules said.
    """

    #: The difference.
    discrepancy: Discrepancy

    #: The rules they were read against.
    rules: Rules

    #: Whether the difference is a discrepancy at all.
    is_discrepancy: bool

    #: What the difference does to the cargo.
    effect: Effect

    #: The resolution.
    resolution: Resolution

    #: The band.
    severity: Severity

    #: The money at stake. This is the value of the goods held up,
    #: for a discrepancy that holds, and what it costs to put right
    #: otherwise.
    amount_at_stake: float

    #: The days left to put the discrepancy right.
    days_to_cure: int

    #: Why the rules came out this way. This is the explanation the
    #: reader is given: a difference that is acceptable because it is
    #: inside a tolerance has to say so, or the reader cannot tell the
    #: rules were applied from the rules being overlooked.
    note: str = ""

    @property
    def holds_the_cargo(self) -> bool:
        """Whether the discrepancy stops the cargo moving."""
        return self.effect is Effect.HOLD

    @property
    def blocks_payment(self) -> bool:
        """Whether the discrepancy stops the money moving."""
        return self.effect is Effect.HOLD_PAYMENT
