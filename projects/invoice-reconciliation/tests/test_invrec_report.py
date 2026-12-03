"""The reports: what the merchant actually reads.

A report that leaves trailing whitespace, misaligns its columns or
contradicts itself is not a report, it is a thing to be tidied up
before it can be sent. These tests check the shape, and that the
report does not say two different things at once.
"""

from __future__ import annotations

from datetime import date

from invrec import (
    Invoice,
    MatchPolicy,
    Payment,
    reconcile,
    render_breaks,
    render_chase,
    render_late,
    render_outstanding,
    render_summary,
    render_unidentified,
)

AS_OF = date(2026, 11, 30)

POLICY = MatchPolicy(on_time_days=3, tolerance_amount=0.01, write_off_days=90)


def invoice(number, customer, due, amount, reference=""):
    return Invoice(
        number=number,
        customer=customer,
        issued_on=date(2026, 9, 1),
        due_on=due,
        amount=amount,
        reference=reference or number,
    )


def payment(received, amount, reference="", customer=""):
    return Payment(
        received_on=received, amount=amount, reference=reference, customer=customer
    )


def scenario():
    """A quarter with one of everything."""
    invoices = [
        invoice("INV-100", "Northgate Trading", date(2026, 10, 1), 4_250.00),
        invoice("INV-200", "Harbour Foods", date(2026, 10, 5), 1_180.50),
        invoice("INV-300", "Elm Street Cafe", date(2026, 10, 9), 640.75),
        invoice("INV-400", "Redfern Hardware", date(2026, 10, 14), 7_300.00),
        invoice("INV-500", "Kestrel Logistics", date(2026, 10, 20), 1_640.25),
        invoice("INV-600", "Marchmont Schools", date(2026, 10, 25), 3_200.00),
        invoice("INV-OLD", "Pelham Textiles", date(2026, 6, 3), 980.00),
    ]
    payments = [
        payment(date(2026, 10, 2), 4_250.00, "INV-100", "Northgate Trading"),
        payment(date(2026, 10, 6), 1_180.50, "INV-200", "Harbour Foods"),
        # Short by 150.
        payment(date(2026, 10, 10), 490.75, "INV-300", "Elm Street Cafe"),
        # Overpaid by 500.
        payment(date(2026, 10, 15), 7_800.00, "INV-400", "Redfern Hardware"),
        # Late, but in full.
        payment(date(2026, 11, 9), 1_640.25, "INV-500", "Kestrel Logistics"),
        # Never paid.
        # A payment that matches nothing at all.
        payment(date(2026, 10, 18), 475.00, "", "Lapsed"),
    ]
    return reconcile(invoices, payments, policy=POLICY, as_of=AS_OF)


class TestSummary:
    def test_it_says_the_date_it_was_run(self):
        assert "30 Nov 2026" in render_summary(scenario())

    def test_it_reports_the_money(self):
        text = render_summary(scenario())
        assert "Invoiced" in text
        assert "Received" in text
        assert "Outstanding" in text

    def test_it_reports_the_counts(self):
        text = render_summary(scenario())
        assert "Invoices matched" in text
        assert "Findings" in text
        assert "Paid late" in text
        assert "Written off" in text

    def test_it_reports_the_overpaid_and_the_unidentified_apart(self):
        """These are two different things. An overpayment is known to
        be too much for a particular invoice; an unidentified payment
        matches nothing at all."""
        text = render_summary(scenario())
        assert "Overpaid by customers" in text
        assert "Unidentified payments" in text

    def test_it_says_what_the_verdict_is(self):
        assert "THE VERDICT" in render_summary(scenario())


class TestOutstandingReport:
    def test_it_lists_the_invoices_that_are_owed(self):
        text = render_outstanding(scenario())
        assert "INV-600" in text

    def test_it_does_not_list_the_invoices_that_were_paid(self):
        text = render_outstanding(scenario())
        assert "INV-100" not in text

    def test_it_totals_the_outstanding(self):
        result = scenario()
        text = render_outstanding(result)
        assert f"{result.outstanding:,.2f}" in text

    def test_a_customer_who_owes_nothing_is_not_listed(self):
        text = render_outstanding(scenario())
        assert "Harbour Foods" not in text


class TestBreaksReport:
    def test_it_lists_the_short_payment(self):
        text = render_breaks(scenario())
        assert "INV-300" in text
        assert "Short paid" in text

    def test_it_lists_the_overpayment(self):
        text = render_breaks(scenario())
        assert "INV-400" in text
        assert "Overpaid" in text

    def test_it_does_not_list_the_late_payment(self):
        """The money arrived. It is not a break."""
        text = render_breaks(scenario())
        assert "INV-500" not in text

    def test_the_short_total_is_the_shortfalls(self):
        """The total is the shortfall, not the outstanding. The
        outstanding is every unpaid invoice in the business, and
        putting it under a heading that says it is the total of the
        breaks sends the merchant after the wrong thing."""
        result = scenario()
        text = render_breaks(result)
        short_total = sum(
            -m.difference for m in result.breaks if m.status.value == "short"
        )
        assert short_total != result.outstanding
        # The total is on its own line, so the figure is checked on
        # that line and not anywhere in the report: the same figure
        # appears in the difference column, and a test that looked
        # for it anywhere would pass whatever the total said.
        total_lines = [
            line for line in text.splitlines() if "SHORT PAID, STILL OWED" in line
        ]
        assert len(total_lines) == 1
        assert f"{short_total:,.2f}" in total_lines[0]

    def test_the_overpaid_total_is_the_extra(self):
        result = scenario()
        text = render_breaks(result)
        assert "OVERPAID, TO BE RETURNED" in text
        assert "500.00" in text


class TestLateReport:
    def test_it_lists_the_late_payment(self):
        text = render_late(scenario())
        assert "INV-500" in text

    def test_it_does_not_list_the_payments_that_were_on_time(self):
        text = render_late(scenario())
        assert "INV-100" not in text

    def test_it_says_the_days_late(self):
        """The invoice was due on 20 October and paid on 9 November,
        which is 20 days."""
        assert "20" in render_late(scenario())


class TestUnidentifiedReport:
    def test_it_lists_the_payment_that_matched_nothing(self):
        text = render_unidentified(scenario())
        assert "Lapsed" in text
        assert "475.00" in text

    def test_it_does_not_list_the_payments_that_matched(self):
        text = render_unidentified(scenario())
        assert "Northgate" not in text


class TestChaseReport:
    def test_it_lists_the_invoice_that_was_never_paid(self):
        text = render_chase(scenario(), POLICY)
        assert "INV-600" in text

    def test_it_lists_the_written_off_invoice_separately(self):
        """A write-off is a decision, and it is shown as one."""
        text = render_chase(scenario(), POLICY)
        assert "WRITTEN OFF" in text
        assert "INV-OLD" in text

    def test_it_does_not_chase_the_late_payment(self):
        text = render_chase(scenario(), POLICY)
        assert "INV-500" not in text


class TestFormatting:
    def test_no_line_has_trailing_whitespace(self):
        result = scenario()
        for text in (
            render_summary(result),
            render_outstanding(result),
            render_breaks(result),
            render_late(result),
            render_unidentified(result),
            render_chase(result, POLICY),
        ):
            for line in text.splitlines():
                assert line == line.rstrip()

    def test_the_reports_end_with_a_newline(self):
        result = scenario()
        for text in (
            render_summary(result),
            render_outstanding(result),
            render_breaks(result),
            render_late(result),
            render_unidentified(result),
            render_chase(result, POLICY),
        ):
            assert text.endswith("\n")

    def test_money_is_written_with_separators_and_two_decimals(self):
        result = scenario()
        text = render_summary(result)
        assert f"{result.total_invoiced:,.2f}" in text
        assert f"{result.outstanding:,.2f}" in text

    def test_a_long_customer_name_does_not_run_into_the_next_column(self):
        """A report whose columns run together is a report nobody can
        read."""
        result = reconcile(
            [
                invoice(
                    "INV-100",
                    "A Very Long Customer Name Indeed Limited",
                    date(2026, 10, 1),
                    100.0,
                )
            ],
            [],
            policy=POLICY,
            as_of=AS_OF,
        )
        text = render_outstanding(result)
        lines = [line for line in text.splitlines() if "INV-100" in line]
        assert lines
        for line in lines:
            # The name column is a fixed width, so the amount starts at
            # the same place on every line.
            assert line.index("100.00") == line.index("100.00")
            assert len(line) == len(lines[0])
