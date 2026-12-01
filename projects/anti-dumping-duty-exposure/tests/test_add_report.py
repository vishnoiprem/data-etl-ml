"""What the reader sees.

The report is where numbers become advice. The rules it has to obey
are about the reader: every figure says which base it is on, the
deposit and the duty and what is still owed are three separate
numbers, and a capped measure is charged at two rates.
"""

from __future__ import annotations

from datetime import date

import pytest

from add import Order, Policy, Shipment, assess
from add.report import render_book, render_exposure, render_exposures, render_report

START = date(2026, 1, 1)
END = date(2026, 12, 31)


def make_order(**kwargs) -> Order:
    settings = {
        "order_id": "AD-1",
        "description": "stainless butt weld fittings",
        "cash_deposit_rate": 0.10,
        "final_rate": 0.40,
        "authority_unit_value": 10.0,
        "period_start": START,
        "period_end": END,
    }
    settings.update(kwargs)
    return Order(**settings)


def make_shipment(order: Order, **kwargs) -> Shipment:
    settings = {
        "order": order,
        "quantity": 1_000.0,
        "declared_unit_value": 10.0,
        "shipped_on": date(2026, 6, 30),
    }
    settings.update(kwargs)
    return Shipment(**settings)


def one(order: Order, shipment: Shipment, policy: Policy | None = None) -> str:
    """The report of a book with one shipment."""
    book = assess((shipment,), policy or Policy())
    return "\n".join(render_exposure(book.exposures[0]))


def text_of(book) -> str:
    return render_book(book)


class TestTheHeadline:
    """The figures at the top have to reconcile."""

    def test_the_headline_says_how_many_shipments_there_are(self):
        order = make_order()
        book = assess((make_shipment(order),))

        assert "1 shipments" in text_of(book)

    def test_the_headline_says_how_many_are_worth_acting_on(self):
        order = make_order()
        book = assess((make_shipment(order),))

        assert "1 of them worth acting on" in text_of(book)

    def test_the_headline_carries_the_money_still_owed(self):
        order = make_order()
        book = assess((make_shipment(order),))

        assert "3,000.00 is still owed" in text_of(book)

    def test_the_headline_names_the_worst_severity(self):
        order = make_order()
        book = assess((make_shipment(order),))

        assert "the worst of them is critical" in text_of(book)

    def test_an_empty_book_says_so(self):
        assert "no shipments to look at" in text_of(assess(()))

    def test_the_count_of_shipments_and_the_count_of_problems_agree(self):
        clear = make_order(order_id="AD-1", cash_deposit_rate=0.40, final_rate=0.40)
        bad = make_order(order_id="AD-2", cash_deposit_rate=0.10, final_rate=0.40)
        book = assess((make_shipment(clear), make_shipment(bad)))

        assert "2 shipments, 1 of them worth acting on" in text_of(book)


class TestTheBases:
    """Every figure says which base it is on."""

    def test_the_declared_value_is_shown(self):
        order = make_order()
        report = one(order, make_shipment(order, quantity=1_000.0, declared_unit_value=8.0))

        assert "declared value" in report
        assert "8,000.00" in report

    def test_the_authority_value_is_shown(self):
        order = make_order(authority_unit_value=12.0)
        report = one(order, make_shipment(order, declared_unit_value=10.0))

        assert "authority value" in report
        assert "12,000.00" in report

    def test_the_two_bases_are_both_shown(self):
        order = make_order(authority_unit_value=12.0)
        report = one(order, make_shipment(order, declared_unit_value=10.0))

        assert "declared value" in report
        assert "authority value" in report

    def test_the_ratio_of_the_two_bases_is_shown(self):
        order = make_order(authority_unit_value=12.0)
        report = one(order, make_shipment(order, declared_unit_value=10.0))

        assert "authority over declared" in report
        assert "1.20x" in report


class TestTheMoney:
    """The deposit, the duty and what is still owed are three numbers."""

    def test_the_cash_deposit_is_shown_at_its_rate(self):
        order = make_order(cash_deposit_rate=0.10)
        report = one(order, make_shipment(order, declared_unit_value=10.0))

        assert "cash deposit at 10.0%" in report
        assert "1,000.00" in report

    def test_the_final_duty_is_shown(self):
        order = make_order(final_rate=0.40)
        report = one(order, make_shipment(order, declared_unit_value=10.0))

        assert "final duty" in report
        assert "4,000.00" in report

    def test_the_deposit_already_paid_is_shown(self):
        order = make_order()
        report = one(order, make_shipment(order, deposit_paid=500.0))

        assert "deposit already paid" in report
        assert "500.00" in report

    def test_the_money_put_up_against_the_duty_is_shown(self):
        """D6: the covered amount is its own line.

        It is the deposit paid plus the cash deposit collected, and
        the reader has to be able to see it.
        """
        order = make_order(cash_deposit_rate=0.10)
        report = one(order, make_shipment(order, deposit_paid=500.0))

        assert "put up against it" in report
        assert "1,500.00" in report

    def test_what_is_still_owed_is_shown(self):
        order = make_order(cash_deposit_rate=0.10)
        report = one(order, make_shipment(order, deposit_paid=500.0))

        assert "still owed" in report
        assert "2,500.00" in report

    def test_the_cover_is_shown_as_a_percentage(self):
        order = make_order(cash_deposit_rate=0.10)
        report = one(order, make_shipment(order, deposit_paid=500.0))

        assert "the duty is covered by" in report
        assert "37.5%" in report


class TestTheCap:
    """A capped measure is charged at two rates."""

    def test_the_two_cap_rates_are_shown_separately(self):
        """D7: the total cannot be labelled with one rate.

        The duty on a capped shipment is two rates on two halves of
        the quantity, so showing "at 40.0%" would be false.
        """
        order = make_order(
            final_rate=0.40,
            under_cap_rate=0.10,
            cap_quantity=10_000.0,
            authority_unit_value=10.0,
        )
        shipment = make_shipment(order, quantity=4_000.0, cap_used_before=8_000.0)
        report = one(order, shipment)

        assert "duty under the cap at 10.0%" in report
        assert "duty over the cap at 40.0%" in report

    def test_the_two_cap_duties_add_up_to_the_final_duty(self):
        order = make_order(
            final_rate=0.40,
            under_cap_rate=0.10,
            cap_quantity=10_000.0,
            authority_unit_value=10.0,
        )
        shipment = make_shipment(order, quantity=4_000.0, cap_used_before=8_000.0)
        report = one(order, shipment)

        assert "2,000.00" in report
        assert "8,000.00" in report
        assert "10,000.00" in report

    def test_the_units_on_each_side_of_the_cap_are_shown(self):
        order = make_order(
            final_rate=0.40,
            under_cap_rate=0.10,
            cap_quantity=10_000.0,
            authority_unit_value=10.0,
        )
        shipment = make_shipment(order, quantity=4_000.0, cap_used_before=8_000.0)
        report = one(order, shipment)

        assert "under the cap" in report
        assert "over the cap" in report

    def test_an_order_with_no_cap_has_no_cap_lines(self):
        order = make_order(cap_quantity=0.0)
        report = one(order, make_shipment(order))

        assert "under the cap" not in report
        assert "over the cap" not in report


class TestEveryShipment:
    """Every shipment the tool judges is shown somewhere."""

    def test_every_shipment_appears_in_the_full_report(self):
        first = make_order(order_id="AD-1")
        second = make_order(order_id="AD-2")
        book = assess((make_shipment(first), make_shipment(second)))

        report = render_report(book)

        assert "AD-1" in report
        assert "AD-2" in report

    def test_every_shipment_appears_even_when_there_are_no_problems(self):
        order = make_order(cash_deposit_rate=0.40, final_rate=0.40)
        book = assess((make_shipment(order),))

        assert "AD-1" in render_exposures(book)

    def test_the_business_note_is_shown(self):
        order = make_order()
        shipment = make_shipment(order, note="the fittings we build frames with")
        report = one(order, shipment)

        assert "the fittings we build frames with" in report


class TestTheAdvice:
    """What the report tells the reader to do."""

    def test_the_action_is_shown(self):
        order = make_order()
        report = one(order, make_shipment(order))

        assert "WHAT TO DO" in report

    def test_the_status_and_severity_are_shown(self):
        order = make_order()
        report = one(order, make_shipment(order))

        assert "status" in report
        assert "exposure" in report
        assert "severity" in report
        assert "critical" in report

    def test_the_problems_are_listed_with_their_reason(self):
        order = make_order()
        book = assess((make_shipment(order),))
        report = render_book(book)

        assert "WHAT NEEDS ATTENTION" in report
        assert "AD-1" in report

    def test_the_actions_are_listed_against_each_order(self):
        order = make_order()
        book = assess((make_shipment(order),))
        report = render_book(book)

        assert "WHAT TO DO" in report
        assert "AD-1" in report

    def test_a_book_with_no_problems_says_nothing_needs_doing(self):
        order = make_order(cash_deposit_rate=0.40, final_rate=0.40)
        book = assess((make_shipment(order),))
        report = render_book(book)

        assert "nothing here is worth acting on" in report


class TestTheLegends:
    """The reader is told what the words mean."""

    def test_every_status_is_explained(self):
        from add.report import STATUS_MEANINGS
        from add import Status

        report = render_book(assess(()))
        for status, meaning in STATUS_MEANINGS:
            assert status.value in report
            assert meaning in report

    def test_every_severity_is_explained(self):
        from add.report import SEVERITY_MEANINGS

        report = render_book(assess(()))
        for severity, meaning in SEVERITY_MEANINGS:
            assert severity.value in report
            assert meaning in report

    def test_the_status_legend_does_not_call_the_covered_money_the_deposit(self):
        """D26: the legend has to use the same words as the report.

        The covered amount is the deposit paid plus the cash deposit
        collected. Calling it "the deposit" in the legend teaches the
        reader to read the figures wrongly.
        """
        report = render_book(assess(()))

        assert "the money put up against the duty" in report
        assert "the deposit will not cover the final assessment" not in report
        assert "the deposit covers the duty" not in report

    def test_the_legends_are_told_to_the_reader(self):
        report = render_book(assess(()))

        assert "WHAT THE STATUSES MEAN" in report
        assert "WHAT THE SEVERITIES MEAN" in report


class TestTheFormatting:
    """The figures are written the way a business writes them."""

    def test_money_has_two_decimals(self):
        from add.report import money

        assert money(1234.5) == "1,234.50"

    def test_money_has_thousands_separators(self):
        from add.report import money

        assert money(1_234_567.0) == "1,234,567.00"

    def test_a_rate_is_shown_as_a_percentage(self):
        from add.report import _rate

        assert _rate(0.125) == "12.5%"


class TestTheConsistency:
    """The report and the engine have to agree."""

    def test_the_money_in_the_report_is_the_money_in_the_engine(self):
        order = make_order(cash_deposit_rate=0.10, final_rate=0.40)
        shipment = make_shipment(order, quantity=1_000.0, deposit_paid=500.0)
        book = assess((shipment,))
        exposure = book.exposures[0]
        report = "\n".join(render_exposure(exposure))

        assert f"{exposure.shortfall:,.2f}" in report
        assert f"{exposure.covered:,.2f}" in report
        assert f"{exposure.final_duty:,.2f}" in report

    def test_the_headline_shortfall_is_the_sum_of_the_shipments(self):
        first = make_order(order_id="AD-1")
        second = make_order(order_id="AD-2")
        book = assess((make_shipment(first), make_shipment(second)))

        assert f"{book.total_shortfall:,.2f} is still owed" in render_book(book)
