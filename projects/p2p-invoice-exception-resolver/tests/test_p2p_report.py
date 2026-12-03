"""What the reader sees.

The report is what the tool is for. These tests are about the things
that would mislead a reader: a total that does not say what it
covers, an invoice labelled one way and told to do another, and a
figure that is not available on an invoice where it cannot be.
"""

from __future__ import annotations

import re
from datetime import date

import pytest

from p2p import (
    Action,
    Book,
    ExceptionKind,
    GoodsReceipt,
    Invoice,
    InvoiceLine,
    Payment,
    Policy,
    PurchaseOrder,
    Severity,
    Supplier,
    assess,
    render_book,
    render_invoice,
    render_report,
)

#: The day the book is reviewed as at.
AS_AT = date(2026, 2, 20)

#: The money at the top of the page.
_HEADLINE = re.compile(r"^\s+([\d,]+\.\d\d) is what it costs", re.MULTILINE)

#: One line of the attention list: the invoice, the money, the band.
_ROW = re.compile(r"^\s+(\S+)\s+([\d,]+\.\d\d)\s+(\w+)\s+", re.MULTILINE)


def _headline_total(text: str) -> float:
    """The figure at the top of the page."""
    match = _HEADLINE.search(text)
    assert match is not None, f"no headline total in:\n{text}"
    return float(match.group(1).replace(",", ""))


def _row_money(text: str) -> list[float]:
    """The money on every line of the attention list."""
    attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
    return [
        float(match.group(2).replace(",", ""))
        for match in _ROW.finditer(attention)
    ]


def policy(**overrides: object) -> Policy:
    """The policy, with whatever the test wants changed."""
    settings: dict[str, object] = {
        "price_tolerance_amount": 50.0,
        "price_tolerance_rate": 0.02,
        "chase_cost": 120.0,
        "late_days_grace": 0,
        "critical_value": 40_000.0,
        "high_value": 15_000.0,
        "medium_value": 4_000.0,
        "as_at": AS_AT,
    }
    settings.update(overrides)
    return Policy(**settings)  # type: ignore[arg-type]


def make_supplier(**overrides: object) -> Supplier:
    """A supplier the report tests can vary."""
    settings: dict[str, object] = {
        "supplier_code": "SUP-NOVA",
        "name": "Nova Components Ltd",
        "contract_price": 40.00,
        "contract_tax_rate": 0.20,
        "contract_active": True,
        "discount_rate": 0.0,
        "discount_days": 0,
        "late_penalty_rate": 0.0,
    }
    settings.update(overrides)
    return Supplier(**settings)  # type: ignore[arg-type]


def make_invoice(**overrides: object) -> Invoice:
    """An invoice the report tests can vary."""
    settings: dict[str, object] = {
        "invoice_number": "INV-RPT-0001",
        "supplier_code": "SUP-NOVA",
        "invoice_date": date(2026, 2, 1),
        "due_date": date(2026, 3, 3),
        "received_on": date(2026, 2, 2),
        "po_number": "PO-RPT-0001",
        "tax_rate": 0.20,
        "lines": (InvoiceLine(line_ref="A", quantity=100.0, unit_price=40.00),),
    }
    settings.update(overrides)
    return Invoice(**settings)  # type: ignore[arg-type]


def build_book() -> Book:
    """A book with one of everything."""
    clean = make_invoice(invoice_number="INV-RPT-0001")

    variance = make_invoice(
        invoice_number="INV-RPT-0002",
        lines=(InvoiceLine(line_ref="A", quantity=100.0, unit_price=50.00),),
    )

    duplicate = make_invoice(invoice_number="INV-RPT-0003")

    short = make_invoice(
        invoice_number="INV-RPT-0004",
        lines=(InvoiceLine(line_ref="A", quantity=200.0, unit_price=12.50),),
    )

    credit = make_invoice(invoice_number="CN-RPT-0005", is_credit_note=True)

    return Book(
        invoices=(clean, variance, duplicate, short, credit),
        suppliers=(make_supplier(),),
        purchase_orders=(
            PurchaseOrder(
                po_number="PO-RPT-0001",
                supplier_code="SUP-NOVA",
                lines=(
                    InvoiceLine(line_ref="A", quantity=100.0, unit_price=40.00),
                ),
            ),
            PurchaseOrder(
                po_number="PO-RPT-0004",
                supplier_code="SUP-NOVA",
                lines=(
                    InvoiceLine(line_ref="A", quantity=200.0, unit_price=12.50),
                ),
            ),
        ),
        goods_receipts=(
            GoodsReceipt(
                po_number="PO-RPT-0001",
                received_on=date(2026, 1, 20),
                lines=(
                    InvoiceLine(line_ref="A", quantity=100.0, unit_price=40.00),
                ),
            ),
            GoodsReceipt(
                po_number="PO-RPT-0004",
                received_on=date(2026, 1, 20),
                lines=(
                    InvoiceLine(line_ref="A", quantity=150.0, unit_price=12.50),
                ),
            ),
        ),
        payments=(
            Payment(
                invoice_number="INV-RPT-0003",
                paid_on=date(2026, 2, 5),
                amount=4_800.00,
            ),
        ),
        policy=policy(),
    )


class TestTheHeadline:
    """The top of the page."""

    def test_it_counts_the_invoices(self):
        assessments = assess(build_book())
        text = render_book(assessments)
        assert f"{len(assessments)} invoices in the book" in text

    def test_it_counts_the_clean_invoices(self):
        assessments = assess(build_book())
        clean = sum(1 for a in assessments if a.is_clean)
        text = render_book(assessments)
        assert f"{clean} of them are clean" in text

    def test_it_counts_the_invoices_that_need_holding(self):
        assessments = assess(build_book())
        hold = sum(1 for a in assessments if a.action is Action.HOLD)
        text = render_book(assessments)
        assert f"{hold} of them need the payment held" in text

    def test_the_totals_say_how_many_invoices_they_cover(self):
        """A total without a population is a number the reader has to
        guess at.

        The totals are about the invoices with exceptions on them, and
        the report says how many those are.
        """
        assessments = assess(build_book())
        covered = sum(
            1 for a in assessments if a.exceptions and not a.invoice.is_credit_note
        )
        text = render_book(assessments)
        assert f"the {covered} invoices with exceptions on them alone" in text
        assert f"the same {covered} invoices" in text

    def test_the_two_totals_are_about_the_same_invoices(self):
        """The smaller one must not be smaller because it left
        invoices out.
        """
        assessments = assess(build_book())
        covered = sum(
            1 for a in assessments if a.exceptions and not a.invoice.is_credit_note
        )
        text = render_book(assessments)
        lines = [line for line in text.splitlines() if "is what it costs" in line]
        assert len(lines) == 1
        assert f"the {covered} invoices" in lines[0]
        recover = [
            line for line in text.splitlines() if "can be got back" in line
        ]
        assert len(recover) == 1
        assert f"the same {covered} invoices" in recover[0]

    def test_the_discount_is_kept_out_of_the_exposure_total(self):
        """A reader who added the two together would be counting the
        same money twice.
        """
        text = render_book(assess(build_book()))
        assert "of discount is still on the table" in text

    def test_the_headline_is_the_sum_of_the_money_on_the_rows(self):
        """A reader adds up the rows and compares them with the top.

        If the figure at the top is not the sum of the figures down
        the page, then one of the two is wrong and the reader has no
        way of telling which. The figure at the top is the money at
        stake, so every row has to carry the money at stake and not
        the value of the invoice.
        """
        assessments = assess(build_book())
        text = render_book(assessments)

        headline = _headline_total(text)
        rows = _row_money(text)
        assert headline == pytest.approx(sum(rows))
        assert headline == pytest.approx(
            sum(
                assessment.amount_at_stake
                for assessment in assessments
                if assessment.exceptions and not assessment.invoice.is_credit_note
            )
        )

    def test_it_names_the_worst_severity(self):
        text = render_book(assess(build_book()))
        assert "the worst of them is medium" in text

    def test_it_lists_the_exceptions_it_found(self):
        text = render_book(assess(build_book()))
        assert "the exceptions on the book are:" in text

    def test_the_breakdown_names_each_kind_and_how_many(self):
        """The reader is told what was found, not just how much.

        A headline that says "11,000 is at stake" without saying what
        the money is at stake on is a number the reader has to take
        on trust.
        """
        text = render_book(assess(build_book()))
        breakdown = text.split("the exceptions on the book are:")[1].splitlines()[0]
        assert "price_variance" in breakdown
        assert "duplicate" in breakdown
        assert "short_receipt" in breakdown
        assert "credit_note" in breakdown
        assert "1 price_variance" in breakdown


class TestTheAttentionList:
    """The invoices the reader should open."""

    def test_it_lists_the_invoices_with_exceptions(self):
        text = render_book(assess(build_book()))
        assert "INV-RPT-0002" in text
        assert "INV-RPT-0003" in text

    def test_it_does_not_list_the_clean_invoices(self):
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "INV-RPT-0001" not in attention

    def test_the_figure_beside_an_invoice_is_the_money_at_stake(self):
        """One measure on every invoice.

        The money at stake is the same figure the severity is cut
        from, so the reader is not comparing a number with a band
        that was worked out from something else.
        """
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "4,800.00" in attention

    def test_it_says_what_to_do_about_each_invoice(self):
        text = render_book(assess(build_book()))
        assert "get the money back" in text
        assert "hold the payment" in text
        assert "ask for a credit note" in text

    def test_the_invoices_are_in_the_worst_first(self):
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        positions = [
            attention.index("INV-RPT-0003"),
            attention.index("INV-RPT-0002"),
        ]
        assert positions == sorted(positions)


class TestWhatToDo:
    """The instructions."""

    def test_it_gives_the_reason_and_the_action(self):
        text = render_book(assess(build_book()))
        assert "WHAT TO DO" in text
        assert text.count("WHAT TO DO        ") >= 2

    def test_it_explains_the_duplicate(self):
        text = render_book(assess(build_book()))
        assert "already paid" in text

    def test_it_explains_the_short_receipt(self):
        text = render_book(assess(build_book()))
        assert "never received" in text


class TestTheInvoiceBlock:
    """One invoice's own block."""

    def _block(self, invoice_number: str) -> list[str]:
        assessments = assess(build_book())
        for assessment in assessments:
            if assessment.invoice.invoice_number == invoice_number:
                return render_invoice(assessment, policy())
        raise AssertionError(f"no invoice {invoice_number}")

    def test_it_shows_the_amount_and_the_dates(self):
        block = self._block("INV-RPT-0001")
        text = "\n".join(block)
        assert "4,800.00" in text
        assert "2026-03-03" in text
        assert "2026-02-01" in text

    def test_it_says_what_to_do(self):
        block = self._block("INV-RPT-0002")
        text = "\n".join(block)
        assert "verdict          ask for a credit note" in text

    def test_it_shows_the_money_at_stake(self):
        """The same figure the headline uses for this invoice."""
        block = self._block("INV-RPT-0003")
        text = "\n".join(block)
        assert "money at stake   4,800.00" in text

    def test_a_clean_invoice_shows_no_money_at_stake(self):
        """No cost for nothing wrong."""
        block = self._block("INV-RPT-0001")
        text = "\n".join(block)
        assert "money at stake   0.00" in text

    def test_a_clean_invoice_says_it_has_no_exceptions(self):
        block = self._block("INV-RPT-0001")
        text = "\n".join(block)
        assert "exception           none" in text

    def test_an_invoice_with_exceptions_lists_them(self):
        block = self._block("INV-RPT-0002")
        text = "\n".join(block)
        assert "exception           price_variance" in text

    def test_a_credit_note_says_it_is_a_credit_note(self):
        block = self._block("CN-RPT-0005")
        text = "\n".join(block)
        assert "exception           credit_note" in text
        assert "verdict          apply it as a credit" in text

    def test_an_invoice_with_no_discount_says_none(self):
        """A figure that is not available is not printed."""
        block = self._block("INV-RPT-0001")
        text = "\n".join(block)
        assert "discount         none" in text


class TestTheWholeReport:
    """The whole page."""

    def test_it_has_every_heading(self):
        text = render_report(assess(build_book()), policy())
        for heading in (
            "P2P INVOICE EXCEPTION RESOLVER",
            "WHAT NEEDS ATTENTION",
            "WHAT TO DO",
            "WHAT THE EXCEPTIONS MEAN",
            "WHAT THE SEVERITIES MEAN",
            "THE INVOICES",
        ):
            assert heading in text

    def test_it_explains_every_kind_of_exception(self):
        text = render_report(assess(build_book()), policy())
        for kind in (
            "price_variance",
            "short_receipt",
            "duplicate",
            "past_due",
            "discount_missed",
            "no_po",
            "no_contract",
            "wrong_tax",
            "credit_note",
        ):
            assert kind in text

    def test_it_explains_every_severity(self):
        text = render_report(assess(build_book()), policy())
        for severity in ("critical", "high", "medium", "low", "none"):
            assert severity in text

    def test_every_invoice_gets_a_block(self):
        text = render_report(assess(build_book()), policy())
        for number in (
            "INV-RPT-0001",
            "INV-RPT-0002",
            "INV-RPT-0003",
            "INV-RPT-0004",
            "CN-RPT-0005",
        ):
            assert number in text

    def test_an_empty_book_does_not_crash(self):
        text = render_report(assess(Book(invoices=(), policy=policy())), policy())
        assert "0 invoices in the book" in text
