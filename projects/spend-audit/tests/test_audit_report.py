"""The reports: what the finance manager actually reads."""

from datetime import date, timedelta

from audit import (
    AuditPolicy,
    Payment,
    PaymentMethod,
    Supplier,
    SupplierInvoice,
    audit,
    render_breaks,
    render_findings,
    render_summary,
    render_unpaid,
)

AS_OF = date(2026, 11, 30)

POLICY = AuditPolicy()


def supplier(name: str = "Northgate Timber") -> Supplier:
    return Supplier(name=name, annual_spend=100_000.0, account_code="NT-4412")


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


class TestTheSummary:
    def test_the_numbers_are_shown(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 1_000.0)],
            [payment("PMT-1", sup, 1_000.0, invoice_number="SUP-1")],
            policy=POLICY,
            as_of=AS_OF,
        )
        text = render_summary(result)
        assert "1,000.00" in text
        assert "Invoiced" in text
        assert "Paid out" in text

    def test_the_summary_says_what_can_be_reversed(self):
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
        text = render_summary(result)
        assert "of which can be reversed" in text
        assert "12,450.00" in text

    def test_an_audit_with_nothing_to_report_says_so(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 1_000.0)],
            [payment("PMT-1", sup, 1_000.0, invoice_number="SUP-1")],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert "Nothing to report" in render_summary(result)

    def test_the_verdict_says_to_chase_the_reversible_and_write_off_the_rest(self):
        whitlock = supplier("Whitlock Fixings")
        corrigan = supplier("Corrigan Engineering")
        result = audit(
            [invoice("SUP-1", whitlock, 12_450.0), invoice("SUP-2", corrigan, 6_800.0)],
            [
                payment(
                    "PMT-1",
                    whitlock,
                    12_450.0,
                    paid_days=5,
                    method=PaymentMethod.CARD,
                    invoice_number="SUP-1",
                ),
                payment(
                    "PMT-2",
                    whitlock,
                    12_450.0,
                    paid_days=4,
                    invoice_number="SUP-1",
                ),
                payment("PMT-3", corrigan, 6_800.0, paid_days=3, invoice_number="SUP-2"),
                payment("PMT-4", corrigan, 6_800.0, paid_days=2, invoice_number="SUP-2"),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        text = render_summary(result)
        assert "can be reversed" in text
        assert "write off" in text


class TestTheFindings:
    def test_each_finding_is_shown_with_its_amount(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 855.0)], [], policy=POLICY, as_of=AS_OF
        )
        text = render_findings(result)
        assert "unpaid invoice" in text
        assert "855.00" in text

    def test_a_duplicate_says_whether_it_can_be_reversed(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 1_000.0)],
            [
                payment(
                    "PMT-1",
                    sup,
                    1_000.0,
                    paid_days=5,
                    method=PaymentMethod.CARD,
                    invoice_number="SUP-1",
                ),
                payment(
                    "PMT-2",
                    sup,
                    1_000.0,
                    paid_days=4,
                    invoice_number="SUP-1",
                ),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        text = render_findings(result)
        assert "duplicate payment" in text
        assert "yes" in text

    def test_the_detail_of_a_finding_is_shown(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 855.0)], [], policy=POLICY, as_of=AS_OF
        )
        assert "SUP-1" in render_findings(result)

    def test_an_audit_with_nothing_to_report_says_so(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 1_000.0)],
            [payment("PMT-1", sup, 1_000.0, invoice_number="SUP-1")],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert "Nothing to report" in render_findings(result)


class TestWhatTheMoneyMeans:
    def test_the_money_that_can_be_recovered_is_not_added_to_the_money_that_has_gone(self):
        # A recoverable duplicate and a lost one are both duplicated
        # money, and adding them together gives a figure that says
        # the merchant can get back money that has already gone.
        whitlock = supplier("Whitlock Fixings")
        corrigan = supplier("Corrigan Engineering")
        result = audit(
            [invoice("SUP-1", whitlock, 12_450.0), invoice("SUP-2", corrigan, 6_800.0)],
            [
                payment(
                    "PMT-1",
                    whitlock,
                    12_450.0,
                    paid_days=5,
                    method=PaymentMethod.CARD,
                    invoice_number="SUP-1",
                ),
                payment(
                    "PMT-2",
                    whitlock,
                    12_450.0,
                    paid_days=4,
                    invoice_number="SUP-1",
                ),
                payment("PMT-3", corrigan, 6_800.0, paid_days=3, invoice_number="SUP-2"),
                payment("PMT-4", corrigan, 6_800.0, paid_days=2, invoice_number="SUP-2"),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        text = render_findings(result)
        assert "12,450.00" in text
        assert "6,800.00" in text
        # The two are on separate lines and neither total is the sum
        # of both.
        assert "19,250.00" not in text

    def test_money_owed_to_a_supplier_is_not_called_money_at_stake(self):
        # An unpaid invoice is money the merchant still owes, not
        # money that is at risk. Totalling it with the recoverable
        # duplicates says the merchant might lose money it does not
        # owe.
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 855.0)], [], policy=POLICY, as_of=AS_OF
        )
        text = render_findings(result)
        assert "OWED TO SUPPLIERS" in text
        assert "855.00" in text
        assert "MONEY AT STAKE" not in text

    def test_a_figure_that_came_out_at_zero_is_left_off(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 855.0)], [], policy=POLICY, as_of=AS_OF
        )
        text = render_findings(result)
        assert "CAN BE RECOVERED" not in text
        assert "HAS GONE" not in text


class TestTheBreaks:
    def test_the_wrong_amount_is_shown(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 640.75)],
            [payment("PMT-1", sup, 700.00, invoice_number="SUP-1")],
            policy=POLICY,
            as_of=AS_OF,
        )
        text = render_breaks(result)
        assert "Overpaid" in text
        assert "59.25" in text

    def test_the_overpaid_and_short_totals_are_separate(self):
        # One total under a heading saying it was the total of the
        # breaks is a total of something else.
        elm = supplier("Elm Street Glass")
        marchmont = supplier("Marchmont Contracts")
        result = audit(
            [invoice("SUP-1", elm, 640.75), invoice("SUP-2", marchmont, 3_200.0)],
            [
                payment("PMT-1", elm, 700.00, invoice_number="SUP-1"),
                payment("PMT-2", marchmont, 2_600.00, invoice_number="SUP-2"),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        text = render_breaks(result)
        assert "59.25" in text
        assert "600.00" in text

    def test_a_clean_run_says_so(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 1_000.0)],
            [payment("PMT-1", sup, 1_000.0, invoice_number="SUP-1")],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert "Every payment was for the right amount." in render_breaks(result)


class TestTheUnpaidReport:
    def test_the_unpaid_invoice_is_shown(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 855.0)], [], policy=POLICY, as_of=AS_OF
        )
        text = render_unpaid(result)
        assert "SUP-1" in text
        assert "855.00" in text

    def test_the_total_is_what_is_unpaid(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 855.0), invoice("SUP-2", sup, 145.0)],
            [],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert "1,000.00" in render_unpaid(result)

    def test_a_duplicated_invoice_is_not_in_the_unpaid_report(self):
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
        assert "SUP-1" not in render_unpaid(result)

    def test_a_clean_run_says_so(self):
        sup = supplier()
        result = audit(
            [invoice("SUP-1", sup, 1_000.0)],
            [payment("PMT-1", sup, 1_000.0, invoice_number="SUP-1")],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert "Everything invoiced has been paid." in render_unpaid(result)


class TestThePageWidth:
    def test_no_report_is_wider_than_the_page(self):
        northgate = supplier("Northgate Timber")
        harbour = supplier("Harbour Metals")
        result = audit(
            [
                invoice("SUP-2001", northgate, 12_345.67),
                invoice("SUP-2002", harbour, 1_234.56, disputed=True),
            ],
            [
                payment(
                    "PMT-9001",
                    northgate,
                    12_345.67,
                    method=PaymentMethod.CARD,
                    invoice_number="SUP-2001",
                ),
                payment(
                    "PMT-9002",
                    northgate,
                    12_345.67,
                    paid_days=4,
                    invoice_number="SUP-2001",
                ),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )

        for report in (
            render_summary(result),
            render_findings(result),
            render_breaks(result),
            render_unpaid(result),
        ):
            for line in report.splitlines():
                assert len(line) <= 78, f"line is {len(line)} wide: {line!r}"
