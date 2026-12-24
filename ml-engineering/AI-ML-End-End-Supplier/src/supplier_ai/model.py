"""The domain model for supplier risk, forecasting and text extraction.

Everything downstream — the feature store, the risk model, the
forecaster, the anomaly detector, the document parser and the decision
layer — speaks in terms of the types defined here.

The vocabulary is deliberately the vocabulary of the buying business,
not the vocabulary of a model. A *Supplier* is a company the business
buys from. A *PurchaseOrder* is what was asked for. A *Delivery* is
what turned up. A *SupplierRisk* is the model's opinion about how
likely that supplier is to let the business down in the next quarter.

Two ideas run through the whole package.

**The label is a business event, not a number.** `SupplierRisk.disrupted`
is true when a supplier missed a delivery, shipped defects, or was
placed on credit hold inside the horizon. It is not "low score" and it
is not "below average". A model trained against a label nobody can
act on produces a number nobody can act on.

**Every prediction carries its own uncertainty.** A forecast comes with
an interval. A risk score comes with the evidence behind it. A number
without the reason and the range attached is a number that gets
quoted out of context, and then it is the model's fault.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum


class SupplierCategory(str, Enum):
    """What the supplier supplies.

    The category matters because the risk of being let down is not the
    same in every line of spend. A supplier of machined components
    that arrives late stops a production line; a supplier of stationery
    that arrives late wastes an afternoon.
    """

    RAW_MATERIALS = "raw_materials"
    COMPONENTS = "components"
    PACKAGING = "packaging"
    LOGISTICS = "logistics"
    SERVICES = "services"
    IT_AND_TELECOM = "it_and_telecom"
    FACILITIES = "facilities"
    PROFESSIONAL = "professional"

    @property
    def disruption_cost_multiplier(self) -> float:
        """How much a disruption costs, relative to the spend.

        A missing shipment of raw materials stops the line and burns
        the standing cost of the line. A missing shipment of stationery
        does not. This multiplier is what turns "the delivery was late"
        into "the delivery was late and it cost us this much".
        """

        return {
            "raw_materials": 8.0,
            "components": 5.0,
            "logistics": 3.0,
            "it_and_telecom": 4.0,
            "services": 2.5,
            "professional": 2.0,
            "packaging": 1.2,
            "facilities": 1.0,
        }[self.value]

    @property
    def lead_time_sensitivity(self) -> float:
        """How much a day of lateness hurts this category.

        Raw materials have no buffer: the day is the day. Services
        mostly do not: a day late on a consulting deliverable is a
        conversation, not a stockout.
        """

        return {
            "raw_materials": 1.0,
            "components": 0.8,
            "it_and_telecom": 0.7,
            "logistics": 0.6,
            "services": 0.3,
            "packaging": 0.3,
            "professional": 0.2,
            "facilities": 0.1,
        }[self.value]


class ContractType(str, Enum):
    """The kind of contract the business holds with the supplier."""

    SPOT = "spot"
    FRAMEWORK = "framework"
    ANNUAL = "annual"
    LONG_TERM = "long_term"
    CONSIGNMENT = "consignment"


class SupplierStatus(str, Enum):
    """Where the supplier stands in the relationship.

    A supplier on credit hold is a different question from a supplier
    on probation, and a supplier being onboarded is a different
    question again. The status is an input to the decision, but it is
    never the decision on its own.
    """

    ACTIVE = "active"
    UNDER_REVIEW = "under_review"
    ON_PROBATION = "on_probation"
    CREDIT_HOLD = "credit_hold"
    ONBOARDING = "onboarding"
    DORMANT = "dormant"

    @property
    def is_healthy(self) -> bool:
        return self in (SupplierStatus.ACTIVE, SupplierStatus.ONBOARDING)


@dataclass(frozen=True)
class Supplier:
    """A company the business buys from.

    The static attributes of the relationship. Nothing here changes
    over the life of the record, which is why it is frozen — the
    things that *do* change are the observations, and they live in
    the delivery and invoice history.
    """

    supplier_id: str
    name: str
    category: SupplierCategory
    contract_type: ContractType
    status: SupplierStatus
    country: str
    annual_spend: float
    contract_start: date
    contract_end: date
    payment_terms_days: int
    annual_order_volume: float
    sole_source: bool = False
    currency: str = "USD"

    def contract_tenure_days(self, as_of: date) -> int:
        """Days the contract has been running as of `as_of`."""
        return (as_of - self.contract_start).days

    def months_to_contract_end(self, as_of: date) -> int:
        """Whole months left on the contract.

        Negative when the contract has already expired. A supplier
        whose contract ends next month is a different risk from one
        that runs for another three years, and the difference is not
        visible in the delivery history.
        """
        days = (self.contract_end - as_of).days
        return days // 30

    @property
    def spend_concentration_risk(self) -> bool:
        """Whether the business depends on this supplier.

        A supplier with ten percent of the spend is replaceable. A
        supplier with eighty percent of the spend in a category the
        business cannot make itself is not a supplier, it is a
        dependency.
        """
        return self.sole_source

    def to_row(self) -> dict:
        """A flat dictionary, for writing to a table."""
        return {
            "supplier_id": self.supplier_id,
            "name": self.name,
            "category": self.category.value,
            "contract_type": self.contract_type.value,
            "status": self.status.value,
            "country": self.country,
            "annual_spend": self.annual_spend,
            "contract_start": self.contract_start.isoformat(),
            "contract_end": self.contract_end.isoformat(),
            "payment_terms_days": self.payment_terms_days,
            "annual_order_volume": self.annual_order_volume,
            "sole_source": self.sole_source,
            "currency": self.currency,
        }


@dataclass(frozen=True)
class PurchaseOrder:
    """What the business asked for, and when it asked.

    The order carries the promise: a promised date, a quantity, a
    unit price. Everything the business later complains about is a
    difference between this and what arrived.
    """

    po_id: str
    supplier_id: str
    order_date: date
    promised_date: date
    category: SupplierCategory
    quantity: float
    unit_price: float
    currency: str = "USD"
    line_items: tuple[tuple[str, float], ...] = ()

    @property
    def value(self) -> float:
        """What the order is worth."""
        return self.quantity * self.unit_price

    @property
    def lead_time_days(self) -> int:
        """How long the supplier was given to fulfil the order."""
        return (self.promised_date - self.order_date).days

    def to_row(self) -> dict:
        return {
            "po_id": self.po_id,
            "supplier_id": self.supplier_id,
            "order_date": self.order_date.isoformat(),
            "promised_date": self.promised_date.isoformat(),
            "category": self.category.value,
            "quantity": self.quantity,
            "unit_price": self.unit_price,
            "value": self.value,
            "currency": self.currency,
        }


@dataclass(frozen=True)
class Delivery:
    """What actually turned up.

    A delivery either met the promise or did not. This is the
    observation the whole business is really arguing about, and it is
    the observation that gets remembered: a person remembers the one
    time the supplier let them down, and does not remember the
    ninety-nine times it went well.
    """

    delivery_id: str
    po_id: str
    supplier_id: str
    delivery_date: date
    promised_date: date
    received_quantity: float
    ordered_quantity: float
    defective_units: float
    invoice_id: str | None = None
    notes: str = ""

    @property
    def days_late(self) -> int:
        """Days after the promised date. Negative when early."""
        return (self.delivery_date - self.promised_date).days

    @property
    def is_late(self) -> bool:
        return self.days_late > 0

    @property
    def is_short(self) -> bool:
        """Whether less arrived than was ordered."""
        return self.received_quantity < self.ordered_quantity - 1e-9

    @property
    def shortage_fraction(self) -> float:
        """How much of the order was not delivered."""
        if self.ordered_quantity <= 0:
            return 0.0
        return max(0.0, 1.0 - self.received_quantity / self.ordered_quantity)

    @property
    def defect_rate(self) -> float:
        """Fraction of what arrived that was faulty."""
        if self.received_quantity <= 0:
            return 0.0
        return max(0.0, min(1.0, self.defective_units / self.received_quantity))

    @property
    def is_disrupted(self) -> bool:
        """Whether this delivery counts as a disruption.

        Lateness counts. Short delivery counts. Defects count, but
        only above a floor: a single scratch on a thousand units is
        not a quality failure, and treating it as one puts the
        supplier into the risk bucket for something that happens to
        everybody.
        """
        defect_floor = 0.02
        return self.is_late or self.is_short or self.defect_rate > defect_floor

    def to_row(self) -> dict:
        return {
            "delivery_id": self.delivery_id,
            "po_id": self.po_id,
            "supplier_id": self.supplier_id,
            "delivery_date": self.delivery_date.isoformat(),
            "promised_date": self.promised_date.isoformat(),
            "received_quantity": self.received_quantity,
            "ordered_quantity": self.ordered_quantity,
            "defective_units": self.defective_units,
            "days_late": self.days_late,
            "is_late": self.is_late,
            "is_short": self.is_short,
            "defect_rate": self.defect_rate,
            "is_disrupted": self.is_disrupted,
            "invoice_id": self.invoice_id,
        }


@dataclass(frozen=True)
class Invoice:
    """A bill for what was delivered.

    The invoice is where the three-way match happens: the order, the
    receipt and the bill have to agree. Most of what a finance team
    does is find the ones where they do not.
    """

    invoice_id: str
    supplier_id: str
    invoice_date: date
    due_date: date
    amount: float
    po_id: str | None = None
    currency: str = "USD"
    payment_terms_days: int = 30
    is_paid: bool = True
    days_to_pay: int = 30

    @property
    def is_late_paid(self) -> bool:
        """Whether the invoice was paid after it fell due."""
        return self.days_to_pay > self.payment_terms_days

    @property
    def is_disputed(self) -> bool:
        """Whether the invoice was held back."""
        return not self.is_paid

    def to_row(self) -> dict:
        return {
            "invoice_id": self.invoice_id,
            "supplier_id": self.supplier_id,
            "invoice_date": self.invoice_date.isoformat(),
            "due_date": self.due_date.isoformat(),
            "amount": self.amount,
            "po_id": self.po_id,
            "currency": self.currency,
            "payment_terms_days": self.payment_terms_days,
            "is_paid": self.is_paid,
            "days_to_pay": self.days_to_pay,
        }


@dataclass(frozen=True)
class SupplierRisk:
    """The model's opinion about one supplier, at one point in time.

    `probability` is the calibrated chance that the supplier is
    disrupted inside the horizon. `band` is what the business does
    about it. `evidence` is why — the features that pushed it there,
    which is the part that makes the score arguable.
    """

    supplier_id: str
    supplier_name: str
    as_of: date
    probability: float
    band: RiskBand
    horizon_days: int
    evidence: tuple[str, ...] = ()
    feature_values: dict[str, float] = field(default_factory=dict)
    model_version: str = ""

    @property
    def is_actionable(self) -> bool:
        """Whether the score is high enough to do something about."""
        return self.band is not RiskBand.HEALTHY

    def to_row(self) -> dict:
        return {
            "supplier_id": self.supplier_id,
            "supplier_name": self.supplier_name,
            "as_of": self.as_of.isoformat(),
            "probability": self.probability,
            "band": self.band.value,
            "horizon_days": self.horizon_days,
            "model_version": self.model_version,
        }


class RiskBand(str, Enum):
    """What the risk score means in terms of action.

    The bands come from the policy, not from the distribution of
    scores. If the model happens to put every supplier in one band,
    that is a fact about the book, not a reason to move the boundary.
    """

    HEALTHY = "healthy"
    WATCH = "watch"
    ELEVATED = "elevated"
    CRITICAL = "critical"

    @property
    def rank(self) -> int:
        return {"healthy": 0, "watch": 1, "elevated": 2, "critical": 3}[self.value]

    @property
    def label(self) -> str:
        return {
            "healthy": "HEALTHY",
            "watch": "WATCH",
            "elevated": "ELEVATED",
            "critical": "CRITICAL",
        }[self.value]

    @property
    def description(self) -> str:
        return {
            "healthy": "Performing. Nothing to do.",
            "watch": "Worth watching. Early signal, no action yet.",
            "elevated": "Act now. Intervene before the next order.",
            "critical": "Act immediately. Continuity is at risk.",
        }[self.value]


class Decision(str, Enum):
    """What to actually do about a supplier."""

    CONTINUE = "continue"
    WATCH = "watch"
    ENGAGE = "engage"
    DUAL_SOURCE = "dual_source"
    REPLACE = "replace"
    ESCALATE = "escalate"

    @property
    def label(self) -> str:
        return {
            "continue": "CONTINUE",
            "watch": "WATCH",
            "engage": "ENGAGE",
            "dual_source": "DUAL SOURCE",
            "replace": "REPLACE",
            "escalate": "ESCALATE",
        }[self.value]

    @property
    def is_terminal(self) -> bool:
        """Whether this decision ends the relationship.

        A terminal decision needs a different kind of conversation
        with the supplier than a non-terminal one, and it needs a
        different kind of preparation on the buying side.
        """
        return self in (Decision.REPLACE,)


@dataclass(frozen=True)
class LeadTimeForecast:
    """A prediction about how long a future order will take.

    `p50` is the median. `p90` is the pessimistic bound — the date
    the business should actually plan around. The gap between them is
    the uncertainty, and planning on the median is what produces the
    emergency.
    """

    supplier_id: str
    forecast_date: date
    p50: float
    p10: float
    p90: float
    model_version: str = ""

    @property
    def interval_width(self) -> float:
        """How uncertain the forecast is."""
        return self.p90 - self.p10

    @property
    def coefficient_of_variation(self) -> float:
        """Uncertainty relative to the level."""
        if self.p50 <= 0:
            return 0.0
        return self.interval_width / self.p50

    def to_row(self) -> dict:
        return {
            "supplier_id": self.supplier_id,
            "forecast_date": self.forecast_date.isoformat(),
            "p50": self.p50,
            "p10": self.p10,
            "p90": self.p90,
        }


@dataclass(frozen=True)
class Anomaly:
    """Something that does not look like the supplier's normal.

    The value of an anomaly is entirely in the comparison. "The
    delivery was late" is an observation. "The delivery was late by
    more than any delivery in the last two years" is a finding.
    """

    supplier_id: str
    metric: str
    observed: float
    expected: float
    score: float
    severity: str
    as_of: date
    direction: str = "high"

    @property
    def is_critical(self) -> bool:
        return self.severity == "critical"

    def describe(self) -> str:
        """The finding, in a sentence somebody can act on."""
        word = "above" if self.direction == "high" else "below"
        return (
            f"{self.metric} was {self.observed:.1f}, {word} the expected "
            f"{self.expected:.1f} by {self.score:.1f} standard deviations"
        )

    def to_row(self) -> dict:
        return {
            "supplier_id": self.supplier_id,
            "metric": self.metric,
            "observed": self.observed,
            "expected": self.expected,
            "score": self.score,
            "severity": self.severity,
            "as_of": self.as_of.isoformat(),
            "direction": self.direction,
        }


@dataclass(frozen=True)
class ExtractedField:
    """One field pulled out of a free-text document."""

    name: str
    value: str
    confidence: float
    source_span: str = ""
    method: str = "rule"

    def to_row(self) -> dict:
        return {
            "name": self.name,
            "value": self.value,
            "confidence": self.confidence,
            "method": self.method,
        }


@dataclass(frozen=True)
class ParsedDocument:
    """A structured read of a supplier document.

    `document_type` says what the document is. `fields` says what was
    found. `unresolved` says what was searched for and not found —
    which matters, because a missing field and a field that was never
    looked for are different problems.
    """

    document_id: str
    document_type: str
    supplier_id: str | None
    fields: tuple[ExtractedField, ...]
    raw_text: str
    unresolved: tuple[str, ...] = ()

    def get(self, name: str) -> ExtractedField | None:
        """The field with this name, if it was found."""
        for extracted in self.fields:
            if extracted.name == name:
                return extracted
        return None

    def value(self, name: str, default: str = "") -> str:
        """The value of a field, or a default."""
        found = self.get(name)
        return found.value if found else default

    def to_row(self) -> dict:
        return {
            "document_id": self.document_id,
            "document_type": self.document_type,
            "supplier_id": self.supplier_id,
            "field_count": len(self.fields),
            "unresolved": list(self.unresolved),
        }


@dataclass(frozen=True)
class MatchDiscrepancy:
    """A disagreement between the order, the receipt and the bill.

    Three-way match failures are the oldest problem in procurement
    and the most expensive, because they are found late — after the
    money has left — or not at all.
    """

    kind: str
    severity: str
    description: str
    order_value: float | None = None
    received_value: float | None = None
    invoiced_value: float | None = None
    difference: float = 0.0

    @property
    def is_critical(self) -> bool:
        return self.severity == "critical"

    def to_row(self) -> dict:
        return {
            "kind": self.kind,
            "severity": self.severity,
            "description": self.description,
            "difference": self.difference,
        }


@dataclass(frozen=True)
class MatchResult:
    """The outcome of matching one order against its receipt and bill."""

    po_id: str
    supplier_id: str
    matched: bool
    discrepancies: tuple[MatchDiscrepancy, ...] = ()

    @property
    def has_critical(self) -> bool:
        return any(d.is_critical for d in self.discrepancies)

    @property
    def total_difference(self) -> float:
        """The money in dispute."""
        return sum(abs(d.difference) for d in self.discrepancies)


@dataclass(frozen=True)
class SupplierDecision:
    """The recommendation, with the reasoning attached.

    `reasons` are the findings that drove it, in plain language. A
    recommendation that cannot explain itself gets ignored the first
    time it is wrong, and ignored recommendations do not improve.
    """

    supplier_id: str
    supplier_name: str
    decision: Decision
    risk_probability: float
    band: RiskBand
    reasons: tuple[str, ...]
    exposure: float = 0.0
    confidence: str = "medium"
    model_version: str = ""
    supporting: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class DriftReport:
    """Whether the world has moved away from what the model was built on.

    Population Stability Index, measured per feature and on the
    predictions themselves. This is the leading indicator: it says
    the model has stopped meaning what it meant before the failures
    have had time to arrive.
    """

    as_of: date
    feature_psi: dict[str, float]
    prediction_psi: float
    worst_feature: str
    worst_psi: float
    status: str
    detail: tuple[str, ...] = ()

    @property
    def is_breached(self) -> bool:
        """Whether the model can still be trusted."""
        return self.status != "stable"

    def to_row(self) -> dict:
        return {
            "as_of": self.as_of.isoformat(),
            "prediction_psi": self.prediction_psi,
            "worst_feature": self.worst_feature,
            "worst_psi": self.worst_psi,
            "status": self.status,
        }


def add_days(when: date, days: int) -> date:
    """`when`, shifted by `days`. A named helper because date maths
    shows up in nearly every module and `timedelta(days=...)` repeated
    everywhere obscures what it means."""
    return when + timedelta(days=days)
