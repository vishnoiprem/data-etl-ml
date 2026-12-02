"""The inputs and the policy.

An import entry declares what a shipment is worth. Customs assesses duty
on the declared value, so a declaration below the real value is not a
paperwork error: it is unpaid duty, and it is the kind of error that is
assessed a penalty when it is found.

This module holds what the tool is given: the invoice, what was declared,
the duty rates, and the policy that says how serious each gap is.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class ValuationBasis(str, Enum):
    """How a value was worked out.

    The bases differ by freight and insurance, so a FOB invoice and a CIF
    declaration are not comparable until one is put on the other's basis.
    """

    CIF = "cif"
    FOB = "fob"
    EXW = "exw"
    OTHER = "other"


class Discrepancy(str, Enum):
    """What kind of gap this entry has."""

    NONE = "none"
    UNDER_DECLARED = "under_declared"
    OVER_DECLARED = "over_declared"
    BASIS_MISMATCH = "basis_mismatch"
    QUANTITY_MISMATCH = "quantity_mismatch"
    LATE = "late"


class Resolution(str, Enum):
    """What the business should do about an entry."""

    CORRECTED = "corrected"
    AMEND_THE_ENTRY = "amend_the_entry"
    REQUEST_AMENDMENT = "request_amendment"
    REASSESS = "reassess"
    LODGE_THE_ENTRY = "lodge_the_entry"
    LATE_LODGEMENT = "late_lodgement"


class Severity(str, Enum):
    """How serious the gap is."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class Charge:
    """One line on the invoice.

    The invoice is the ground truth: it is what the buyer paid and what
    the supplier declared. The entry is what was told to customs.
    """

    #: The invoice's own reference.
    reference: str

    #: What the line is.
    description: str

    #: The quantity bought.
    quantity: float

    #: The price per unit on the invoice.
    unit_price: float

    #: The tariff line the goods were classified under.
    tariff_code: str

    #: The duty rate for that tariff line, as a fraction.
    duty_rate: float

    #: The amount of statutory charges on the line, per unit.
    unit_charges: float = 0.0

    @property
    def invoice_value(self) -> float:
        """What the invoice says the line is worth."""
        return self.quantity * self.unit_price

    @property
    def invoice_charges(self) -> float:
        """The statutory charges on the line."""
        return self.quantity * self.unit_charges


@dataclass(frozen=True, slots=True)
class EntryLine:
    """One line as it was declared to customs."""

    #: The invoice reference this line was declared against.
    reference: str

    #: The quantity declared.
    quantity: float

    #: The value declared for the line.
    declared_value: float

    #: The tariff line declared.
    tariff_code: str

    #: The duty rate of the tariff line that was declared, as a fraction.
    declared_duty_rate: float = 0.0


@dataclass(frozen=True, slots=True)
class Entry:
    """One import entry."""

    #: The entry's own reference.
    entry_number: str

    #: The date the entry was lodged, or None if it has not been.
    lodged_on: date | None

    #: The basis the declared value was worked out on.
    basis: ValuationBasis

    #: The lines on the invoice.
    charges: tuple[Charge, ...]

    #: The lines as declared.
    declared: tuple[EntryLine, ...]

    #: The date the declaration was due by.
    due_on: date | None = None

    #: Whether the entry has been lodged with customs at all.
    lodged: bool = True

    #: Whether customs has already accepted the entry.
    accepted: bool = False

    #: The basis the invoice is priced on.
    invoice_basis: ValuationBasis = ValuationBasis.CIF

    #: The freight on the invoice, on the invoice's basis.
    freight: float = 0.0

    #: The insurance on the invoice, on the invoice's basis.
    insurance: float = 0.0


@dataclass(frozen=True, slots=True)
class Policy:
    """How the business judges a gap.

    These are the settings that change the answer. Everything else is
    arithmetic.
    """

    #: The date the book is assessed as at.
    as_at: date

    #: The tolerance on the declared value, as a fraction. A gap inside
    #: this is not a gap: it is rounding in the invoice.
    value_tolerance: float = 0.02

    #: The tolerance on the declared quantity, as a fraction.
    quantity_tolerance: float = 0.01

    #: The duty shortfall at or above which an entry is critical.
    critical_value: float = 20_000.0

    #: The duty shortfall at or above which an entry is high.
    high_value: float = 5_000.0

    #: The duty shortfall at or above which an entry is medium.
    medium_value: float = 1_000.0

    #: The penalty rate applied to under-declared duty.
    penalty_rate: float = 0.10

    #: The administration cost of amending one entry.
    amendment_cost: float = 250.0

    #: The administration cost per day an entry is late.
    daily_cost: float = 0.0

    #: The rate the currency moved, for converting a foreign invoice.
    exchange_rate: float = 1.0


@dataclass(frozen=True, slots=True)
class EntryAssessment:
    """What is wrong with one entry."""

    #: The entry that was assessed.
    entry: Entry

    #: The invoice value in the reporting currency.
    invoice_value: float

    #: The declared value in the reporting currency.
    declared_value: float

    #: The gap between the two: positive means under-declared.
    value_gap: float

    #: The gap as a fraction of the invoice value.
    value_gap_ratio: float

    #: The duty that should have been paid.
    duty_assessed: float

    #: The duty that was paid.
    duty_paid: float

    #: The duty that was not.
    duty_shortfall: float

    #: The penalty on the shortfall.
    penalty: float

    #: What it costs to put the entry right.
    remedy_cost: float

    #: What kind of gap this is.
    discrepancy: Discrepancy

    #: What to do about it.
    resolution: Resolution

    #: How serious it is.
    severity: Severity

    #: Whether the tariff code on the invoice matches the entry.
    tariff_mismatch: bool = False

    #: Whether the entry is past its due date.
    overdue: bool = False

    #: How many days late the entry is.
    days_overdue: int = 0

    #: The value by which the invoice and the entry disagree once both
    #: have been put on the same basis.
    adjusted_gap: float = 0.0

    #: The quantity by which the invoice and the entry disagree.
    quantity_gap: float = 0.0

    #: The value of the quantity difference: what the goods the entry
    #: did not declare are worth.
    quantity_value_gap: float = 0.0

    #: The duty that would have been assessed on the declared tariff
    #: codes, as opposed to the ones on the invoice.
    duty_at_declared_codes: float = 0.0

    @property
    def facility_id(self) -> str:
        """The entry's reference."""
        return self.entry.entry_number

    @property
    def risk_amount(self) -> float:
        """How much money is behind this entry's problem.

        For an under-declared entry it is the duty that was not paid,
        plus the penalty that goes with it. Where the duty rate does
        not catch the gap — because duty falls on the goods value and
        the gap is in the freight — it is the value gap itself, which
        is what customs queries and what an audit chases.

        For an over-declared entry it is the duty that was overpaid,
        and where no duty is recoverable it is the value that was
        over-declared, because that is cash the business has tied up at
        the border for nothing.
        """
        if self.discrepancy is Discrepancy.NONE:
            return 0.0
        if self.discrepancy is Discrepancy.OVER_DECLARED:
            recoverable = self.duty_paid - self.duty_assessed
            if recoverable > 0.0:
                return recoverable
            return abs(self.adjusted_gap)
        if self.discrepancy is Discrepancy.BASIS_MISMATCH:
            return abs(self.duty_at_declared_codes - self.duty_assessed)
        if self.discrepancy is Discrepancy.QUANTITY_MISMATCH:
            return self.quantity_value_gap
        if self.discrepancy is Discrepancy.LATE:
            return self.remedy_cost
        if self.duty_shortfall > 0.0:
            return self.duty_shortfall + self.penalty
        return abs(self.adjusted_gap)

    @property
    def recoverable(self) -> float:
        """The duty that was overpaid and can be claimed back."""
        if self.discrepancy is Discrepancy.OVER_DECLARED:
            return max(0.0, self.duty_paid - self.duty_assessed)
        return 0.0

    @property
    def value_over_declared(self) -> float:
        """The value that was declared above what the invoice says.

        This is cash tied up at the border. It is not recoverable as
        duty, but it is not the business's money either.
        """
        if self.discrepancy is Discrepancy.OVER_DECLARED:
            return abs(self.adjusted_gap)
        return 0.0
