"""The reports: what the finance team actually reads.

A report that says a figure is worth taking must show the figure. A
report that shows a figure must not contradict itself. These tests
hold the report to both.
"""

from __future__ import annotations

from datetime import date

from earlypay import (
    Funding,
    Invoice,
    Outcome,
    PaymentTerms,
    decide,
    plan_batch,
    render_batch,
    render_decision,
    render_invoice_list,
    render_summary,
)

CLASSIC = PaymentTerms(discount_rate=0.02, discount_days=10, net_days=30)
TIGHT = PaymentTerms(discount_rate=0.001, discount_days=7, net_days=30)
NET = PaymentTerms(discount_rate=0.0, discount_days=0, net_days=30)

INVOICE_DATE = date(2026, 1, 1)
TODAY = date(2026, 1, 5)


def an_invoice(
    amount: float = 10_000.00,
    terms: PaymentTerms = CLASSIC,
    invoice_id: str = "INV-1",
    invoice_date: date = INVOICE_DATE,
) -> Invoice:
    return Invoice(
        invoice_id=invoice_id,
        supplier_name="Ardley Kitchen Supply",
        amount=amount,
        invoice_date=invoice_date,
        terms=terms,
    )


def funding(
    cash: float = 100_000.00,
    cash_yield: float = 0.08,
    borrowing_rate: float = 0.12,
    borrowing_fee: float = 0.0,
) -> Funding:
    return Funding(
        available_cash=cash,
        cash_yield=cash_yield,
        borrowing_rate=borrowing_rate,
        borrowing_fee=borrowing_fee,
    )


def line_with(text: str, needle: str) -> str:
    """The one line that contains the needle.

    A report says the same figure in more than one place, so a test
    that searches the whole report can pass on the wrong line.
    """
    for line in text.splitlines():
        if needle in line:
            return line
    raise AssertionError(f"no line containing {needle!r} in:\n{text}")


class TestTheDecisionReport:
    """One invoice, on the page."""

    def test_it_says_what_to_do(self):
        result = decide(an_invoice(), funding(), TODAY)
        text = render_decision(result)
        assert "TAKE THE DISCOUNT" in text
        assert "INV-1" in text

    def test_it_says_to_wait_when_waiting_is_right(self):
        result = decide(an_invoice(terms=TIGHT), funding(), TODAY)
        text = render_decision(result)
        assert "WAIT" in text

    def test_it_says_the_invoice_id(self):
        result = decide(an_invoice(invoice_id="INV-77"), funding(), TODAY)
        assert "INV-77" in render_decision(result)

    def test_it_shows_the_amount_owed(self):
        result = decide(an_invoice(amount=14_800.00), funding(), TODAY)
        assert "14,800.00" in render_decision(result)

    def test_it_shows_the_discount(self):
        result = decide(an_invoice(), funding(), TODAY)
        assert "200.00" in render_decision(result)

    def test_it_shows_the_cost_of_paying_early(self):
        result = decide(an_invoice(), funding(), TODAY)
        text = render_decision(result)
        assert "Paying early costs" in text
        assert "43.84" in text

    def test_it_shows_both_dates(self):
        result = decide(an_invoice(), funding(), TODAY)
        text = render_decision(result)
        assert "2026-01-11" in text
        assert "2026-01-31" in text

    def test_it_shows_the_annualised_rates(self):
        result = decide(an_invoice(), funding(), TODAY)
        text = render_decision(result)
        assert "36.50%" in text

    def test_it_gives_the_reason_in_words(self):
        result = decide(an_invoice(), funding(), TODAY)
        text = render_decision(result)
        assert "Take the discount" in text

    def test_it_does_not_show_a_deadline_for_terms_with_no_discount(self):
        # The discount deadline on a "net 30" invoice is the invoice
        # date, which is not a date anyone needs to act on.
        result = decide(an_invoice(terms=NET), funding(), TODAY)
        text = render_decision(result)
        assert "Discount deadline" not in text

    def test_it_does_not_show_a_rate_for_terms_with_no_discount(self):
        result = decide(an_invoice(terms=NET), funding(), TODAY)
        text = render_decision(result)
        assert "Taking it returns" not in text

    def test_it_shows_the_cash_available_even_with_no_discount(self):
        # The cash is context whether or not there is a discount to
        # take. Hiding it because there is no decision to make would
        # leave the reader with a blank row.
        result = decide(an_invoice(terms=NET), funding(cash=42_000.00), TODAY)
        assert "42,000.00" in render_decision(result)

    def test_it_shows_the_cash_available(self):
        result = decide(an_invoice(), funding(cash=42_000.00), TODAY)
        assert "42,000.00" in render_decision(result)

    def test_it_shows_the_gain_when_there_is_one(self):
        cheap = funding(cash_yield=0.08, borrowing_rate=0.03)
        result = decide(an_invoice(), cheap, TODAY)
        text = render_decision(result)
        assert "Borrowed money earns" in text
        assert "43.84" in text

    def test_it_does_not_show_a_gain_line_when_there_is_no_gain(self):
        result = decide(an_invoice(), funding(), TODAY)
        assert "Borrowed money earns" not in render_decision(result)

    def test_it_does_not_show_the_total_value_twice(self):
        # With no gain, "Total value" and "Worth" are the same
        # number, and printing it twice reads as a mistake.
        result = decide(an_invoice(), funding(), TODAY)
        text = render_decision(result)
        assert "Total value" not in text

    def test_the_numbers_in_the_report_are_the_numbers_in_the_decision(self):
        result = decide(an_invoice(), funding(), TODAY)
        text = render_decision(result)
        assert f"{result.cost_of_paying_early:,.2f}" in text
        assert f"{result.net_benefit:,.2f}" in text

    def test_it_never_prints_a_negative_cost(self):
        cheap = funding(cash_yield=0.08, borrowing_rate=0.0)
        result = decide(an_invoice(), cheap, TODAY)
        text = render_decision(result)
        cost_line = line_with(text, "Paying early costs")
        assert "-" not in cost_line


class TestTheBatchReport:
    """The whole book, on the page."""

    def test_it_counts_the_invoices(self):
        invoices = [an_invoice(invoice_id="A"), an_invoice(invoice_id="B")]
        decisions = plan_batch(invoices, funding(), TODAY)
        assert "2" in render_batch(decisions)

    def test_it_says_how_many_to_take_and_how_many_to_wait(self):
        invoices = [
            an_invoice(invoice_id="A"),
            an_invoice(invoice_id="B", terms=TIGHT),
        ]
        decisions = plan_batch(invoices, funding(), TODAY)
        text = render_batch(decisions)
        assert "Take the discount" in text
        assert "Wait" in text

    def test_it_gives_the_discount_being_given_up_on_the_waited_ones(self):
        # Not the whole book's discount -- the discount on the
        # invoices being waited on.
        invoices = [
            an_invoice(amount=10_000.00, invoice_id="A"),
            an_invoice(amount=10_000.00, invoice_id="B", terms=TIGHT),
        ]
        decisions = plan_batch(invoices, funding(), TODAY)
        text = render_batch(decisions)
        assert "Giving up 10.00 of discount" in text

    def test_it_shows_the_total_value_when_there_is_a_gain(self):
        cheap = funding(cash_yield=0.08, borrowing_rate=0.03)
        decisions = plan_batch([an_invoice(invoice_id="A")], cheap, TODAY)
        text = render_batch(decisions)
        assert "Borrowed money earns" in text
        assert "Total value" in text

    def test_it_counts_the_invoices_with_nothing_to_decide(self):
        invoices = [
            an_invoice(invoice_id="A"),
            an_invoice(invoice_id="B", terms=NET),
        ]
        decisions = plan_batch(invoices, funding(), TODAY)
        text = render_batch(decisions)
        assert "Nothing to decide" in text

    def test_the_take_total_is_the_sum_of_the_decisions(self):
        invoices = [an_invoice(invoice_id="A"), an_invoice(invoice_id="B")]
        decisions = plan_batch(invoices, funding(), TODAY)
        expected = sum(
            d.net_benefit for d in decisions if d.decision is Outcome.TAKE_DISCOUNT
        )
        assert f"{expected:,.2f}" in render_batch(decisions)

    def test_it_says_the_discount_is_not_free_money(self):
        decisions = plan_batch([an_invoice(invoice_id="A")], funding(), TODAY)
        assert "not free money" in render_batch(decisions)


class TestTheSummary:
    """One line for a log."""

    def test_it_says_how_many_invoices(self):
        decisions = plan_batch([an_invoice(invoice_id="A")], funding(), TODAY)
        assert "1 invoice(s)" in render_summary(decisions)

    def test_it_says_how_much_to_take(self):
        decisions = plan_batch([an_invoice(invoice_id="A")], funding(), TODAY)
        text = render_summary(decisions)
        assert "worth taking" in text
        assert "200.00" in text

    def test_it_is_one_line(self):
        decisions = plan_batch([an_invoice(invoice_id="A")], funding(), TODAY)
        assert len(render_summary(decisions).strip().splitlines()) == 1


class TestTheTermsTable:
    """What the terms cost, per year."""

    def test_it_lists_every_invoice(self):
        invoices = [
            an_invoice(invoice_id="A", terms=CLASSIC),
            an_invoice(invoice_id="B", terms=NET),
        ]
        text = render_invoice_list(invoices)
        assert "Ardley Kitchen Supply" in text

    def test_it_shows_the_terms_as_the_supplier_writes_them(self):
        text = render_invoice_list([an_invoice(terms=CLASSIC)])
        assert "2/10 net 30" in text

    def test_it_shows_the_annualised_cost_of_waiting(self):
        text = render_invoice_list([an_invoice(terms=CLASSIC)])
        assert "36.50%" in text

    def test_it_says_there_is_nothing_to_show_for_no_invoices(self):
        assert "nothing to show" in render_invoice_list([])

    def test_it_explains_the_rate_is_per_year(self):
        text = render_invoice_list([an_invoice(terms=CLASSIC)])
        assert "per year" in text

    def test_a_fractional_discount_is_written_out(self):
        odd = PaymentTerms(discount_rate=0.015, discount_days=20, net_days=45)
        text = render_invoice_list([an_invoice(terms=odd)])
        assert "1.5/20 net 45" in text
