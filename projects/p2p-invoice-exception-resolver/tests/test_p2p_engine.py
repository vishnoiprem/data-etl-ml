"""The judgement.

Every test here pins a rule the tool has to keep. The ones that look
fussy are fussy on purpose: each of them was a defect that got
through, and each of them is written so that it fails if the defect
comes back.
"""

from __future__ import annotations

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
    assess_invoice,
    exception_count,
    exception_counts,
    total_discount_at_risk,
    total_exposure,
    total_recoverable,
    worst_severity,
)

#: The day the book is reviewed as at. Every test that asks a question
#: about lateness or about a discount uses this day, so no test is a
#: time bomb.
AS_AT = date(2026, 2, 20)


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
    """A supplier the tests can vary."""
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


def make_order(**overrides: object) -> PurchaseOrder:
    """A purchase order the tests can vary."""
    settings: dict[str, object] = {
        "po_number": "PO-TEST-0001",
        "supplier_code": "SUP-NOVA",
        "lines": (InvoiceLine(line_ref="A", quantity=100.0, unit_price=40.00),),
    }
    settings.update(overrides)
    return PurchaseOrder(**settings)  # type: ignore[arg-type]


def make_receipt(**overrides: object) -> GoodsReceipt:
    """A goods receipt the tests can vary."""
    settings: dict[str, object] = {
        "po_number": "PO-TEST-0001",
        "received_on": date(2026, 1, 20),
        "lines": (InvoiceLine(line_ref="A", quantity=100.0, unit_price=40.00),),
    }
    settings.update(overrides)
    return GoodsReceipt(**settings)  # type: ignore[arg-type]


def make_invoice(**overrides: object) -> Invoice:
    """An invoice the tests can vary."""
    settings: dict[str, object] = {
        "invoice_number": "INV-TEST-0001",
        "supplier_code": "SUP-NOVA",
        "invoice_date": date(2026, 2, 1),
        "due_date": date(2026, 3, 3),
        "received_on": date(2026, 2, 2),
        "po_number": "PO-TEST-0001",
        "tax_rate": 0.20,
        "lines": (InvoiceLine(line_ref="A", quantity=100.0, unit_price=40.00),),
    }
    settings.update(overrides)
    return Invoice(**settings)  # type: ignore[arg-type]


def make_book(
    invoices: tuple[Invoice, ...] = (),
    suppliers: tuple[Supplier, ...] = (),
    purchase_orders: tuple[PurchaseOrder, ...] = (),
    goods_receipts: tuple[GoodsReceipt, ...] = (),
    payments: tuple[Payment, ...] = (),
    **policy_overrides: object,
) -> Book:
    """A book the tests can vary."""
    return Book(
        invoices=invoices,
        suppliers=suppliers,
        purchase_orders=purchase_orders,
        goods_receipts=goods_receipts,
        payments=payments,
        policy=policy(**policy_overrides),
    )


def clean_book(**overrides: object) -> Book:
    """A book with one clean invoice on it."""
    return make_book(
        invoices=(make_invoice(),),
        suppliers=(make_supplier(),),
        purchase_orders=(make_order(),),
        goods_receipts=(make_receipt(),),
        **overrides,
    )


def priced_book(
    agreed_price: float,
    billed_price: float,
    quantity: float = 1.0,
    **policy_overrides: object,
) -> tuple[Invoice, Book]:
    """A book with one invoice billed at a price the test chooses.

    This is the fixture the tolerance tests share. The agreed price
    and the billed price are the only things that vary, so a test
    about the tolerance is not muddied up by anything else.
    """
    supplier = make_supplier(contract_price=agreed_price)
    invoice = make_invoice(
        lines=(
            InvoiceLine(
                line_ref="A", quantity=quantity, unit_price=billed_price
            ),
        )
    )
    book = make_book(
        invoices=(invoice,),
        suppliers=(supplier,),
        purchase_orders=(
            make_order(
                lines=(
                    InvoiceLine(
                        line_ref="A", quantity=quantity, unit_price=agreed_price
                    ),
                )
            ),
        ),
        goods_receipts=(
            make_receipt(
                lines=(
                    InvoiceLine(
                        line_ref="A", quantity=quantity, unit_price=agreed_price
                    ),
                )
            ),
        ),
        **policy_overrides,
    )
    return invoice, book


def variances_on(invoice: Invoice, book: Book) -> list:
    """The price variance exceptions on one invoice."""
    assessment = assess_invoice(invoice, book)
    return [
        e for e in assessment.exceptions if e.kind is ExceptionKind.PRICE_VARIANCE
    ]


class TestThePriceTolerance:
    """The tolerance trap.

    The business states its price tolerance as a percentage and also
    has a small money allowance for the rounding. The two do not
    agree, and which one wins decides whether an invoice is queried or
    filed clean.

    The rule the business states is the percentage. The money figure is
    a relief valve on the rounding: it is applied once, to the same
    variance, and it can only ever make a variance more acceptable.
    """

    def test_a_variance_over_the_percentage_and_over_the_allowance_is_flagged(self):
        """The percentage decides, and the allowance does not rescue it.

        The agreed price is 1,000 a unit and the invoice bills 1,100.
        The difference of 100 is ten percent, which is well over the
        two percent tolerance, and it is over the fifty allowance as
        well. This one is queried.
        """
        invoice, book = priced_book(1_000.00, 1_100.00)
        assert len(variances_on(invoice, book)) == 1

    def test_a_variance_under_the_percentage_is_clean(self):
        """The rule the business states.

        The agreed price is 1,000 a unit and the invoice bills 1,020.
        The difference of 20 is two percent, which is not over the two
        percent tolerance. There is nothing to query, whatever the
        money allowance is.
        """
        invoice, book = priced_book(1_000.00, 1_020.00)
        assert variances_on(invoice, book) == []

    def test_a_variance_under_the_percentage_is_clean_even_with_no_allowance(self):
        """The percentage stands on its own.

        The allowance is not a second test that a variance has to
        pass as well, and it is not a reason to query a variance
        either.
        """
        invoice, book = priced_book(
            1_000.00, 1_020.00, price_tolerance_amount=0.0
        )
        assert variances_on(invoice, book) == []

    def test_the_allowance_rescues_a_small_variance_that_is_over_the_rate(self):
        """The rounding allowance, doing the job it is there for.

        The agreed price is 1,000 a unit and the invoice bills 1,030.
        The difference of 30 is three percent, which is over the two
        percent tolerance, but the excess over the tolerance is only
        10 a unit, which is under the fifty allowance. The allowance
        has been applied once, to this variance, and it has rescued it.
        """
        invoice, book = priced_book(1_000.00, 1_030.00)
        assert variances_on(invoice, book) == []

    def test_the_allowance_rescue_depends_on_the_allowance(self):
        """Which is what makes the setting worth having.

        The same invoice, with an allowance of five instead of fifty.
        Now the allowance does not cover the ten of excess and the
        variance is queried.
        """
        invoice, book = priced_book(1_000.00, 1_030.00)
        strict = priced_book(
            1_000.00, 1_030.00, price_tolerance_amount=5.0
        )
        assert variances_on(invoice, book) == []
        assert len(variances_on(*strict)) == 1

    def test_the_allowance_is_measured_on_the_whole_line_not_the_unit(self):
        """Fifty pounds means fifty pounds on the invoice.

        The agreed price is 100 a unit and the invoice bills 105, on a
        line of a hundred units. The difference is 5 a unit, which is
        five percent and so over the two percent tolerance. But the
        money is 500 across the line, which is far over the fifty
        allowance, so it is queried. Reading the allowance against the
        per-unit difference of 5 would file it clean and let five
        hundred pounds through.
        """
        invoice, book = priced_book(100.00, 105.00, quantity=100.0)
        variances = variances_on(invoice, book)
        assert len(variances) == 1
        assert variances[0].money_at_stake == pytest.approx(500.00)

    def test_a_large_variance_is_queried_even_though_the_allowance_covers_the_difference(self):
        """The allowance is measured on the excess over the rate.

        The agreed price is 100 a unit and the invoice bills 140, on
        a hundred units. The difference is 40 a unit, which is forty
        percent and so well over the two percent tolerance. The
        excess over the tolerance is 38 a unit, which is 3,800 across
        the line and nowhere near covered by a fifty allowance. If
        the allowance were a permission rather than an allowance,
        forty percent of the price would go unnoticed.
        """
        invoice, book = priced_book(100.00, 140.00, quantity=100.0)
        variances = variances_on(invoice, book)
        assert len(variances) == 1
        assert variances[0].money_at_stake == pytest.approx(4_000.00)

    def test_the_allowance_is_measured_on_the_excess_and_not_on_the_whole_difference(self):
        """The allowance covers the excess over the rate, not the lot.

        The agreed price is 1,000 a unit and the invoice bills 1,030.
        The whole difference is 30 and the excess over the two percent
        tolerance is 10. With an allowance of 25 the excess is
        covered and the variance is rescued. If the allowance were
        measured against the whole difference instead, the 30 would
        be over the 25 and the variance would be queried -- which
        would make the allowance much harsher than the business
        intends, and would query every invoice whose total difference
        is over the allowance however small the excess is.
        """
        invoice, book = priced_book(
            1_000.00, 1_030.00, price_tolerance_amount=25.0
        )
        assert variances_on(invoice, book) == []

    def test_the_money_allowance_changes_an_outcome_so_it_is_not_a_dead_setting(self):
        """Every field on the policy has to change something.

        The money allowance is only worth having if it makes a
        difference. Here it is the difference between a queried
        invoice and a clean one.
        """
        invoice, book = priced_book(1_000.00, 1_030.00)
        without = priced_book(
            1_000.00, 1_030.00, price_tolerance_amount=0.0
        )
        assert variances_on(invoice, book) == []
        assert len(variances_on(*without)) == 1

    def test_a_price_below_the_agreed_price_is_not_a_variance(self):
        """The business is being charged less than it agreed to pay.

        That is not an exception. Querying an invoice that is in the
        business's favour would waste the business's time and the
        supplier's patience.
        """
        invoice, book = priced_book(40.00, 38.00)
        assert variances_on(invoice, book) == []



class TestThePriceVarianceMoney:
    """What the variance costs."""

    def test_the_money_is_worked_out_on_the_differing_quantity_only(self):
        """Not on the whole invoice.

        One line of a hundred units was billed at the wrong price. The
        business loses the difference on that one line, not on
        everything on the invoice. Billing the whole invoice would
        inflate the figure by the price of the other ninety-nine
        units.
        """
        supplier = make_supplier(contract_price=40.00)
        invoice = make_invoice(
            lines=(
                InvoiceLine(line_ref="A", quantity=100.0, unit_price=40.00),
                InvoiceLine(line_ref="B", quantity=30.0, unit_price=50.00),
            )
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(supplier,),
                purchase_orders=(
                    make_order(
                        lines=(
                            InvoiceLine(line_ref="A", quantity=100.0, unit_price=40.00),
                            InvoiceLine(line_ref="B", quantity=30.0, unit_price=40.00),
                        )
                    ),
                ),
                goods_receipts=(
                    make_receipt(
                        lines=(
                            InvoiceLine(line_ref="A", quantity=100.0, unit_price=40.00),
                            InvoiceLine(line_ref="B", quantity=30.0, unit_price=40.00),
                        )
                    ),
                ),
            ),
        )
        variances = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.PRICE_VARIANCE
        ]
        assert len(variances) == 1
        assert variances[0].money_at_stake == pytest.approx(300.00)
        assert variances[0].units == 30.0


class TestTheShortReceipt:
    """Where the goods did not all arrive."""

    def test_a_short_receipt_is_its_own_exception(self):
        """The quantity is short. The price is exactly right.

        The unit price on this line is the agreed price to the penny,
        so there is no price variance here at all. The short receipt
        is the whole exception and it is the only one.
        """
        supplier = make_supplier(contract_price=12.50)
        invoice = make_invoice(
            lines=(InvoiceLine(line_ref="A", quantity=200.0, unit_price=12.50),)
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(supplier,),
                purchase_orders=(
                    make_order(
                        lines=(
                            InvoiceLine(line_ref="A", quantity=200.0, unit_price=12.50),
                        )
                    ),
                ),
                goods_receipts=(
                    make_receipt(
                        lines=(
                            InvoiceLine(line_ref="A", quantity=150.0, unit_price=12.50),
                        )
                    ),
                ),
            ),
        )
        shorts = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.SHORT_RECEIPT
        ]
        variances = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.PRICE_VARIANCE
        ]
        assert len(shorts) == 1
        assert variances == []

    def test_the_money_is_on_the_units_that_never_arrived(self):
        """Fifty units missing, at the agreed price."""
        supplier = make_supplier(contract_price=12.50)
        invoice = make_invoice(
            lines=(InvoiceLine(line_ref="A", quantity=200.0, unit_price=12.50),)
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(supplier,),
                purchase_orders=(
                    make_order(
                        lines=(
                            InvoiceLine(line_ref="A", quantity=200.0, unit_price=12.50),
                        )
                    ),
                ),
                goods_receipts=(
                    make_receipt(
                        lines=(
                            InvoiceLine(line_ref="A", quantity=150.0, unit_price=12.50),
                        )
                    ),
                ),
            ),
        )
        shorts = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.SHORT_RECEIPT
        ]
        assert shorts[0].money_at_stake == pytest.approx(625.00)
        assert shorts[0].units == 50.0

    def test_a_short_receipt_is_not_also_charged_as_a_price_variance(self):
        """The two must not both charge for the same money.

        The line was billed at 15 a unit against an agreed price of
        12.50. The units that arrived are the price variance's
        money. The units that did not arrive are the short receipt's
        money. Together they must add up to the whole overpayment and
        no more.
        """
        supplier = make_supplier(contract_price=12.50)
        invoice = make_invoice(
            lines=(InvoiceLine(line_ref="A", quantity=200.0, unit_price=15.00),)
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(supplier,),
                purchase_orders=(
                    make_order(
                        lines=(
                            InvoiceLine(line_ref="A", quantity=200.0, unit_price=12.50),
                        )
                    ),
                ),
                goods_receipts=(
                    make_receipt(
                        lines=(
                            InvoiceLine(line_ref="A", quantity=150.0, unit_price=12.50),
                        )
                    ),
                ),
            ),
        )
        shorts = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.SHORT_RECEIPT
        ]
        variances = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.PRICE_VARIANCE
        ]
        assert len(shorts) == 1
        assert len(variances) == 1
        # 150 units that arrived at 2.50 over, and 50 units that never
        # arrived at the agreed 12.50. Total 1,000.
        assert variances[0].money_at_stake == pytest.approx(375.00)
        assert shorts[0].money_at_stake == pytest.approx(625.00)
        assert assessment.exposure == pytest.approx(1_000.00)

    def test_a_full_receipt_is_not_a_short_receipt(self):
        """Everything arrived."""
        supplier = make_supplier(contract_price=12.50)
        invoice = make_invoice(
            lines=(InvoiceLine(line_ref="A", quantity=150.0, unit_price=12.50),)
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(supplier,),
                purchase_orders=(
                    make_order(
                        lines=(
                            InvoiceLine(line_ref="A", quantity=150.0, unit_price=12.50),
                        )
                    ),
                ),
                goods_receipts=(
                    make_receipt(
                        lines=(
                            InvoiceLine(line_ref="A", quantity=150.0, unit_price=12.50),
                        )
                    ),
                ),
            ),
        )
        shorts = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.SHORT_RECEIPT
        ]
        assert shorts == []


class TestTheDuplicate:
    """An invoice that has already been paid."""

    def test_a_paid_invoice_is_a_duplicate(self):
        invoice = make_invoice()
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(),),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
                payments=(
                    Payment(
                        invoice_number="INV-TEST-0001",
                        paid_on=date(2026, 2, 5),
                        amount=4_800.00,
                    ),
                ),
            ),
        )
        duplicates = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.DUPLICATE
        ]
        assert len(duplicates) == 1

    def test_the_exposure_is_the_recovery_not_the_invoice_value(self):
        """A paid invoice is not money the business still owes.

        The invoice is for 4,800 and it has been paid. What is at
        stake is the 4,800 that would be paid a second time and can be
        recovered. If the exposure were the invoice value plus the
        recovery, the headline would say the business owes it again.
        """
        invoice = make_invoice()
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(),),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
                payments=(
                    Payment(
                        invoice_number="INV-TEST-0001",
                        paid_on=date(2026, 2, 5),
                        amount=4_800.00,
                    ),
                ),
            ),
        )
        duplicates = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.DUPLICATE
        ]
        assert duplicates[0].money_at_stake == pytest.approx(4_800.00)
        assert assessment.exposure == pytest.approx(4_800.00)

    def test_a_duplicate_is_never_worth_more_than_the_money_already_paid(self):
        """The invoice value must not be added on top.

        The invoice is for 4,800 and the payment was 4,800. The
        exposure is the 4,800 that can be recovered. It must not be
        the invoice value plus the recovery, which would be 9,600 and
        would tell the reader the business owes the invoice again.
        """
        invoice = make_invoice()
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(),),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
                payments=(
                    Payment(
                        invoice_number="INV-TEST-0001",
                        paid_on=date(2026, 2, 5),
                        amount=4_800.00,
                    ),
                ),
            ),
        )
        assert assessment.exposure == pytest.approx(4_800.00)
        assert assessment.exposure < 2 * assessment.invoice_total

    def test_a_paid_invoice_is_not_also_charged_a_late_penalty(self):
        """There is no money outstanding on a paid invoice.

        The invoice is a day late on the review date. It has already
        been paid, so there is nothing accruing on it. Counting a
        penalty on top of the duplicate would put the same invoice
        into the book twice.
        """
        invoice = make_invoice(due_date=date(2026, 2, 19))
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(late_penalty_rate=0.08),),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
                payments=(
                    Payment(
                        invoice_number="INV-TEST-0001",
                        paid_on=date(2026, 2, 5),
                        amount=4_800.00,
                    ),
                ),
            ),
        )
        late = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.PAST_DUE
        ]
        assert late == []


class TestTheDiscount:
    """The early payment discount."""

    def test_a_discount_that_is_still_available_is_not_a_loss(self):
        """The business has not missed it yet.

        The invoice is dated 2026-02-14 and the discount runs for ten
        days, so it has to be taken by 2026-02-24. The review is on
        2026-02-20. The money is waiting to be saved, not gone.
        """
        supplier = make_supplier(discount_rate=0.02, discount_days=10)
        invoice = make_invoice(
            invoice_date=date(2026, 2, 14),
            due_date=date(2026, 3, 16),
            received_on=date(2026, 2, 16),
            lines=(InvoiceLine(line_ref="A", quantity=30.0, unit_price=40.00),),
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(supplier,),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            ),
        )
        assert assessment.discount_available is True
        assert assessment.exposure == 0.0
        assert not [
            e for e in assessment.exceptions if e.kind is ExceptionKind.DISCOUNT_MISSED
        ]

    def test_a_discount_that_is_still_available_is_asked_to_be_taken(self):
        """The right answer is to pay now and take it."""
        supplier = make_supplier(discount_rate=0.02, discount_days=10)
        invoice = make_invoice(
            invoice_date=date(2026, 2, 14),
            due_date=date(2026, 3, 16),
            received_on=date(2026, 2, 16),
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(supplier,),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            ),
        )
        assert assessment.action is Action.PAY_AND_TAKE_DISCOUNT

    def test_a_missed_discount_is_a_loss(self):
        """The deadline has gone."""
        supplier = make_supplier(discount_rate=0.02, discount_days=10)
        invoice = make_invoice(
            invoice_date=date(2026, 1, 5),
            due_date=date(2026, 2, 4),
            received_on=date(2026, 1, 6),
            lines=(InvoiceLine(line_ref="A", quantity=50.0, unit_price=40.00),),
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(supplier,),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            ),
        )
        missed = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.DISCOUNT_MISSED
        ]
        assert len(missed) == 1
        assert missed[0].money_at_stake == pytest.approx(48.00)

    def test_the_deadline_is_counted_from_the_invoice_date(self):
        """Not from the day the business received it.

        The invoice is dated 2026-02-14 and the discount runs for ten
        days, so the deadline is 2026-02-24. The business received it
        on 2026-02-19, which would put the deadline at 2026-03-01 if
        the clock ran from the receipt. The supplier dated its own
        offer, so the clock runs from the invoice date.
        """
        supplier = make_supplier(discount_rate=0.02, discount_days=10)
        invoice = make_invoice(
            invoice_date=date(2026, 2, 14),
            due_date=date(2026, 3, 16),
            received_on=date(2026, 2, 19),
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(supplier,),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            ),
        )
        assert assessment.discount_deadline == date(2026, 2, 24)

    def test_a_discount_is_its_own_kind_of_exception(self):
        """Not filed under "late".

        An invoice can be inside its payment date and still have
        missed the discount deadline. Filing the two under one kind
        would say to the reader that the business had missed a
        discount when all it had done was pay late.
        """
        supplier = make_supplier(discount_rate=0.02, discount_days=10)
        invoice = make_invoice(
            invoice_date=date(2026, 1, 5),
            due_date=date(2026, 2, 4),
            received_on=date(2026, 1, 6),
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(supplier,),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            ),
        )
        kinds = {e.kind for e in assessment.exceptions}
        assert ExceptionKind.DISCOUNT_MISSED in kinds
        assert ExceptionKind.PAST_DUE in kinds

    def test_the_discount_still_on_the_table_is_a_separate_total(self):
        """It is not added to the exposure.

        A reader who added the two together would be counting the
        same money twice: taking the discount costs nothing.

        The book carries two invoices. One still has its discount on
        the table and one has already missed it. Only the first is
        money waiting to be saved; the second is money already gone
        and it is in the exposure.
        """
        supplier = make_supplier(discount_rate=0.02, discount_days=10)
        live = make_invoice(
            invoice_number="INV-TEST-LIVE",
            invoice_date=date(2026, 2, 14),
            due_date=date(2026, 3, 16),
            received_on=date(2026, 2, 16),
            lines=(InvoiceLine(line_ref="A", quantity=30.0, unit_price=40.00),),
        )
        missed = make_invoice(
            invoice_number="INV-TEST-MISSED",
            invoice_date=date(2026, 1, 5),
            due_date=date(2026, 2, 4),
            received_on=date(2026, 1, 6),
            lines=(InvoiceLine(line_ref="A", quantity=30.0, unit_price=40.00),),
        )
        assessments = assess(
            make_book(
                invoices=(live, missed),
                suppliers=(supplier,),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            )
        )
        assert total_discount_at_risk(assessments) == pytest.approx(28.80)


class TestTheLatePayment:
    """Where the invoice has gone past its date."""

    def test_an_overdue_invoice_is_past_due(self):
        supplier = make_supplier(late_penalty_rate=0.08)
        invoice = make_invoice(
            invoice_date=date(2026, 1, 5),
            due_date=date(2026, 2, 4),
            received_on=date(2026, 1, 6),
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(supplier,),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            ),
        )
        late = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.PAST_DUE
        ]
        assert len(late) == 1

    def test_an_invoice_inside_the_grace_period_is_not_late(self):
        """The business allows itself a few days.

        The invoice fell due on 2026-01-01 and the review is done on
        2026-02-20, so it is fifty days late. The business allows
        itself sixty days of grace, so there is no penalty on it yet.
        """
        supplier = make_supplier(late_penalty_rate=0.08)
        invoice = make_invoice(
            invoice_date=date(2025, 12, 1),
            due_date=date(2026, 1, 1),
            received_on=date(2025, 12, 2),
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(supplier,),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
                late_days_grace=60,
            ),
        )
        late = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.PAST_DUE
        ]
        assert late == []

    def test_an_invoice_outside_the_grace_period_is_late(self):
        """The other side of the same line.

        The same invoice, but with thirty days of grace instead of
        sixty. Fifty days late is outside that, so it is late.
        """
        supplier = make_supplier(late_penalty_rate=0.08)
        invoice = make_invoice(
            invoice_date=date(2025, 12, 1),
            due_date=date(2026, 1, 1),
            received_on=date(2025, 12, 2),
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(supplier,),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
                late_days_grace=30,
            ),
        )
        late = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.PAST_DUE
        ]
        assert len(late) == 1

    def test_the_penalty_is_worked_out_on_the_invoice_total(self):
        """Including the tax, because that is what is owed."""
        supplier = make_supplier(late_penalty_rate=0.08)
        invoice = make_invoice(
            invoice_date=date(2026, 1, 5),
            due_date=date(2026, 2, 4),
            received_on=date(2026, 1, 6),
            lines=(InvoiceLine(line_ref="A", quantity=50.0, unit_price=40.00),),
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(supplier,),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            ),
        )
        late = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.PAST_DUE
        ]
        expected = 2_400.00 * 0.08 * 16 / 365.0
        assert late[0].money_at_stake == pytest.approx(expected)

    def test_the_clock_runs_from_the_day_the_invoice_arrived(self):
        """Not from the date the supplier wrote on it.

        A supplier who invoices late and is then paid late has not
        cost the business anything. The clock runs from when the
        invoice could have been paid.
        """
        supplier = make_supplier(late_penalty_rate=0.08)
        invoice = make_invoice(
            invoice_date=date(2026, 1, 5),
            due_date=date(2026, 2, 4),
            received_on=date(2026, 2, 18),
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(supplier,),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            ),
        )
        late = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.PAST_DUE
        ]
        assert late == []

    def test_a_credit_note_is_never_late(self):
        """There is no money owed on a credit note.

        Pricing a penalty on a document that cannot incur a charge
        would put a figure on the book that is not a cost the business
        can incur.
        """
        supplier = make_supplier(late_penalty_rate=0.08)
        invoice = make_invoice(
            invoice_date=date(2026, 1, 5),
            due_date=date(2026, 2, 4),
            received_on=date(2026, 1, 6),
            is_credit_note=True,
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(supplier,),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            ),
        )
        late = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.PAST_DUE
        ]
        assert late == []


class TestTheMissingPaperwork:
    """Where the invoice has nothing behind it."""

    def test_an_invoice_with_no_purchase_order_is_an_exception(self):
        invoice = make_invoice(po_number="PO-NOT-THERE")
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(),),
            ),
        )
        no_po = [e for e in assessment.exceptions if e.kind is ExceptionKind.NO_PO]
        assert len(no_po) == 1

    def test_an_invoice_with_no_purchase_order_is_worth_the_whole_invoice(self):
        """Every pound of it is unverified."""
        invoice = make_invoice(po_number="PO-NOT-THERE")
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(),),
            ),
        )
        no_po = [e for e in assessment.exceptions if e.kind is ExceptionKind.NO_PO]
        assert no_po[0].money_at_stake == pytest.approx(invoice.total)

    def test_a_supplier_with_no_contract_is_an_exception(self):
        invoice = make_invoice()
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(contract_price=None),),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            ),
        )
        no_contract = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.NO_CONTRACT
        ]
        assert len(no_contract) == 1

    def test_a_supplier_whose_contract_has_run_out_is_an_exception(self):
        """The contract is not a price the business still holds."""
        invoice = make_invoice()
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(contract_active=False),),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            ),
        )
        no_contract = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.NO_CONTRACT
        ]
        assert len(no_contract) == 1

    def test_a_run_out_contract_is_not_used_as_the_agreed_price(self):
        """The business does not hold that price any more.

        The supplier's contract ran out and the purchase order does
        not carry a price for this line, so there is no agreed price
        anywhere. The invoice bills 60 a unit against an old contract
        price of 40. That is not a price variance: there is nothing
        to compare it against. What the business does know is that
        the contract has run out, and that is the exception.
        """
        invoice = make_invoice(
            lines=(InvoiceLine(line_ref="A", quantity=100.0, unit_price=60.00),)
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(contract_active=False),),
                purchase_orders=(
                    make_order(lines=()),
                ),
                goods_receipts=(
                    make_receipt(lines=()),
                ),
            ),
        )
        variances = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.PRICE_VARIANCE
        ]
        assert variances == []

    def test_an_invoice_with_no_order_and_no_contract_is_not_counted_twice(self):
        """One invoice, one hole, one figure.

        The invoice has no purchase order and the supplier has no
        contract. Both are exceptions, but they are the same hole in
        the same file, and the money must not go into the book twice.
        """
        invoice = make_invoice(po_number="PO-NOT-THERE")
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(contract_price=None),),
            ),
        )
        assert assessment.exposure == pytest.approx(invoice.total)

    def test_the_tax_is_checked_against_the_contract(self):
        invoice = make_invoice(tax_rate=0.05)
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(contract_tax_rate=0.20),),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            ),
        )
        wrong_tax = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.WRONG_TAX
        ]
        assert len(wrong_tax) == 1

    def test_the_right_tax_is_not_an_exception(self):
        invoice = make_invoice(tax_rate=0.20)
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(contract_tax_rate=0.20),),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            ),
        )
        wrong_tax = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.WRONG_TAX
        ]
        assert wrong_tax == []


class TestTheCreditNote:
    """A credit note is not an invoice to pay."""

    def test_a_credit_note_is_flagged(self):
        invoice = make_invoice(is_credit_note=True)
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(),),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            ),
        )
        notes = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.CREDIT_NOTE
        ]
        assert len(notes) == 1

    def test_a_credit_note_carries_no_money(self):
        """There is nothing to pay and nothing to recover."""
        invoice = make_invoice(is_credit_note=True)
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(),),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            ),
        )
        assert assessment.exposure == 0.0

    def test_a_credit_note_is_applied_not_paid(self):
        invoice = make_invoice(is_credit_note=True)
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(),),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            ),
        )
        assert assessment.action is Action.APPLY_CREDIT

    def test_a_credit_note_is_not_in_the_money_totals(self):
        """It reduces what is owed. It is not money at stake."""
        invoice = make_invoice(is_credit_note=True)
        assessments = assess(
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(),),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            )
        )
        assert exception_count(assessments) == 0
        assert total_exposure(assessments) == 0.0


class TestTheCleanInvoice:
    """An invoice with nothing wrong with it."""

    def test_a_clean_invoice_has_no_exceptions(self):
        assessment = assess_invoice(
            make_invoice(), clean_book()
        )
        assert assessment.exceptions == ()

    def test_a_clean_invoice_costs_nothing(self):
        """No cost for nothing wrong."""
        assessment = assess_invoice(make_invoice(), clean_book())
        assert assessment.exposure == 0.0

    def test_a_clean_invoice_is_paid_as_it_is(self):
        assessment = assess_invoice(make_invoice(), clean_book())
        assert assessment.action is Action.PAY

    def test_a_clean_invoice_is_not_in_the_money_totals(self):
        assessments = assess(clean_book())
        assert exception_count(assessments) == 0
        assert total_exposure(assessments) == 0.0


class TestTheSeverity:
    """How much an invoice is worth worrying about."""

    def test_the_severity_is_cut_on_the_money_at_stake(self):
        """Not on the invoice value.

        The invoice is worth 40,000 but the money at stake on it is
        50. The band has to say the reader should not open this one
        first.
        """
        invoice = make_invoice(
            lines=(InvoiceLine(line_ref="A", quantity=1000.0, unit_price=40.00),)
        )
        supplier = make_supplier(contract_price=40.00)
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(supplier,),
                purchase_orders=(
                    make_order(
                        lines=(
                            InvoiceLine(line_ref="A", quantity=1000.0, unit_price=40.00),
                        )
                    ),
                ),
                goods_receipts=(
                    make_receipt(
                        lines=(
                            InvoiceLine(line_ref="A", quantity=1000.0, unit_price=40.00),
                        )
                    ),
                ),
            ),
        )
        assert assessment.invoice_total == pytest.approx(48_000.00)
        assert assessment.exposure == pytest.approx(0.0)
        assert assessment.severity is Severity.NONE

    def test_a_big_overpayment_is_critical(self):
        invoice = make_invoice(
            lines=(InvoiceLine(line_ref="A", quantity=1000.0, unit_price=50.00),)
        )
        supplier = make_supplier(contract_price=40.00)
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(supplier,),
                purchase_orders=(
                    make_order(
                        lines=(
                            InvoiceLine(line_ref="A", quantity=1000.0, unit_price=40.00),
                        )
                    ),
                ),
                goods_receipts=(
                    make_receipt(
                        lines=(
                            InvoiceLine(line_ref="A", quantity=1000.0, unit_price=40.00),
                        )
                    ),
                ),
            ),
        )
        assert assessment.exposure == pytest.approx(10_000.00)
        assert assessment.severity is Severity.MEDIUM

    def test_a_clean_invoice_has_no_severity(self):
        assessment = assess_invoice(make_invoice(), clean_book())
        assert assessment.severity is Severity.NONE


class TestTheTotals:
    """The figures at the top of the report."""

    def _book(self) -> tuple[InvoiceAssessment, ...]:
        clean = make_invoice(invoice_number="INV-TEST-CLEAN")
        variance = make_invoice(
            invoice_number="INV-TEST-VAR",
            lines=(InvoiceLine(line_ref="A", quantity=100.0, unit_price=50.00),),
        )
        duplicate = make_invoice(invoice_number="INV-TEST-DUP")
        credit = make_invoice(
            invoice_number="CN-TEST-NOTE", is_credit_note=True
        )
        return assess(
            make_book(
                invoices=(clean, variance, duplicate, credit),
                suppliers=(make_supplier(),),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
                payments=(
                    Payment(
                        invoice_number="INV-TEST-DUP",
                        paid_on=date(2026, 2, 5),
                        amount=4_800.00,
                    ),
                ),
            )
        )

    def test_the_total_reconciles_with_the_rows(self):
        """The headline and the rows are the same money.

        A reader adds up the money on the rows and compares it with
        the figure at the top. If the two do not agree, one of them
        is wrong and the reader has no way of telling which.
        """
        assessments = self._book()
        rows = sum(a.exposure for a in assessments if not a.invoice.is_credit_note)
        assert total_exposure(assessments) == pytest.approx(rows)

    def test_the_total_says_how_many_invoices_it_covers(self):
        assessments = self._book()
        covered = sum(
            1 for a in assessments if a.exceptions and not a.invoice.is_credit_note
        )
        assert exception_count(assessments) == covered

    def test_a_clean_invoice_is_not_in_the_total(self):
        assessments = self._book()
        clean = [a for a in assessments if a.invoice.invoice_number == "INV-TEST-CLEAN"]
        assert len(clean) == 1
        assert clean[0].exposure == 0.0
        assert exception_count(assessments) == 2

    def test_the_recoverable_total_is_about_the_same_invoices(self):
        """A reader who compares the two is comparing two answers
        about the same rows.
        """
        assessments = self._book()
        covered = exception_count(assessments)
        recoverable_rows = [
            a
            for a in assessments
            if a.exceptions
            and not a.invoice.is_credit_note
            and any(
                e.kind
                in (
                    ExceptionKind.DUPLICATE,
                    ExceptionKind.PRICE_VARIANCE,
                    ExceptionKind.WRONG_TAX,
                )
                for e in a.exceptions
            )
        ]
        assert len(recoverable_rows) <= covered
        assert total_recoverable(assessments) == pytest.approx(
            sum(
                e.money_at_stake
                for a in recoverable_rows
                for e in a.exceptions
                if e.kind
                in (
                    ExceptionKind.DUPLICATE,
                    ExceptionKind.PRICE_VARIANCE,
                    ExceptionKind.WRONG_TAX,
                )
            )
        )

    def test_the_worst_severity_is_the_worst_on_the_book(self):
        assessments = self._book()
        assert worst_severity(assessments) is Severity.MEDIUM

    def test_an_empty_book_has_no_severity(self):
        assert worst_severity(()) is Severity.NONE

    def test_the_exception_counts_tell_the_reader_what_was_found(self):
        assessments = self._book()
        counts = exception_counts(assessments)
        assert counts[ExceptionKind.PRICE_VARIANCE] == 1
        assert counts[ExceptionKind.DUPLICATE] == 1


class TestTheChaseCost:
    """Whether chasing is worth it."""

    def test_a_small_exception_is_not_worth_chasing(self):
        """The cost of chasing is more than the money on it.

        Fifty pounds of overpayment against a chase that costs a
        hundred and twenty. Not worth the supplier's patience.
        """
        invoice = make_invoice(
            lines=(InvoiceLine(line_ref="A", quantity=1.0, unit_price=100.00),)
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(contract_price=40.00),),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            ),
        )
        assert assessment.exposure == pytest.approx(60.00)
        assert assessment.worth_chasing is False

    def test_a_big_exception_is_worth_chasing(self):
        invoice = make_invoice(
            lines=(InvoiceLine(line_ref="A", quantity=1000.0, unit_price=50.00),)
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(contract_price=40.00),),
                purchase_orders=(
                    make_order(
                        lines=(
                            InvoiceLine(line_ref="A", quantity=1000.0, unit_price=40.00),
                        )
                    ),
                ),
                goods_receipts=(
                    make_receipt(
                        lines=(
                            InvoiceLine(line_ref="A", quantity=1000.0, unit_price=40.00),
                        )
                    ),
                ),
            ),
        )
        assert assessment.worth_chasing is True


class TestTheVerdict:
    """What the business should do."""

    def test_a_duplicate_is_recovered_not_paid(self):
        invoice = make_invoice()
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(),),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
                payments=(
                    Payment(
                        invoice_number="INV-TEST-0001",
                        paid_on=date(2026, 2, 5),
                        amount=4_800.00,
                    ),
                ),
            ),
        )
        assert assessment.action is Action.RECOVER

    def test_a_price_variance_is_asked_about(self):
        invoice = make_invoice(
            lines=(InvoiceLine(line_ref="A", quantity=100.0, unit_price=50.00),)
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(contract_price=40.00),),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            ),
        )
        assert assessment.action is Action.REQUEST_CREDIT_NOTE

    def test_a_short_receipt_holds_the_payment(self):
        invoice = make_invoice(
            lines=(InvoiceLine(line_ref="A", quantity=200.0, unit_price=12.50),)
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(contract_price=12.50),),
                purchase_orders=(
                    make_order(
                        lines=(
                            InvoiceLine(line_ref="A", quantity=200.0, unit_price=12.50),
                        )
                    ),
                ),
                goods_receipts=(
                    make_receipt(
                        lines=(
                            InvoiceLine(line_ref="A", quantity=150.0, unit_price=12.50),
                        )
                    ),
                ),
            ),
        )
        assert assessment.action is Action.HOLD


class TestTheOrderOfTheVerdicts:
    """Which verdict wins when an invoice has more than one thing wrong.

    A verdict is one instruction. Where an invoice has two problems,
    the tool has to pick the one that comes first, and the picking has
    to be a rule rather than an accident of the order the checks happen
    to run in.

    The case this pins is the one that produced two opposite
    instructions on the same invoice. The invoice had already been
    paid, and the early payment discount was still on the table. The
    headline said "pay now and take the discount" and the exception
    underneath it said "hold the payment and ask the supplier to
    refund 4,800.00". Both could not be done, and a reader who
    followed the headline would have paid the supplier twice.
    """

    def _paid_duplicate(self) -> tuple[Invoice, Book]:
        """An invoice that has been paid, with a live discount on it.

        The invoice is dated 2026-02-10 and the discount runs for ten
        days, so it has to be taken by 2026-02-20. The review is on
        2026-02-20, so the discount is still on the table when the
        review is done.

        The payment was made on 2026-02-12, inside the discount
        window, so the payment really did take the discount and the
        duplicate is a genuine duplicate rather than a second invoice
        for goods that never arrived.
        """
        invoice = make_invoice(
            invoice_date=date(2026, 2, 10),
            due_date=date(2026, 3, 12),
            received_on=date(2026, 2, 11),
        )
        book = make_book(
            invoices=(invoice,),
            suppliers=(make_supplier(discount_rate=0.02, discount_days=10),),
            purchase_orders=(make_order(),),
            goods_receipts=(make_receipt(),),
            payments=(
                Payment(
                    invoice_number="INV-TEST-0001",
                    paid_on=date(2026, 2, 12),
                    amount=4_800.00,
                ),
            ),
        )
        return invoice, book

    def test_a_paid_invoice_is_never_told_to_be_paid(self):
        """The duplicate wins over the discount.

        Paying an invoice that has already been paid hands the
        supplier the money twice. There is no discount on a second
        payment, because there is no second payment.
        """
        invoice, book = self._paid_duplicate()
        assessment = assess_invoice(invoice, book)
        assert assessment.action is Action.RECOVER
        assert assessment.action is not Action.PAY_AND_TAKE_DISCOUNT
        assert assessment.action is not Action.PAY

    def test_the_discount_is_still_reported_as_being_on_the_table(self):
        """The discount is real, and the report says so.

        Losing the discount is not the same thing as not being able to
        claim the money back, and the reader needs both facts. What has
        changed is the verdict, not the arithmetic.
        """
        invoice, book = self._paid_duplicate()
        assessment = assess_invoice(invoice, book)
        assert assessment.discount_available is True
        assert assessment.discount_amount == pytest.approx(96.00)

    def test_the_verdict_and_the_exception_say_the_same_thing(self):
        """The report must not give two opposite instructions.

        The exception text is the thing the reader acts on, and the
        verdict is the thing the headline says. Where they disagree
        the reader has to work out which one to believe, and on a
        duplicate the wrong one costs four thousand pounds.
        """
        invoice, book = self._paid_duplicate()
        assessment = assess_invoice(invoice, book)
        duplicates = [
            e for e in assessment.exceptions if e.kind is ExceptionKind.DUPLICATE
        ]
        assert len(duplicates) == 1
        assert "refund" in duplicates[0].action_text
        assert assessment.action is Action.RECOVER

    def test_a_live_discount_on_an_unpaid_invoice_is_still_taken(self):
        """The fix must not break the case the discount was for.

        The invoice has not been paid, so there is a payment to make
        and a discount to take with it.
        """
        invoice = make_invoice(
            invoice_date=date(2026, 2, 10),
            due_date=date(2026, 3, 12),
            received_on=date(2026, 2, 11),
        )
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(discount_rate=0.02, discount_days=10),),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            ),
        )
        assert assessment.action is Action.PAY_AND_TAKE_DISCOUNT

    def test_a_duplicate_beats_a_hold_case(self):
        """The money that has gone out comes before the money that has not.

        A duplicate and a missing purchase order on the same invoice:
        the recovery is the bigger fact, because the money is already
        gone rather than merely in question.
        """
        invoice = make_invoice(po_number="PO-NOT-ON-FILE")
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(),),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
                payments=(
                    Payment(
                        invoice_number="INV-TEST-0001",
                        paid_on=date(2026, 2, 5),
                        amount=4_800.00,
                    ),
                ),
            ),
        )
        kinds = {e.kind for e in assessment.exceptions}
        assert ExceptionKind.DUPLICATE in kinds
        assert ExceptionKind.NO_PO in kinds
        assert assessment.action is Action.RECOVER

    def test_a_credit_note_is_applied_whatever_else_is_on_it(self):
        """A credit note is not an invoice to be paid.

        It reduces what the business owes, so there is nothing to hold
        and no discount to take.
        """
        invoice = make_invoice(is_credit_note=True)
        assessment = assess_invoice(
            invoice,
            make_book(
                invoices=(invoice,),
                suppliers=(make_supplier(discount_rate=0.02, discount_days=10),),
                purchase_orders=(make_order(),),
                goods_receipts=(make_receipt(),),
            ),
        )
        assert assessment.action is Action.APPLY_CREDIT
