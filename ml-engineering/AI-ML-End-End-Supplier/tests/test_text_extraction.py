"""Tests for the document extraction and three-way matching.

The claims tested here are the ones that decide whether this layer is
usable at all.

**A field is either found or it is not.** A parser that returns a
plausible value for a field it did not find is worse than one that
returns nothing, because nothing can be checked and something has to
be trusted.

**A confidence means something.** A field extracted with high
confidence and one extracted with low confidence are not the same
thing, and the pipeline has to be able to tell them apart.

**The money has to add up.** Three-way matching exists to catch
disagreements between what was ordered, what arrived and what was
billed. A matcher that does not find a planted over-billing is
decorative.
"""

from __future__ import annotations

from datetime import date

import pytest

from supplier_ai.model import Delivery, Invoice, PurchaseOrder
from supplier_ai.text_extraction import (
    EXPECTED_FIELDS,
    MONEY_TOLERANCE,
    TRUST_THRESHOLD,
    DocumentParser,
    ModelDocumentParser,
    discrepancy_summary,
    match_book,
    match_three_way,
    parse_with_model,
    render_contract,
    render_delivery_note,
    render_invoice,
)


@pytest.fixture(scope="module")
def parser():
    return DocumentParser()


@pytest.fixture(scope="module")
def invoice_text():
    return render_invoice(
        invoice_number="INV-2026-0042",
        invoice_date=date(2026, 3, 15),
        due_date=date(2026, 4, 14),
        supplier_name="Northwind Industrial Supply",
        total=12_480.55,
        po_reference="PO-000123",
        payment_terms_days=30,
    )


@pytest.fixture(scope="module")
def contract_text():
    return render_contract(
        contract_number="CTR-2026-77",
        supplier_name="Northwind Industrial Supply",
        start_date=date(2026, 1, 1),
        end_date=date(2027, 12, 31),
        payment_terms_days=45,
    )


@pytest.fixture(scope="module")
def delivery_text():
    return render_delivery_note(
        delivery_number="DN-2026-0099",
        delivery_date=date(2026, 3, 20),
        supplier_name="Northwind Industrial Supply",
        po_reference="PO-000123",
        notes="250 units of steel bracket",
    )


class TestExtraction:
    def test_it_finds_the_invoice_number(self, parser, invoice_text):
        result = parser.extract("invoice", invoice_text)
        assert result.value("invoice_number") == "INV-2026-0042"

    def test_it_finds_the_invoice_date(self, parser, invoice_text):
        result = parser.extract("invoice", invoice_text)
        assert "2026" in result.value("invoice_date")

    def test_it_finds_the_total(self, parser, invoice_text):
        result = parser.extract("invoice", invoice_text)
        amount = result.value("total_amount").replace(",", "").replace("$", "")
        assert abs(float(amount) - 12_480.55) < 0.01

    def test_it_finds_the_supplier_name(self, parser, invoice_text):
        result = parser.extract("invoice", invoice_text)
        assert "Northwind" in result.value("supplier_name")

    def test_it_finds_the_po_reference(self, parser, invoice_text):
        result = parser.extract("invoice", invoice_text)
        assert result.value("po_reference") == "PO-000123"

    def test_it_finds_the_contract_fields(self, parser, contract_text):
        result = parser.extract("contract", contract_text)
        assert result.value("contract_number") == "CTR-2026-77"
        assert "Northwind" in result.value("supplier_name")

    def test_it_finds_the_delivery_fields(self, parser, delivery_text):
        result = parser.extract("delivery_note", delivery_text)
        assert result.value("delivery_number") == "DN-2026-0099"
        assert result.value("po_reference") == "PO-000123"

    def test_every_expected_field_is_attempted(self, parser, invoice_text):
        """A field that is searched for and not found is reported.

        This matters: a missing field and a field that was never
        looked for are different problems, and only the first one
        can be fixed by going back to the document.
        """
        result = parser.extract("invoice", invoice_text)
        assert set(result.unresolved) <= set(EXPECTED_FIELDS["invoice"])
        assert set(result.unresolved).isdisjoint({field.name for field in result.fields})

    def test_a_field_that_is_absent_is_unresolved_not_invented(self, parser):
        """The parser must not make up a number that is not there."""
        text = "INVOICE\nInvoice Number: INV-1\n"
        result = parser.extract("invoice", text)

        assert result.value("total_amount") == ""
        assert "total_amount" in result.unresolved

    def test_the_confidence_is_a_probability(self, parser, invoice_text):
        result = parser.extract("invoice", invoice_text)
        for field in result.fields:
            assert 0.0 <= field.confidence <= 1.0

    def test_the_confidence_tracks_the_corroboration(self, parser):
        """A value mentioned once is less certain than a value
        mentioned twice, and the parser has to know the difference.

        The re-scoring lives in the model-backed parser, because
        corroboration is the kind of thing a language model notices
        and a regex does not.
        """
        model_parser = ModelDocumentParser(fallback=parser)
        once = model_parser.extract(
            "invoice", "INVOICE\nInvoice Number: INV-1\nTotal Amount: $500.00\n"
        )
        twice = model_parser.extract(
            "invoice",
            "INVOICE\nInvoice Number: INV-1\nTotal Amount: $500.00\n"
            "Please pay the Total Amount of $500.00 by the due date.\n",
        )
        assert twice.confidence("total_amount") > once.confidence("total_amount")

    def test_a_lone_mention_in_a_long_document_is_discounted(self, parser):
        """One number buried in a page of text is a guess, and the
        confidence has to say so."""
        model_parser = ModelDocumentParser(fallback=parser)
        short = model_parser.extract(
            "invoice", "INVOICE\nInvoice Number: INV-1\nTotal Amount: $500.00\n"
        )
        long = model_parser.extract(
            "invoice",
            "INVOICE\nInvoice Number: INV-1\n"
            + "Terms and conditions apply to this invoice. " * 60
            + "\nTotal Amount: $500.00\n",
        )
        assert long.confidence("total_amount") < short.confidence("total_amount")

    def test_the_trust_threshold_is_meaningful(self, parser, invoice_text):
        result = parser.extract("invoice", invoice_text)
        for field in result.fields:
            assert result.is_trusted(field.name) == (field.confidence >= TRUST_THRESHOLD)

    def test_an_empty_document_extracts_nothing(self, parser):
        result = parser.extract("invoice", "")
        assert len(result.fields) == 0
        assert set(result.unresolved) == set(EXPECTED_FIELDS["invoice"])


class TestModelParser:
    """The model-backed parser has to keep the same contract as the
    rule-backed one. The whole point of the seam is that swapping the
    backend changes nothing downstream."""

    def test_it_produces_the_same_shape(self, parser, invoice_text):
        model_parser = ModelDocumentParser(fallback=parser)
        result = model_parser.extract("invoice", invoice_text)

        assert result.backend != "rules"
        for field in result.fields:
            assert 0.0 <= field.confidence <= 1.0
            assert field.method in {"rule", "model"}

    def test_it_finds_the_same_fields(self, parser, invoice_text):
        model_parser = ModelDocumentParser(fallback=parser)
        rules = parser.extract("invoice", invoice_text)
        model = model_parser.extract("invoice", invoice_text)

        assert {f.name for f in model.fields} == {f.name for f in rules.fields}

    def test_the_values_agree(self, parser, invoice_text):
        model_parser = ModelDocumentParser(fallback=parser)
        rules = parser.extract("invoice", invoice_text)
        model = model_parser.extract("invoice", invoice_text)

        assert model.value("invoice_number") == rules.value("invoice_number")
        assert model.value("po_reference") == rules.value("po_reference")

    def test_parse_with_model_uses_the_given_backend(self, invoice_text):
        result = parse_with_model("invoice", invoice_text)
        assert result.fields
        assert result.value("invoice_number") == "INV-2026-0042"


class TestThreeWayMatch:
    @pytest.fixture
    def order(self):
        return PurchaseOrder(
            po_id="PO-000123",
            supplier_id="SUP-0001",
            order_date=date(2026, 3, 1),
            promised_date=date(2026, 3, 25),
            category="raw_materials",
            quantity=250.0,
            unit_price=50.0,
            line_items=(("Steel bracket", 250.0),),
        )

    @pytest.fixture
    def delivery(self):
        return Delivery(
            delivery_id="DN-2026-0099",
            po_id="PO-000123",
            supplier_id="SUP-0001",
            delivery_date=date(2026, 3, 20),
            promised_date=date(2026, 3, 25),
            ordered_quantity=250.0,
            received_quantity=250.0,
            defective_units=0.0,
        )

    @pytest.fixture
    def invoice(self):
        return Invoice(
            invoice_id="INV-1",
            supplier_id="SUP-0001",
            po_id="PO-000123",
            invoice_date=date(2026, 3, 26),
            due_date=date(2026, 4, 25),
            amount=12_500.0,
        )

    def test_a_clean_match_has_no_discrepancies(self, order, delivery, invoice):
        result = match_three_way(order, delivery, invoice)
        assert result.matched
        assert not result.has_critical

    def test_an_over_billing_is_caught(self, order, delivery):
        """An invoice for more than was ordered is money going out
        that should not."""
        invoice = Invoice(
            invoice_id="INV-1",
            supplier_id="SUP-0001",
            po_id="PO-000123",
            invoice_date=date(2026, 3, 26),
            due_date=date(2026, 4, 25),
            amount=18_750.0,
        )
        result = match_three_way(order, delivery, invoice)

        kinds = {d.kind for d in result.discrepancies}
        assert "over_billed" in kinds
        assert result.total_difference > 0

    def test_a_missing_invoice_is_caught(self, order, delivery):
        result = match_three_way(order, delivery, None)
        kinds = {d.kind for d in result.discrepancies}
        assert kinds, "a missing invoice was not noticed"

    def test_a_missing_delivery_is_caught(self, order, invoice):
        result = match_three_way(order, None, invoice)
        kinds = {d.kind for d in result.discrepancies}
        assert kinds
        assert not result.matched

    def test_a_short_delivery_is_caught(self, order, invoice):
        short = Delivery(
            delivery_id="DN-1",
            po_id="PO-000123",
            supplier_id="SUP-0001",
            delivery_date=date(2026, 3, 20),
            promised_date=date(2026, 3, 25),
            ordered_quantity=250.0,
            received_quantity=150.0,
            defective_units=0.0,
        )
        result = match_three_way(order, short, invoice)
        kinds = {d.kind for d in result.discrepancies}
        assert kinds, "a short delivery was not noticed"

    def test_the_difference_is_the_money_at_stake(self, order, delivery):
        invoice = Invoice(
            invoice_id="INV-1",
            supplier_id="SUP-0001",
            po_id="PO-000123",
            invoice_date=date(2026, 3, 26),
            due_date=date(2026, 4, 25),
            amount=18_750.0,
        )
        result = match_three_way(order, delivery, invoice)
        assert abs(result.total_difference - 6_250.0) < 1.0

    def test_a_tiny_difference_is_not_a_discrepancy(self, order, delivery):
        """Rounding is not a dispute."""
        invoice = Invoice(
            invoice_id="INV-1",
            supplier_id="SUP-0001",
            po_id="PO-000123",
            invoice_date=date(2026, 3, 26),
            due_date=date(2026, 4, 25),
            amount=12_500.0 + 12_500.0 * MONEY_TOLERANCE * 0.5,
        )
        result = match_three_way(order, delivery, invoice)
        assert not result.has_critical


class TestMatchBook:
    def test_it_matches_every_order(self, book):
        results = match_book(book.purchase_orders, book.deliveries, book.invoices)
        assert len(results) == len(book.purchase_orders)

    def test_the_summary_adds_up(self, book):
        results = match_book(book.purchase_orders, book.deliveries, book.invoices)
        summary = discrepancy_summary(results)

        assert not summary.empty
        assert set(summary.columns) >= {
            "po_id",
            "supplier_id",
            "kind",
            "severity",
            "difference",
        }
        assert (summary["difference"] >= 0).all()

    def test_it_finds_real_money_at_stake(self, book):
        """The book has planted discrepancies, so the matcher has to
        find them. A matcher that finds nothing is a matcher that is
        not looking."""
        results = match_book(book.purchase_orders, book.deliveries, book.invoices)
        summary = discrepancy_summary(results)

        assert len(summary) > 0, "no discrepancies in the book"
        assert (summary["severity"] == "critical").sum() > 0, (
            "no critical discrepancies in the book"
        )
        assert summary["difference"].sum() > 0

    def test_the_summary_is_sorted_by_the_money(self, book):
        results = match_book(book.purchase_orders, book.deliveries, book.invoices)
        summary = discrepancy_summary(results)
        differences = summary["difference"].tolist()
        assert differences == sorted(differences, reverse=True)

    def test_every_result_carries_its_supplier(self, book):
        results = match_book(book.purchase_orders, book.deliveries, book.invoices)
        for result in results:
            assert result.supplier_id
            assert result.po_id
