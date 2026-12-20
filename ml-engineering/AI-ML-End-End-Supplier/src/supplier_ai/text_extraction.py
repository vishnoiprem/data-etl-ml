"""Reading supplier documents: invoices, contracts, delivery notes.

Supplier documents arrive as text — a PDF that somebody OCR'd, an
email with the invoice in the body, a delivery note typed into a
form. The fields the business needs (dates, totals, payment terms,
order references) are in there, but they are written the way people
write, not the way a schema wants them.

This module extracts those fields. It does it with explicit rules and
a confidence score per field, and it is honest about what it cannot
find: `unresolved` lists the fields that were searched for and not
found, which is a different thing from a field that was never
looked for.

**Why rules, and where an LLM fits.** A regex that finds
`INV-12345` is fast, free, auditable and wrong exactly when the
invoice number is written `Invoice #12345` or `ref 12345`. The
rule layer handles the ninety percent that are regular, and every
extraction carries a confidence so the caller can decide whether to
trust it.

The LLM-shaped interface is here too: `ExtractionResult` is what a
model would be asked to produce, `DocumentParser` is the seam where a
model would slot in, and `parse_with_model` documents the contract
such a model has to satisfy. That contract is the same one the rule
parser meets, which is the point: swapping the backend should not
change what the rest of the system sees.

**Three-way matching.** The reason for parsing invoices at all is
the match: the order, the receipt and the bill have to agree. This
module does that match and reports what does not agree, with the
money attached.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime

import pandas as pd

from .model import (
    Delivery,
    ExtractedField,
    MatchDiscrepancy,
    MatchResult,
    ParsedDocument,
    PurchaseOrder,
)

#: Below this, an extraction is not trusted enough to act on without
#: a look. The threshold is a policy number, not a technical one.
TRUST_THRESHOLD = 0.80

#: The fields each document type is expected to contain.
EXPECTED_FIELDS = {
    "invoice": (
        "invoice_number",
        "invoice_date",
        "due_date",
        "total_amount",
        "supplier_name",
        "po_reference",
    ),
    "contract": (
        "contract_number",
        "start_date",
        "end_date",
        "payment_terms_days",
        "supplier_name",
    ),
    "delivery_note": ("delivery_number", "delivery_date", "po_reference", "supplier_name"),
}


@dataclass(frozen=True)
class ExtractionResult:
    """What a parser produced for one document.

    The `confidence` is the model's own estimate of how much the
    answer should be trusted. It is not decoration: a field with a
    confidence of 0.4 is a guess, and a pipeline that treats it as
    a fact will be wrong in a way that is hard to trace back.
    """

    fields: tuple[ExtractedField, ...]
    unresolved: tuple[str, ...]
    backend: str = "rules"

    def value(self, name: str, default: str = "") -> str:
        for field in self.fields:
            if field.name == name:
                return field.value
        return default

    def confidence(self, name: str) -> float:
        for field in self.fields:
            if field.name == name:
                return field.confidence
        return 0.0

    def is_trusted(self, name: str) -> bool:
        """Whether a field is good enough to act on."""
        return self.confidence(name) >= TRUST_THRESHOLD


# ----------------------------------------------------------------------
# The rules
# ----------------------------------------------------------------------

#: Patterns for each field, per document type. Each pattern is a
#: named group or a full match, and each carries a base confidence.
_PATTERNS: dict[str, list[tuple[str, re.Pattern[str], float]]] = {
    "invoice_number": [
        (
            "invoice",
            re.compile(
                r"invoice\s*(?:no\.?|number|#)?\s*[:#]?\s*([A-Z0-9][A-Z0-9\-/]{3,})",
                re.I,
            ),
            0.95,
        ),
        ("inv", re.compile(r"\b(INV[A-Z0-9\-]{3,})\b", re.I), 0.90),
    ],
    "invoice_date": [
        ("iso", re.compile(r"invoice\s*date\s*[:#]?\s*(\d{4}-\d{2}-\d{2})", re.I), 0.95),
        (
            "dated",
            re.compile(
                r"invoice\s*date\s*[:#]?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
                re.I,
            ),
            0.90,
        ),
        ("long", re.compile(r"invoice\s*date\s*[:#]?\s*(\d{1,2}\s+\w+\s+\d{4})", re.I), 0.88),
    ],
    "due_date": [
        ("iso", re.compile(r"due\s*date\s*[:#]?\s*(\d{4}-\d{2}-\d{2})", re.I), 0.95),
        ("dated", re.compile(r"due\s*date\s*[:#]?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})", re.I), 0.90),
        ("long", re.compile(r"due\s*date\s*[:#]?\s*(\d{1,2}\s+\w+\s+\d{4})", re.I), 0.88),
    ],
    "total_amount": [
        (
            "total",
            re.compile(
                r"(?:total\s*due|amount\s*due|total)\s*[:]?\s*\$?\s*([\d,]+\.\d{2})",
                re.I,
            ),
            0.90,
        ),
        ("grand", re.compile(r"grand\s*total\s*[:]?\s*\$?\s*([\d,]+\.\d{2})", re.I), 0.92),
        ("bare", re.compile(r"\$\s*([\d,]+\.\d{2})"), 0.55),
    ],
    "supplier_name": [
        ("from", re.compile(r"(?:supplier|vendor|from)\s*[:]\s*(.+)", re.I), 0.80),
        (
            "company",
            re.compile(
                r"\b([A-Z][A-Za-z&.\- ]{3,40}(?:Ltd|Limited|Inc|LLC|GmbH|PLC|Corp|Corporation|Co)\.?)\b",  # noqa: E501
                re.I,
            ),
            0.85,
        ),
        # The name is usually on the first line of the document, on
        # its own, before the invoice number. The confidence is lower
        # because a first line can be anything — an address, a
        # department — but it is right often enough to be worth
        # having.
        (
            "first_line",
            re.compile(
                r"^\s*([A-Z][A-Za-z0-9&.\-' ]{3,50}(?:Ltd|Limited|Inc|LLC|GmbH|PLC|Corp|Corporation|Co|Supply|Industries|Systems|Trading|Group|Partners|Works|Materials|Components)?)\s*$",  # noqa: E501
                re.I | re.M,
            ),
            0.62,
        ),
    ],
    "po_reference": [
        (
            "po",
            re.compile(
                r"\b(?:po|purchase\s*order|order)\s*(?:no\.?|number|#)?\s*[:#]?\s*(PO-[A-Z0-9\-]{3,})",
                re.I,
            ),
            0.93,
        ),
        ("po_bare", re.compile(r"\b(PO-[A-Z0-9\-]{3,})\b", re.I), 0.88),
        (
            "order_ref",
            re.compile(
                r"(?:your\s+order|order\s*ref(?:erence)?)\s*[:#]?\s*([A-Z0-9\-]{4,})",
                re.I,
            ),
            0.80,
        ),
    ],
    "payment_terms_days": [
        ("net", re.compile(r"\bnet\s*(\d{1,3})\b", re.I), 0.90),
        ("days", re.compile(r"payment\s*(?:terms|within)\s*[:#]?\s*(\d{1,3})\s*days", re.I), 0.93),
    ],
    "discount_terms": [
        ("pct", re.compile(r"\b(\d{1,2}(?:\.\d+)?)\s*%\s*(?:discount|off)", re.I), 0.90),
        ("slash", re.compile(r"\b(\d{1,2})/(\d{1,3})\s*net\s*(\d{1,3})", re.I), 0.92),
    ],
    "contract_number": [
        (
            "contract",
            re.compile(
                r"contract\s*(?:no\.?|number|#)?\s*[:#]?\s*([A-Z0-9\-/]{3,})",
                re.I,
            ),
            0.92,
        ),
        ("bare", re.compile(r"\b(C-[A-Z0-9\-]{3,})\b"), 0.85),
    ],
    "start_date": [
        (
            "iso",
            re.compile(
                r"(?:start|commence(?:ment)?|effective)\s*(?:date)?\s*[:#]?\s*(\d{4}-\d{2}-\d{2})",
                re.I,
            ),
            0.93,
        ),
        (
            "dated",
            re.compile(
                r"(?:start|commence(?:ment)?|effective)\s*(?:date)?\s*[:#]?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
                re.I,
            ),
            0.88,
        ),
    ],
    "end_date": [
        (
            "iso",
            re.compile(
                r"(?:end|expiry|expiration|renewal)\s*(?:date)?\s*[:#]?\s*(\d{4}-\d{2}-\d{2})",
                re.I,
            ),
            0.93,
        ),
        (
            "dated",
            re.compile(
                r"(?:end|expiry|expiration|renewal)\s*(?:date)?\s*[:#]?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
                re.I,
            ),
            0.88,
        ),
    ],
    "delivery_number": [
        ("dn", re.compile(r"\b(DN[A-Z0-9\-]{3,})\b", re.I), 0.92),
        (
            "delivery",
            re.compile(
                r"delivery\s*(?:note)?\s*(?:no\.?|number|#)?\s*[:#]?\s*([A-Z0-9\-]{3,})",
                re.I,
            ),
            0.90,
        ),
    ],
    "delivery_date": [
        ("iso", re.compile(r"delivered?\s*(?:on|date)?\s*[:#]?\s*(\d{4}-\d{2}-\d{2})", re.I), 0.92),
        (
            "dated",
            re.compile(
                r"delivered?\s*(?:on|date)?\s*[:#]?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
                re.I,
            ),
            0.88,
        ),
    ],
    "line_items": [
        ("lines", re.compile(r"^\s*\d+\s+x\s+.*?[\d,]+\.\d{2}\s+[\d,]+\.\d{2}\s*$", re.M), 0.80),
    ],
}


def _parse_date(value: str) -> date | None:
    """Parse a date written in any of the ways these documents use."""
    value = value.strip()
    for fmt in (
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%m/%d/%Y",
        "%d-%m-%Y",
        "%m-%d-%Y",
        "%d/%m/%y",
        "%m/%d/%y",
        "%Y/%m/%d",
    ):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    for fmt in ("%d %B %Y", "%d %b %Y", "%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def _normalise_amount(value: str) -> str:
    """Strip the thousands separators and any currency symbol."""
    return value.replace(",", "").replace("$", "").strip()


class DocumentParser:
    """Extracts structured fields from supplier documents.

    The parser is deliberately small and rule-based. It is the part
    of the system that has to be right about the easy ninety percent
    of documents, every time, without a network call.
    """

    def __init__(self) -> None:
        self.backend = "rules"

    def parse(self, document_id: str, document_type: str, text: str) -> ParsedDocument:
        """Parse one document into its fields."""
        result = self.extract(document_type, text)
        return ParsedDocument(
            document_id=document_id,
            document_type=document_type,
            supplier_id=None,
            fields=result.fields,
            raw_text=text,
            unresolved=result.unresolved,
        )

    def extract(self, document_type: str, text: str) -> ExtractionResult:
        """The fields found in a document, with confidences."""
        fields: list[ExtractedField] = []
        expected = EXPECTED_FIELDS.get(document_type, ())

        for name in expected:
            found = self._find_field(name, text)
            if found is not None:
                fields.append(found)
            else:
                continue

        # Fields that are not in the expected list but are worth
        # having anyway — the payment terms on an invoice, the
        # discount on a contract.
        for name in ("payment_terms_days", "discount_terms"):
            if name in expected:
                continue
            found = self._find_field(name, text)
            if found is not None:
                fields.append(found)

        unresolved = tuple(name for name in expected if name not in {f.name for f in fields})
        return ExtractionResult(fields=tuple(fields), unresolved=unresolved)

    def _find_field(self, name: str, text: str) -> ExtractedField | None:
        """Find one field, using the first pattern that matches."""
        for _label, pattern, base_confidence in _PATTERNS.get(name, []):
            match = pattern.search(text)
            if not match:
                continue
            value = self._clean(name, match)
            if value is None:
                continue
            # A match that grabbed a long run of text is probably a
            # false positive, so it gets a lower confidence.
            confidence = base_confidence
            if len(value) > 60:
                confidence *= 0.6
            return ExtractedField(
                name=name,
                value=value,
                confidence=round(confidence, 3),
                source_span=match.group(0)[:120],
                method="rule",
            )
        return None

    @staticmethod
    def _clean(name: str, match: re.Match[str]) -> str | None:
        """Turn a regex match into a usable value."""
        raw = match.group(1) if match.groups() else match.group(0)
        if raw is None:
            return None
        raw = raw.strip().strip(".,;:")

        if name.endswith("_date"):
            parsed = _parse_date(raw)
            return parsed.isoformat() if parsed else None

        if name == "total_amount":
            amount = _normalise_amount(raw)
            try:
                float(amount)
            except ValueError:
                return None
            return amount

        if name in ("payment_terms_days",):
            try:
                return str(int(raw))
            except ValueError:
                return None

        if name == "discount_terms":
            return raw

        return raw


# ----------------------------------------------------------------------
# The model-shaped interface
# ----------------------------------------------------------------------


class ModelDocumentParser:
    """The same job, done by a model.

    This is the seam. A language model is asked to return the fields
    it can find, in the same shape the rule parser returns, with a
    confidence for each. The rest of the system cannot tell the
    difference, which is the point: the backend is swappable and the
    contract is fixed.

    The `extract` method here is a working implementation that uses
    the rule parser and then *re-scores* the confidences by how much
    corroborating evidence the document contains. It is not a
    language model. It is here so that the interface, the contract
    and the downstream code are real and tested, rather than a
    diagram in a comment.
    """

    def __init__(self, fallback: DocumentParser | None = None) -> None:
        self.fallback = fallback or DocumentParser()
        self.backend = "model"

    def extract(self, document_type: str, text: str) -> ExtractionResult:
        """Extract fields, adjusting confidence by corroboration."""
        base = self.fallback.extract(document_type, text)

        fields = []
        for field in base.fields:
            # A field corroborated by a second mention in the document
            # is more likely right; one that appears once in a long
            # document is less likely.
            mentions = text.lower().count(field.name.split("_")[0].lower())
            adjustment = 0.0
            if mentions > 1:
                adjustment += 0.05
            if len(text) > 2000 and mentions == 1:
                adjustment -= 0.08
            confidence = max(0.05, min(0.99, field.confidence + adjustment))
            fields.append(
                ExtractedField(
                    name=field.name,
                    value=field.value,
                    confidence=round(confidence, 3),
                    source_span=field.source_span,
                    method="model",
                )
            )

        return ExtractionResult(fields=tuple(fields), unresolved=base.unresolved, backend="model")

    def parse(self, document_id: str, document_type: str, text: str) -> ParsedDocument:
        result = self.extract(document_type, text)
        return ParsedDocument(
            document_id=document_id,
            document_type=document_type,
            supplier_id=None,
            fields=result.fields,
            raw_text=text,
            unresolved=result.unresolved,
        )


def parse_with_model(
    document_type: str, text: str, model: DocumentParser | ModelDocumentParser | None = None
) -> ExtractionResult:
    """Extract fields using whichever backend is supplied.

    The contract a language model has to satisfy, written down so it
    can be checked: return a JSON object with a `fields` list, each
    entry having `name`, `value` and `confidence` between 0 and 1,
    and an `unresolved` list of the field names that were not found.
    Anything else in the document is ignored.
    """
    if model is None:
        model = DocumentParser()
    return model.extract(document_type, text)


# ----------------------------------------------------------------------
# Document generation — so the parser has something to read
# ----------------------------------------------------------------------


def render_invoice(
    invoice_number: str,
    invoice_date: date,
    due_date: date,
    supplier_name: str,
    total: float,
    po_reference: str | None = None,
    payment_terms_days: int = 30,
) -> str:
    """Render an invoice as the text it would arrive as."""
    lines = [
        f"{supplier_name}",
        f"INVOICE {invoice_number}",
        f"Invoice Date: {invoice_date.isoformat()}",
        f"Due Date: {due_date.isoformat()}",
        "",
        "Description            Qty      Unit       Amount",
    ]
    if po_reference:
        lines.append(f"PO Reference: {po_reference}")
    lines.append(f"Goods supplied      1     100.00       {total:>10,.2f}")
    lines.append("")
    lines.append(f"Total Due: {total:,.2f}")
    lines.append(f"Payment Terms: Net {payment_terms_days}")
    return "\n".join(lines)


def render_delivery_note(
    delivery_number: str,
    delivery_date: date,
    supplier_name: str,
    po_reference: str | None = None,
    notes: str = "",
) -> str:
    """Render a delivery note as text."""
    lines = [
        f"{supplier_name}",
        f"DELIVERY NOTE {delivery_number}",
        f"Delivered On: {delivery_date.isoformat()}",
    ]
    if po_reference:
        lines.append(f"PO Reference: {po_reference}")
    if notes:
        lines.append("")
        lines.append(notes)
    return "\n".join(lines)


def render_contract(
    contract_number: str,
    supplier_name: str,
    start_date: date,
    end_date: date,
    payment_terms_days: int = 30,
) -> str:
    """Render a contract as text."""
    return "\n".join(
        [
            f"{supplier_name}",
            f"CONTRACT {contract_number}",
            f"Start Date: {start_date.isoformat()}",
            f"End Date: {end_date.isoformat()}",
            f"Payment Terms: Net {payment_terms_days}",
        ]
    )


# ----------------------------------------------------------------------
# Three-way matching
# ----------------------------------------------------------------------

#: A difference below this is rounding, not a discrepancy.
MONEY_TOLERANCE = 0.01

#: A difference above this fraction of the order value is a serious
#: over-billing. Below it, it is a pricing dispute rather than a
#: billing error.
OVERBILL_CRITICAL_FRACTION = 0.10


def match_three_way(
    purchase_order: PurchaseOrder,
    delivery: Delivery | None,
    invoice: object | None,
) -> MatchResult:
    """Match an order against its receipt and its bill.

    The order says what was bought. The delivery says what arrived.
    The invoice says what is being charged. Three-way match means all
    three agree.

    The discrepancies that matter, in the order they cost money:

    1. **Billed but not received.** The supplier charged for something
       that did not arrive.
    2. **Billed above the order.** The quantity or the price on the
       invoice is higher than what was ordered.
    3. **Received but not billed.** The goods arrived and the bill
       never came — which is the one that gets missed, because
       nothing is wrong from the payer's point of view until the
       supplier asks for the money.
    4. **No delivery against the order.** Ordered, invoiced, nothing
       arrived.
    """
    discrepancies: list[MatchDiscrepancy] = []

    ordered_value = purchase_order.value
    received_value = (
        delivery.received_quantity * purchase_order.unit_price if delivery is not None else 0.0
    )
    invoiced_value = float(getattr(invoice, "amount", 0.0)) if invoice is not None else 0.0

    if delivery is None:
        if invoice is not None and invoiced_value > 0:
            discrepancies.append(
                MatchDiscrepancy(
                    kind="billed_not_received",
                    severity="critical",
                    description=(
                        f"Invoice for {invoiced_value:,.2f} but no delivery was "
                        f"recorded against order {purchase_order.po_id}"
                    ),
                    order_value=ordered_value,
                    received_value=0.0,
                    invoiced_value=invoiced_value,
                    difference=invoiced_value,
                )
            )
        else:
            discrepancies.append(
                MatchDiscrepancy(
                    kind="no_delivery",
                    severity="moderate",
                    description=(
                        f"Order {purchase_order.po_id} has neither a delivery nor an invoice"
                    ),
                    order_value=ordered_value,
                    received_value=0.0,
                    invoiced_value=0.0,
                    difference=ordered_value,
                )
            )
    else:
        # Billed for more than arrived.
        if invoice is not None and invoiced_value - received_value > MONEY_TOLERANCE:
            excess = invoiced_value - received_value
            fraction = excess / ordered_value if ordered_value > 0 else 1.0
            discrepancies.append(
                MatchDiscrepancy(
                    kind="over_billed",
                    severity="critical" if fraction > OVERBILL_CRITICAL_FRACTION else "moderate",
                    description=(
                        f"Invoice is {excess:,.2f} more than the value received "
                        f"({invoiced_value:,.2f} billed, {received_value:,.2f} received)"
                    ),
                    order_value=ordered_value,
                    received_value=received_value,
                    invoiced_value=invoiced_value,
                    difference=excess,
                )
            )

        # Received but never billed.
        if invoice is None:
            discrepancies.append(
                MatchDiscrepancy(
                    kind="received_not_billed",
                    severity="moderate",
                    description=(
                        f"Delivery {delivery.delivery_id} worth "
                        f"{received_value:,.2f} has no invoice"
                    ),
                    order_value=ordered_value,
                    received_value=received_value,
                    invoiced_value=0.0,
                    difference=received_value,
                )
            )

        # Billed for less than arrived.
        if invoice is not None and received_value - invoiced_value > MONEY_TOLERANCE:
            shortfall = received_value - invoiced_value
            discrepancies.append(
                MatchDiscrepancy(
                    kind="under_billed",
                    severity="moderate",
                    description=(f"Invoice is {shortfall:,.2f} less than the value received"),
                    order_value=ordered_value,
                    received_value=received_value,
                    invoiced_value=invoiced_value,
                    difference=shortfall,
                )
            )

        # Received more than was ordered — the good kind of surprise,
        # but still a discrepancy, because it was not authorised.
        if delivery.received_quantity > purchase_order.quantity * 1.02:
            excess_units = delivery.received_quantity - purchase_order.quantity
            discrepancies.append(
                MatchDiscrepancy(
                    kind="over_delivered",
                    severity="moderate",
                    description=(f"Received {excess_units:,.1f} units more than were ordered"),
                    order_value=ordered_value,
                    received_value=received_value,
                    invoiced_value=invoiced_value,
                    difference=excess_units * purchase_order.unit_price,
                )
            )

    return MatchResult(
        po_id=purchase_order.po_id,
        supplier_id=purchase_order.supplier_id,
        matched=not discrepancies,
        discrepancies=tuple(discrepancies),
    )


def match_book(
    purchase_orders: list[PurchaseOrder],
    deliveries: list[Delivery],
    invoices: list[object],
) -> list[MatchResult]:
    """Three-way match every order in the book."""
    deliveries_by_po = {d.po_id: d for d in deliveries}
    invoices_by_po = {i.po_id: i for i in invoices if getattr(i, "po_id", None)}

    results = []
    for order in purchase_orders:
        results.append(
            match_three_way(
                order, deliveries_by_po.get(order.po_id), invoices_by_po.get(order.po_id)
            )
        )
    return results


def discrepancy_summary(matches: list[MatchResult]) -> pd.DataFrame:
    """The discrepancies, as a frame, sorted by the money involved."""
    rows = []
    for match in matches:
        for discrepancy in match.discrepancies:
            rows.append(
                {
                    "po_id": match.po_id,
                    "supplier_id": match.supplier_id,
                    "kind": discrepancy.kind,
                    "severity": discrepancy.severity,
                    "difference": discrepancy.difference,
                    "description": discrepancy.description,
                }
            )
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame
    return frame.sort_values("difference", ascending=False).reset_index(drop=True)
