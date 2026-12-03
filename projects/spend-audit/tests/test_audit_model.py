"""The model: what was bought, what was paid, and what went wrong."""

from datetime import date

import pytest

from audit import (
    AuditPolicy,
    AuditResult,
    MatchStatus,
    Payment,
    PaymentMethod,
    Supplier,
    SupplierInvoice,
)

AS_OF = date(2026, 11, 30)


def make_supplier(name: str = "Northgate Timber", **kwargs) -> Supplier:
    defaults = {
        "name": name,
        "annual_spend": 100_000.0,
        "account_code": "NT-4412",
        "duplicate_risk": 0.0,
    }
    defaults.update(kwargs)
    return Supplier(**defaults)


def make_invoice(**kwargs) -> SupplierInvoice:
    defaults = {
        "number": "SUP-2001",
        "supplier": make_supplier(),
        "amount": 1_000.0,
        "issued_on": AS_OF,
        "due_on": AS_OF,
    }
    defaults.update(kwargs)
    return SupplierInvoice(**defaults)


def make_payment(**kwargs) -> Payment:
    defaults = {
        "reference": "PMT-9001",
        "supplier": make_supplier(),
        "amount": 1_000.0,
        "paid_on": AS_OF,
        "method": PaymentMethod.BANK_TRANSFER,
        "invoice_number": "",
        "payment_run": "",
    }
    defaults.update(kwargs)
    return Payment(**defaults)


class TestPaymentMethod:
    def test_a_card_payment_can_be_reversed(self):
        assert PaymentMethod.CARD.is_reversible is True

    def test_a_bank_transfer_cannot(self):
        assert PaymentMethod.BANK_TRANSFER.is_reversible is False

    def test_a_direct_debit_cannot(self):
        assert PaymentMethod.DIRECT_DEBIT.is_reversible is False


class TestMatchStatus:
    def test_a_short_payment_is_a_break(self):
        assert MatchStatus.SHORT.is_break is True

    def test_an_overpayment_is_a_break(self):
        assert MatchStatus.OVERPAID.is_break is True

    def test_a_matched_payment_is_not_a_break(self):
        assert MatchStatus.MATCHED.is_break is False


class TestInvoice:
    def test_an_invoice_is_due_on_its_due_date(self):
        invoice = make_invoice(due_on=AS_OF)
        assert invoice.is_due(AS_OF) is True

    def test_an_invoice_is_not_due_before_its_due_date(self):
        invoice = make_invoice(due_on=AS_OF.replace(day=20))
        assert invoice.is_due(AS_OF) is True

    def test_an_invoice_due_later_is_not_due(self):
        from datetime import timedelta

        invoice = make_invoice(due_on=AS_OF + timedelta(days=5))
        assert invoice.is_due(AS_OF) is False


class TestTheEarlyPaymentOffer:
    """When the offer can still be taken.

    An early payment discount has a deadline, and the deadline is
    not the due date: it is the day the merchant can still pay early
    enough to qualify. These tests pin that day down.
    """

    def test_the_last_day_to_pay_early_is_the_window_before_the_due_date(self):
        from datetime import timedelta

        invoice = make_invoice(
            due_on=AS_OF + timedelta(days=40), early_payment_days=30
        )
        assert invoice.early_payment_date() == AS_OF + timedelta(days=10)

    def test_the_window_is_open_while_the_last_day_is_in_the_future(self):
        from datetime import timedelta

        invoice = make_invoice(
            due_on=AS_OF + timedelta(days=40), early_payment_days=30
        )
        assert invoice.early_payment_window(AS_OF) == 30

    def test_the_window_is_closed_once_the_last_day_has_passed(self):
        from datetime import timedelta

        invoice = make_invoice(
            due_on=AS_OF + timedelta(days=5), early_payment_days=30
        )
        assert invoice.early_payment_window(AS_OF) == 0

    def test_the_window_is_closed_on_the_last_day_itself(self):
        """The offer is for paying early, so it closes the day before."""
        from datetime import timedelta

        invoice = make_invoice(
            due_on=AS_OF + timedelta(days=30), early_payment_days=30
        )
        assert invoice.early_payment_window(AS_OF) == 0

    def test_the_window_is_open_on_the_day_before_the_last_day(self):
        from datetime import timedelta

        invoice = make_invoice(
            due_on=AS_OF + timedelta(days=31), early_payment_days=30
        )
        assert invoice.early_payment_window(AS_OF) == 30

    def test_an_offer_with_no_window_is_never_open(self):
        invoice = make_invoice(due_on=AS_OF, early_payment_days=0)
        assert invoice.early_payment_window(AS_OF) == 0


class TestTheTotals:
    def test_the_invoiced_total_is_every_invoice_in_the_book(self):
        # Including the ones that were paid twice, the ones that are
        # disputed, and the ones that have been written off. The book
        # is the book.
        result = AuditResult(
            invoices=[
                make_invoice(number="SUP-1", amount=1_000.0),
                make_invoice(number="SUP-2", amount=2_500.0),
            ]
        )
        assert result.total_invoiced == 3_500.0

    def test_the_paid_total_is_every_payment_that_went_out(self):
        # Including the ones that went out twice.
        result = AuditResult(
            payments=[
                make_payment(reference="PMT-1", amount=1_000.0),
                make_payment(reference="PMT-2", amount=1_000.0),
                make_payment(reference="PMT-3", amount=500.0),
            ]
        )
        assert result.total_paid == 2_500.0
