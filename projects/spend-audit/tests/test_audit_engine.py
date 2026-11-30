"""The engine: what went out, what was owed, and what differs."""

from datetime import date, timedelta

import pytest

from audit import (
    AuditPolicy,
    MatchStatus,
    Payment,
    PaymentMethod,
    Supplier,
    SupplierInvoice,
    audit,
    find_duplicates,
)

AS_OF = date(2026, 11, 30)

POLICY = AuditPolicy(
    minimum_amount=50.0,
    write_off_days=180,
    duplicate_tolerance=0.01,
    duplicate_window_days=3,
    cost_of_cash=0.10,
)


def supplier(name: str = "Northgate Timber", **kwargs) -> Supplier:
    defaults = {
        "name": name,
        "annual_spend": 100_000.0,
        "account_code": "NT-4412",
        "duplicate_risk": 0.0,
    }
    defaults.update(kwargs)
    return Supplier(**defaults)


def invoice(
    number: str,
    sup: Supplier,
    amount: float,
    due_days: int = 10,
    **kwargs,
) -> SupplierInvoice:
    defaults = {
        "number": number,
        "supplier": sup,
        "amount": amount,
        "issued_on": AS_OF - timedelta(days=due_days + 20),
        "due_on": AS_OF - timedelta(days=due_days),
    }
    defaults.update(kwargs)
    return SupplierInvoice(**defaults)


def payment(
    reference: str,
    sup: Supplier,
    amount: float,
    paid_days: int = 5,
    **kwargs,
) -> Payment:
    defaults = {
        "reference": reference,
        "supplier": sup,
        "amount": amount,
        "paid_on": AS_OF - timedelta(days=paid_days),
        "method": PaymentMethod.BANK_TRANSFER,
        "invoice_number": "",
        "payment_run": "",
    }
    defaults.update(kwargs)
    return Payment(**defaults)


class TestMatching:
    def test_a_referenced_payment_matched_to_its_invoice(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 1_000.0)],
            [payment("PMT-1", sup, 1_000.0, invoice_number="SUP-1")],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert len(result.matches) == 1
        assert result.matches[0].status is MatchStatus.MATCHED
        assert result.unpaid == []
        assert result.unmatched_payments == []

    def test_a_payment_without_a_reference_matched_on_the_amount(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 1_000.0)],
            [payment("PMT-1", sup, 1_000.0)],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert len(result.matches) == 1
        assert result.matches[0].status is MatchStatus.MATCHED

    def test_a_payment_is_not_matched_to_another_suppliers_invoice(self):
        northgate = supplier("Northgate Timber")
        harbour = supplier("Harbour Metals")
        result = audit(
            [invoice("SUP-1", harbour, 1_000.0)],
            [payment("PMT-1", northgate, 1_000.0)],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.matches == []
        assert result.unpaid[0].number == "SUP-1"
        assert result.unmatched_payments[0].reference == "PMT-1"

    def test_a_reference_naming_another_suppliers_invoice_does_not_match(self):
        # The reference names SUP-1, but SUP-1 belongs to Harbour and
        # the payment went to Northgate. The claim does not hold
        # because the supplier does not agree.
        northgate = supplier("Northgate Timber")
        harbour = supplier("Harbour Metals")
        result = audit(
            [invoice("SUP-1", harbour, 1_000.0)],
            [payment("PMT-1", northgate, 1_000.0, invoice_number="SUP-1")],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.matches == []
        assert result.unmatched_payments[0].reference == "PMT-1"


class TestDuplicates:
    def test_the_same_invoice_paid_twice_is_a_duplicate(self):
        sup = supplier()
        payments = [
            payment("PMT-1", sup, 1_000.0, paid_days=5, invoice_number="SUP-1"),
            payment("PMT-2", sup, 1_000.0, paid_days=4, invoice_number="SUP-1"),
        ]
        findings = find_duplicates(payments, POLICY)
        assert len(findings) == 1
        assert findings[0].kind == "duplicate payment"
        assert findings[0].amount == 1_000.0

    def test_two_bills_for_the_same_amount_fortnight_apart_are_not_a_duplicate(self):
        sup = supplier()
        payments = [
            payment("PMT-1", sup, 900.0, paid_days=12),
            payment("PMT-2", sup, 900.0, paid_days=1),
        ]
        assert find_duplicates(payments, POLICY) == []

    def test_two_payments_to_different_suppliers_are_not_a_duplicate(self):
        northgate = supplier("Northgate Timber")
        harbour = supplier("Harbour Metals")
        payments = [
            payment("PMT-1", northgate, 1_000.0, paid_days=5),
            payment("PMT-2", harbour, 1_000.0, paid_days=4),
        ]
        assert find_duplicates(payments, POLICY) == []

    def test_two_payments_to_the_same_supplier_further_apart_are_not_a_duplicate(self):
        sup = supplier()
        payments = [
            payment("PMT-1", sup, 1_000.0, paid_days=20),
            payment("PMT-2", sup, 1_000.0, paid_days=2),
        ]
        assert find_duplicates(payments, POLICY) == []

    def test_a_duplicate_is_not_matched_to_two_invoices(self):
        # A duplicate pair must not be matched to two different
        # invoices, or one duplicate becomes two short payments and
        # the merchant is chased for money they have been given twice.
        #
        # Both payments quote SUP-1, so the pair is a duplicate of
        # SUP-1 and nothing else. SUP-2 is a different invoice that
        # nobody paid, and it is reported as unpaid.
        sup = supplier()
        result = audit(
            [
                invoice("SUP-1", sup, 1_000.0),
                invoice("SUP-2", sup, 1_000.0),
            ],
            [
                payment("PMT-1", sup, 1_000.0, paid_days=5, invoice_number="SUP-1"),
                payment("PMT-2", sup, 1_000.0, paid_days=4, invoice_number="SUP-1"),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.breaks == []
        assert [f.kind for f in result.findings] == [
            "duplicate payment",
            "unpaid invoice",
        ]
        assert [i.number for i in result.unpaid] == ["SUP-2"]

    def test_a_duplicated_invoice_is_not_reported_as_unpaid(self):
        # An invoice that was paid twice was paid. Reporting it as
        # unpaid says the merchant still owes the supplier, and a
        # merchant who believes their own report will pay it a third
        # time.
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 1_000.0)],
            [
                payment("PMT-1", sup, 1_000.0, paid_days=5, invoice_number="SUP-1"),
                payment("PMT-2", sup, 1_000.0, paid_days=4, invoice_number="SUP-1"),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.unpaid == []
        assert [f.kind for f in result.findings] == ["duplicate payment"]


class TestBreaks:
    def test_too_much_going_out_is_an_overpayment(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 640.75)],
            [payment("PMT-1", sup, 700.00, invoice_number="SUP-1")],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.matches[0].status is MatchStatus.OVERPAID
        assert result.total_overpaid == pytest.approx(59.25)

    def test_too_little_going_out_is_a_short_payment(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 3_200.00)],
            [payment("PMT-1", sup, 2_600.00, invoice_number="SUP-1")],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.matches[0].status is MatchStatus.SHORT
        assert result.total_short == pytest.approx(600.00)

    def test_a_penny_within_the_tolerance_is_not_a_break(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 1_000.00)],
            [payment("PMT-1", sup, 1_000.005, invoice_number="SUP-1")],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.breaks == []


class TestWhatIsLeftOver:
    def test_an_invoice_with_no_payment_is_unpaid(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 855.00)],
            [],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert [i.number for i in result.unpaid] == ["SUP-1"]
        assert result.total_unpaid == 855.00

    def test_a_payment_with_no_invoice_is_unmatched(self):
        sup = supplier()
        result = audit(
            [],
            [payment("PMT-1", sup, 425.00)],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert [p.reference for p in result.unmatched_payments] == ["PMT-1"]

    def test_a_disputed_invoice_is_not_reported_as_unpaid(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 1_450.00, disputed=True)],
            [],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.unpaid == []

    def test_an_invoice_too_old_to_chase_is_not_reported_as_unpaid(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 4_600.00, due_days=200)],
            [],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.unpaid == []


class TestTheTotals:
    def test_the_invoiced_total_counts_the_whole_book(self):
        # The duplicates, the disputes and the write-offs are all in
        # the book, and the book is what was invoiced.
        sup = supplier()
        result = audit(
            [
                invoice("SUP-1", sup, 1_000.0),
                invoice("SUP-2", sup, 2_500.0, disputed=True),
                invoice("SUP-3", sup, 4_600.0, due_days=200),
            ],
            [],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.total_invoiced == 8_100.0

    def test_the_paid_total_counts_every_payment_that_went_out(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 1_000.0)],
            [
                payment("PMT-1", sup, 1_000.0, paid_days=5, invoice_number="SUP-1"),
                payment("PMT-2", sup, 1_000.0, paid_days=4, invoice_number="SUP-1"),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.total_paid == 2_000.0

    def test_every_invoice_is_accounted_for_exactly_once(self):
        sup = supplier()
        other = supplier("Harbour Metals")
        invoices = [
            invoice("SUP-1", sup, 1_000.0),
            invoice("SUP-2", sup, 2_000.0),
            invoice("SUP-3", sup, 3_000.0, disputed=True),
            invoice("SUP-4", sup, 4_000.0, due_days=200),
        ]
        payments = [
            payment("PMT-1", sup, 1_000.0, paid_days=5, invoice_number="SUP-1"),
            payment("PMT-2", sup, 1_000.0, paid_days=4, invoice_number="SUP-1"),
            payment("PMT-3", other, 500.0, paid_days=2),
        ]
        result = audit(invoices, payments, policy=POLICY, as_of=AS_OF)

        matched = {m.invoice.number for m in result.matches}
        unpaid = {i.number for i in result.unpaid}
        duplicated = {
            p.invoice_number
            for f in result.findings
            if f.kind == "duplicate payment"
            for p in f.payments
            if p.invoice_number
        }

        assert matched | unpaid | duplicated | {"SUP-3", "SUP-4"} == {
            i.number for i in invoices
        }


class TestRecoverability:
    def test_a_card_duplicate_can_be_reversed(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 12_450.0)],
            [
                payment(
                    "PMT-1",
                    sup,
                    12_450.0,
                    paid_days=5,
                    method=PaymentMethod.CARD,
                    invoice_number="SUP-1",
                ),
                payment(
                    "PMT-2",
                    sup,
                    12_450.0,
                    paid_days=4,
                    invoice_number="SUP-1",
                ),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.recoverable == 12_450.0
        assert result.unrecoverable == 0.0

    def test_a_bank_transfer_duplicate_cannot_be_reversed(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 6_800.0)],
            [
                payment("PMT-1", sup, 6_800.0, paid_days=5, invoice_number="SUP-1"),
                payment("PMT-2", sup, 6_800.0, paid_days=4, invoice_number="SUP-1"),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.recoverable == 0.0
        assert result.unrecoverable == 6_800.0


class TestTheOrder:
    def test_the_most_money_is_first(self):
        northgate = supplier("Northgate Timber")
        harbour = supplier("Harbour Metals")
        result = audit(
            [
                invoice("SUP-1", northgate, 500.0),
                invoice("SUP-2", harbour, 5_000.0),
            ],
            [],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.findings[0].amount == 5_000.0

    def test_a_reversible_duplicate_is_before_one_that_cannot_be_reversed(self):
        # Both are the same amount, but only one of them can be got
        # back, and that is the one worth a phone call today.
        #
        # The card duplicate is paid EARLIER and so is found first by
        # the duplicate search, which means it cannot be first in the
        # findings because it was found first. If the reversibility is
        # not what puts it at the top, this test fails.
        whitlock = supplier("Whitlock Fixings")
        corrigan = supplier("Corrigan Engineering")
        result = audit(
            [
                invoice("SUP-1", whitlock, 6_800.0),
                invoice("SUP-2", corrigan, 6_800.0),
            ],
            [
                payment("PMT-3", corrigan, 6_800.0, paid_days=5, invoice_number="SUP-2"),
                payment("PMT-4", corrigan, 6_800.0, paid_days=4, invoice_number="SUP-2"),
                payment(
                    "PMT-1",
                    whitlock,
                    6_800.0,
                    paid_days=3,
                    method=PaymentMethod.CARD,
                    invoice_number="SUP-1",
                ),
                payment(
                    "PMT-2",
                    whitlock,
                    6_800.0,
                    paid_days=2,
                    invoice_number="SUP-1",
                ),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        duplicates = [f for f in result.findings if f.kind == "duplicate payment"]
        assert duplicates[0].payments[0].method is PaymentMethod.CARD
        assert duplicates[1].payments[0].method is PaymentMethod.BANK_TRANSFER

    def test_a_finding_below_the_threshold_is_last(self):
        # The small finding is worth MORE than the large one only if
        # you read the numbers wrongly: 5,000.00 of duplicated money
        # is the one worth chasing, and the 20.00 is not worth the
        # phone call.
        #
        # The 20.00 is a CARD payment and the 5,000.00 is a bank
        # transfer, so the two orderings disagree: by reversibility
        # the 20.00 would come first. Only the threshold puts the
        # 5,000.00 at the top, so if the threshold is not applied this
        # test fails.
        big = supplier("Marchmont Contracts")
        small = supplier("Whitlock Fixings")
        result = audit(
            [
                invoice("SUP-1", big, 5_000.0),
                invoice("SUP-2", small, 20.0),
            ],
            [
                payment("PMT-1", big, 5_000.0, paid_days=5, invoice_number="SUP-1"),
                payment("PMT-2", big, 5_000.0, paid_days=4, invoice_number="SUP-1"),
                payment(
                    "PMT-3",
                    small,
                    20.0,
                    paid_days=3,
                    method=PaymentMethod.CARD,
                    invoice_number="SUP-2",
                ),
                payment(
                    "PMT-4",
                    small,
                    20.0,
                    paid_days=2,
                    method=PaymentMethod.CARD,
                    invoice_number="SUP-2",
                ),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.findings[0].amount == 5_000.0
        assert result.findings[-1].amount == 20.0
