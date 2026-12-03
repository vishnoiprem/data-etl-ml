#!/usr/bin/env python3
"""The demo.

A book of invoices, and the report on them. The README quotes this
output word for word.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from p2p import (  # noqa: E402
    Action,
    Book,
    GoodsReceipt,
    Invoice,
    InvoiceLine,
    Payment,
    Policy,
    PurchaseOrder,
    Supplier,
    assess,
    render_report,
)


def build_book() -> Book:
    """The book the demo reports on."""
    policy = Policy(
        price_tolerance_amount=50.0,
        price_tolerance_rate=0.02,
        chase_cost=120.0,
        late_days_grace=0,
        critical_value=40_000.0,
        high_value=15_000.0,
        medium_value=4_000.0,
        as_at=date(2026, 2, 20),
    )

    suppliers = (
        # A supplier with a live contract, a 2% early payment discount
        # inside 10 days, and a penalty rate for late payment.
        Supplier(
            supplier_code="SUP-NOVA",
            name="Nova Components Ltd",
            contract_price=40.00,
            contract_tax_rate=0.20,
            contract_active=True,
            discount_rate=0.02,
            discount_days=10,
            late_penalty_rate=0.08,
        ),
        # A supplier on a live contract at 12.50 a unit.
        Supplier(
            supplier_code="SUP-KESTREL",
            name="Kestrel Industrial Supplies",
            contract_price=12.50,
            contract_tax_rate=0.20,
            contract_active=True,
            discount_rate=0.0,
            discount_days=0,
            late_penalty_rate=0.0,
        ),
        # A supplier whose contract has run out. There is no price to
        # check against any more.
        Supplier(
            supplier_code="SUP-WELD",
            name="Weld & Sons Fabrication",
            contract_price=88.00,
            contract_tax_rate=0.20,
            contract_active=False,
            discount_rate=0.0,
            discount_days=0,
            late_penalty_rate=0.0,
        ),
        # A supplier with no contract at all.
        Supplier(
            supplier_code="SUP-HALDEN",
            name="Halden Trading",
            contract_price=None,
            contract_tax_rate=None,
            contract_active=False,
            discount_rate=0.0,
            discount_days=0,
            late_penalty_rate=0.0,
        ),
        # A supplier with a contract but no early payment discount.
        Supplier(
            supplier_code="SUP-ORIEL",
            name="Oriel Packaging",
            contract_price=3.75,
            contract_tax_rate=0.20,
            contract_active=True,
            discount_rate=0.0,
            discount_days=0,
            late_penalty_rate=0.0,
        ),
        # A supplier with a very low contract price. This is where the
        # two tolerances disagree, because on a cheap item a small
        # difference a unit is a large share of the price.
        Supplier(
            supplier_code="SUP-BRAMBLE",
            name="Bramble Fasteners",
            contract_price=1.00,
            contract_tax_rate=0.20,
            contract_active=True,
            discount_rate=0.0,
            discount_days=0,
            late_penalty_rate=0.0,
        ),
    )

    purchase_orders = (
        PurchaseOrder(
            po_number="PO-2026-0114",
            supplier_code="SUP-NOVA",
            lines=(
                InvoiceLine(line_ref="NOVA-A", quantity=100.0, unit_price=40.00),
                InvoiceLine(line_ref="NOVA-B", quantity=40.0, unit_price=40.00),
            ),
        ),
        PurchaseOrder(
            po_number="PO-2026-0187",
            supplier_code="SUP-NOVA",
            lines=(
                InvoiceLine(line_ref="NOVA-C", quantity=250.0, unit_price=40.00),
            ),
        ),
        PurchaseOrder(
            po_number="PO-2026-0203",
            supplier_code="SUP-KESTREL",
            lines=(
                InvoiceLine(line_ref="KES-1", quantity=200.0, unit_price=12.50),
            ),
        ),
        PurchaseOrder(
            po_number="PO-2026-0221",
            supplier_code="SUP-ORIEL",
            lines=(
                InvoiceLine(line_ref="ORI-1", quantity=1000.0, unit_price=3.75),
                InvoiceLine(line_ref="ORI-2", quantity=500.0, unit_price=3.75),
            ),
        ),
        PurchaseOrder(
            po_number="PO-2026-0244",
            supplier_code="SUP-WELD",
            lines=(
                InvoiceLine(line_ref="WLD-1", quantity=20.0, unit_price=88.00),
            ),
        ),
        PurchaseOrder(
            po_number="PO-2026-0261",
            supplier_code="SUP-BRAMBLE",
            lines=(
                InvoiceLine(line_ref="BRA-1", quantity=500.0, unit_price=1.00),
                InvoiceLine(line_ref="BRA-2", quantity=500.0, unit_price=1.00),
            ),
        ),
    )

    goods_receipts = (
        GoodsReceipt(
            po_number="PO-2026-0114",
            received_on=date(2026, 1, 20),
            lines=(
                InvoiceLine(line_ref="NOVA-A", quantity=100.0, unit_price=40.00),
                InvoiceLine(line_ref="NOVA-B", quantity=40.0, unit_price=40.00),
            ),
        ),
        GoodsReceipt(
            po_number="PO-2026-0187",
            received_on=date(2026, 2, 3),
            lines=(
                InvoiceLine(line_ref="NOVA-C", quantity=250.0, unit_price=40.00),
            ),
        ),
        GoodsReceipt(
            po_number="PO-2026-0203",
            received_on=date(2026, 1, 28),
            lines=(
                InvoiceLine(line_ref="KES-1", quantity=150.0, unit_price=12.50),
            ),
        ),
        GoodsReceipt(
            po_number="PO-2026-0221",
            received_on=date(2026, 2, 11),
            lines=(
                InvoiceLine(line_ref="ORI-1", quantity=1000.0, unit_price=3.75),
                InvoiceLine(line_ref="ORI-2", quantity=500.0, unit_price=3.75),
            ),
        ),
        GoodsReceipt(
            po_number="PO-2026-0244",
            received_on=date(2026, 2, 4),
            lines=(
                InvoiceLine(line_ref="WLD-1", quantity=20.0, unit_price=88.00),
            ),
        ),
        GoodsReceipt(
            po_number="PO-2026-0261",
            received_on=date(2026, 2, 17),
            lines=(
                InvoiceLine(line_ref="BRA-1", quantity=500.0, unit_price=1.00),
                InvoiceLine(line_ref="BRA-2", quantity=500.0, unit_price=1.00),
            ),
        ),
    )

    invoices = (
        # Clean. The price is the contract price, the goods arrived in
        # full, and the invoice is inside its payment date.
        Invoice(
            invoice_number="INV-2026-9001",
            supplier_code="SUP-NOVA",
            invoice_date=date(2026, 1, 22),
            due_date=date(2026, 2, 21),
            received_on=date(2026, 1, 23),
            po_number="PO-2026-0114",
            tax_rate=0.20,
            lines=(
                InvoiceLine(line_ref="NOVA-A", quantity=100.0, unit_price=40.00),
                InvoiceLine(line_ref="NOVA-B", quantity=40.0, unit_price=40.00),
            ),
        ),
        # A large price variance. Nova billed 46.50 a unit against the
        # contract price of 40.00, on a line of 250 units that all
        # arrived. The money is on the units that differ.
        Invoice(
            invoice_number="INV-2026-9002",
            supplier_code="SUP-NOVA",
            invoice_date=date(2026, 2, 5),
            due_date=date(2026, 3, 7),
            received_on=date(2026, 2, 6),
            po_number="PO-2026-0187",
            tax_rate=0.20,
            lines=(
                InvoiceLine(line_ref="NOVA-C", quantity=250.0, unit_price=46.50),
            ),
        ),
        # A duplicate. The same invoice was paid on 2026-02-12, and it
        # has come round again. The exposure is the recovery, not the
        # invoice value.
        #
        # It is dated 2026-02-10, so the 2% early payment discount runs
        # to 2026-02-20 and the review is on 2026-02-20: the discount is
        # still live. This is the case that matters -- the invoice is
        # both already paid and still carrying a discount worth having,
        # and the tool must say one thing about it, not two.
        Invoice(
            invoice_number="INV-2026-9003",
            supplier_code="SUP-NOVA",
            invoice_date=date(2026, 2, 10),
            due_date=date(2026, 3, 12),
            received_on=date(2026, 2, 11),
            po_number="PO-2026-0114",
            tax_rate=0.20,
            lines=(
                InvoiceLine(line_ref="NOVA-A", quantity=100.0, unit_price=40.00),
            ),
        ),
        # A short receipt. Kestrel billed 200 units and only 150
        # arrived. The unit price is the contract price, so there is no
        # price variance here at all -- the two must not both charge
        # for the same money.
        Invoice(
            invoice_number="INV-2026-9004",
            supplier_code="SUP-KESTREL",
            invoice_date=date(2026, 2, 2),
            due_date=date(2026, 3, 4),
            received_on=date(2026, 2, 3),
            po_number="PO-2026-0203",
            tax_rate=0.20,
            lines=(
                InvoiceLine(line_ref="KES-1", quantity=200.0, unit_price=12.50),
            ),
        ),
        # Past due, and the early payment discount has gone with it.
        # The invoice was dated 2026-01-05 and the discount had to be
        # taken by 2026-01-15, so the discount is already lost.
        Invoice(
            invoice_number="INV-2026-9005",
            supplier_code="SUP-NOVA",
            invoice_date=date(2026, 1, 5),
            due_date=date(2026, 2, 4),
            received_on=date(2026, 1, 6),
            po_number="PO-2026-0114",
            tax_rate=0.20,
            lines=(
                InvoiceLine(line_ref="NOVA-A", quantity=50.0, unit_price=40.00),
            ),
        ),
        # Still inside the discount window. Dated 2026-02-14, so the
        # discount runs to 2026-02-24 and the review is on 2026-02-20.
        # The discount is money waiting to be saved, not money lost.
        Invoice(
            invoice_number="INV-2026-9006",
            supplier_code="SUP-NOVA",
            invoice_date=date(2026, 2, 14),
            due_date=date(2026, 3, 16),
            received_on=date(2026, 2, 16),
            po_number="PO-2026-0187",
            tax_rate=0.20,
            lines=(
                InvoiceLine(line_ref="NOVA-C", quantity=30.0, unit_price=40.00),
            ),
        ),
        # A tax error. Oriel's contract fixes the tax at 20% and the
        # invoice applies 5%.
        Invoice(
            invoice_number="INV-2026-9007",
            supplier_code="SUP-ORIEL",
            invoice_date=date(2026, 2, 12),
            due_date=date(2026, 3, 14),
            received_on=date(2026, 2, 13),
            po_number="PO-2026-0221",
            tax_rate=0.05,
            lines=(
                InvoiceLine(line_ref="ORI-1", quantity=1000.0, unit_price=3.75),
            ),
        ),
        # The two tolerances disagree, and the allowance settles it.
        # The agreed price is 1.00 a unit and the invoice bills 1.10.
        # That is ten percent, which is five times the two percent
        # tolerance, so the percentage rule says this is a variance.
        # But the excess over the tolerance is only 0.08 a unit, which
        # is 40.00 across the line, and the fifty pound allowance
        # covers the rounding. So it is filed clean. If the allowance
        # had been a second test that the variance had to pass as
        # well, this invoice would have been queried -- and if the
        # allowance had not existed at all, ten percent on a cheap
        # item would never be caught.
        Invoice(
            invoice_number="INV-2026-9008",
            supplier_code="SUP-BRAMBLE",
            invoice_date=date(2026, 2, 16),
            due_date=date(2026, 3, 18),
            received_on=date(2026, 2, 17),
            po_number="PO-2026-0261",
            tax_rate=0.20,
            lines=(
                InvoiceLine(line_ref="BRA-1", quantity=500.0, unit_price=1.10),
            ),
        ),
        # The same disagreement, but the other way round, and the
        # allowance cannot rescue it. The agreed price is 1.00 a unit
        # and the invoice bills 1.30. That is thirty percent, and the
        # excess over the two percent tolerance is 0.28 a unit, which
        # is 140.00 across the line. The fifty pound allowance does
        # not cover that, so this one is queried.
        Invoice(
            invoice_number="INV-2026-9009",
            supplier_code="SUP-BRAMBLE",
            invoice_date=date(2026, 2, 16),
            due_date=date(2026, 3, 18),
            received_on=date(2026, 2, 17),
            po_number="PO-2026-0261",
            tax_rate=0.20,
            lines=(
                InvoiceLine(line_ref="BRA-2", quantity=500.0, unit_price=1.30),
            ),
        ),
        # No purchase order. The invoice names one the business has no
        # record of, so there is nothing to check it against.
        Invoice(
            invoice_number="INV-2026-9010",
            supplier_code="SUP-NOVA",
            invoice_date=date(2026, 2, 9),
            due_date=date(2026, 3, 11),
            received_on=date(2026, 2, 10),
            po_number="PO-2026-0999",
            tax_rate=0.20,
            lines=(
                InvoiceLine(line_ref="NOVA-X", quantity=10.0, unit_price=40.00),
            ),
        ),
        # No contract. Halden has no contract price at all, so there is
        # no agreed price for anything they invoice, even though there
        # is a purchase order behind it.
        Invoice(
            invoice_number="INV-2026-9011",
            supplier_code="SUP-HALDEN",
            invoice_date=date(2026, 2, 10),
            due_date=date(2026, 3, 12),
            received_on=date(2026, 2, 11),
            po_number="PO-2026-0114",
            tax_rate=0.20,
            lines=(
                InvoiceLine(line_ref="NOVA-A", quantity=5.0, unit_price=39.00),
            ),
        ),
        # The supplier's contract has run out. The purchase order is
        # still there, so the price can be read off the order, but the
        # business holds no live contract with them.
        Invoice(
            invoice_number="INV-2026-9012",
            supplier_code="SUP-WELD",
            invoice_date=date(2026, 2, 6),
            due_date=date(2026, 3, 8),
            received_on=date(2026, 2, 6),
            po_number="PO-2026-0244",
            tax_rate=0.20,
            lines=(
                InvoiceLine(line_ref="WLD-1", quantity=20.0, unit_price=88.00),
            ),
        ),
        # A credit note, not an invoice to pay.
        Invoice(
            invoice_number="CN-2026-0121",
            supplier_code="SUP-NOVA",
            invoice_date=date(2026, 2, 13),
            due_date=date(2026, 2, 13),
            received_on=date(2026, 2, 13),
            po_number="PO-2026-0187",
            tax_rate=0.20,
            is_credit_note=True,
            lines=(
                InvoiceLine(line_ref="NOVA-C", quantity=10.0, unit_price=40.00),
            ),
        ),
    )

    payments = (
        Payment(
            invoice_number="INV-2026-9003",
            paid_on=date(2026, 2, 12),
            amount=4_800.00,
        ),
    )

    return Book(
        invoices=invoices,
        suppliers=suppliers,
        purchase_orders=purchase_orders,
        goods_receipts=goods_receipts,
        payments=payments,
        policy=policy,
    )


def main() -> int:
    """Print the report."""
    book = build_book()
    assessments = assess(book)
    print(render_report(assessments, book.policy))
    return 0


if __name__ == "__main__":
    sys.exit(main())
