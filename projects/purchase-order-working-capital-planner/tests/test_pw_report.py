"""What the report says, and what it must not say.

A report that shows a figure must not contradict the engine, and a
report that puts two different numbers in the same column must say
which is which. These tests hold the report to both.
"""

from __future__ import annotations

from datetime import date

import pytest

from purch import (
    Funding,
    Outcome,
    PurchaseOrder,
    Recurrence,
    plan,
    render_order,
    render_plan,
)

JAN = date(2026, 1, 1)


def funding(**kwargs) -> Funding:
    """A business with cash earning 8%, borrowing at 12%."""
    values = {
        "available_cash": 250_000.0,
        "cash_yield": 0.08,
        "borrowing_rate": 0.12,
        "standard_net_days": 30,
    }
    values.update(kwargs)
    return Funding(**values)


def order(**kwargs) -> PurchaseOrder:
    """One order, with sensible defaults."""
    values = {
        "order_id": "PO-1",
        "supplier_name": "Gower Toolworks",
        "amount": 48_000.0,
        "order_date": JAN,
        "invoice_date": JAN,
        "net_days": 30,
    }
    values.update(kwargs)
    return PurchaseOrder(**values)


def a_book() -> list[PurchaseOrder]:
    """A book with one of everything."""
    return [
        order(order_id="PO-1001", amount=48_000.0, net_days=30,
              discount_rate=0.02, discount_days=10, recurrence=Recurrence(12),
              interval_days=30),
        order(order_id="PO-1002", supplier_name="Cardew Software", amount=15_000.0,
              net_days=30, discount_rate=0.005, discount_days=7,
              recurrence=Recurrence(12), interval_days=30),
        order(order_id="PO-1003", supplier_name="Fenner Freight", amount=21_000.0,
              net_days=60, max_delay_days=30, recurrence=Recurrence(12),
              interval_days=30),
        order(order_id="PO-1004", supplier_name="Halloway Print", amount=9_000.0,
              net_days=45, discount_rate=0.015, discount_days=20,
              recurrence=Recurrence(4), interval_days=91),
        order(order_id="PO-1005", supplier_name="Ardley Kitchen Supply",
              amount=32_500.0, net_days=15),
    ]


class TestThePlanReport:
    def test_the_report_names_the_book(self):
        text = render_plan(plan(a_book(), funding()))
        assert "THE BOOK OF PURCHASE ORDERS" in text

    def test_the_report_shows_the_cash_the_book_sends_out(self):
        result = plan(a_book(), funding())
        text = render_plan(result)
        assert "The cash it sends out a year" in text
        assert f"{result.total_outflow:,.2f}" in text

    def test_the_report_shows_the_peak_working_capital(self):
        result = plan(a_book(), funding())
        text = render_plan(result)
        assert "The most tied up at once" in text
        assert f"{result.peak_working_capital:,.2f}" in text

    def test_the_report_shows_the_average_working_capital(self):
        result = plan(a_book(), funding())
        text = render_plan(result)
        assert "The average tied up" in text
        assert f"{result.average_working_capital:,.2f}" in text

    def test_the_peak_and_the_average_are_not_the_same_number(self):
        """Two figures, two columns, never confused."""
        result = plan(a_book(), funding())
        assert result.peak_working_capital != result.average_working_capital
        text = render_plan(result)
        assert f"{result.peak_working_capital:,.2f}" in text
        assert f"{result.average_working_capital:,.2f}" in text

    def test_the_report_shows_the_heaviest_day(self):
        """In the numbers block, with its amount and its date.

        The verdict also mentions the heaviest day, so the assertion
        has to look at the numbers block on its own -- otherwise the
        line could be dropped from the table and the test would still
        pass on the verdict's mention of it.
        """
        result = plan(a_book(), funding())
        text = render_plan(result)
        numbers = text.split("THE NUMBERS")[1].split("THE VERDICT")[0]
        assert "The heaviest single day" in numbers
        assert f"{result.peak_payment:,.2f}" in numbers
        assert result.peak_payment_day.isoformat() in numbers

    def test_the_report_shows_the_verdict(self):
        result = plan(a_book(), funding())
        text = render_plan(result)
        assert "THE VERDICT" in text
        assert "PO-1001" in text

    def test_the_report_lists_the_worth_moving(self):
        result = plan(a_book(), funding())
        text = render_plan(result)
        assert "WHAT TO MOVE" in text
        assert "PO-1003" in text

    def test_the_worth_moving_are_ordered_by_money_on_the_page(self):
        """The page must list them by value, not by name.

        The names and the values have to disagree for this to be a
        test: PO-1003 is worth less than PO-1001 but comes first
        alphabetically, so a page that sorted by name would put them
        the other way round.
        """
        result = plan(a_book(), funding())
        worth = result.worth_moving
        assert worth[0].order.order_id == "PO-1001"
        assert worth[1].order.order_id == "PO-1003"
        text = render_plan(result)
        table = text.split("WHAT TO MOVE")[1].split("EVERY ORDER")[0]
        assert table.index("PO-1001") < table.index("PO-1003")

    def test_the_report_lists_every_order(self):
        result = plan(a_book(), funding())
        text = render_plan(result)
        assert "EVERY ORDER" in text
        for o in a_book():
            assert o.order_id in text

    def test_the_report_says_which_purchase_comes_round_often(self):
        result = plan(a_book(), funding())
        text = render_plan(result)
        assert "monthly" in text
        assert "quarterly" in text
        assert "once" in text

    def test_the_report_explains_what_worth_a_year_means(self):
        """The footer explains the column, not just the table.

        The words appear twice on the page -- once under the table and
        once in the footer -- so the assertion has to name the footer's
        wording, or it passes whether or not the footer is there.
        """
        result = plan(a_book(), funding())
        text = render_plan(result)
        footer = text.split("EVERY ORDER")[1]
        assert "is counted as many times as it comes round" in footer

    def test_a_short_business_is_told_it_is_short(self):
        result = plan(a_book(), funding(available_cash=40_000.0))
        text = render_plan(result)
        assert "commits more than the business holds" in text

    def test_a_healthy_business_is_not_told_it_is_short(self):
        result = plan(a_book(), funding())
        text = render_plan(result)
        assert "commits more than the business holds" not in text

    def test_an_empty_book_does_not_break_the_report(self):
        text = render_plan(plan([], funding()))
        assert "THE BOOK OF PURCHASE ORDERS" in text

    def test_the_report_says_when_nothing_is_worth_moving(self):
        result = plan([order(net_days=15)], funding())
        text = render_plan(result)
        assert "Nothing in the book is worth moving" in text


class TestTheOrderReport:
    def test_the_report_names_the_order(self):
        result = plan(a_book(), funding())
        text = render_order(result.worth_moving[0])
        assert "PO-1001" in text
        assert "Gower Toolworks" in text

    def test_the_report_shows_the_terms(self):
        result = plan(a_book(), funding())
        text = render_order(result.worth_moving[0])
        assert "2/10 net 30" in text

    def test_the_report_shows_both_values(self):
        """One occurrence and a year are different numbers."""
        result = plan(a_book(), funding())
        pull = result.worth_moving[0]
        text = render_order(pull)
        assert "What one move is worth" in text
        assert "What it is worth a year" in text
        assert f"{pull.value_per_occurrence:,.2f}" in text
        assert f"{pull.annual_value:,.2f}" in text

    def test_the_one_value_and_the_annual_value_are_not_the_same(self):
        result = plan(a_book(), funding())
        pull = result.worth_moving[0]
        assert pull.value_per_occurrence != pull.annual_value

    def test_the_report_says_which_way_the_cash_moves(self):
        result = plan(a_book(), funding())
        text = render_order(result.worth_moving[0])
        assert "20 earlier" in text

    def test_a_push_back_says_the_cash_moves_later(self):
        result = plan(a_book(), funding())
        late = [p for p in result.worth_moving if p.outcome is Outcome.PUSH_BACK]
        text = render_order(late[0])
        assert "later" in text

    def test_the_report_shows_the_verdict(self):
        result = plan(a_book(), funding())
        text = render_order(result.worth_moving[0])
        assert "THE VERDICT" in text
        assert "takes the discount of" in text


class TestTheReasons:
    def test_a_discount_that_costs_more_than_it_pays_says_so(self):
        result = plan(a_book(), funding())
        text = render_plan(result)
        assert "the discount costs more to capture than it pays" in text

    def test_an_order_with_nothing_to_move_says_so(self):
        result = plan(a_book(), funding())
        text = render_plan(result)
        assert "nothing to move: no discount, no room to pay late" in text

    def test_a_pay_early_row_says_early(self):
        result = plan(a_book(), funding())
        text = render_plan(result)
        assert "pay early on 2026-01-11" in text

    def test_a_pay_late_row_says_late(self):
        result = plan(a_book(), funding())
        text = render_plan(result)
        assert "pay late on 2026-04-01" in text

    def test_the_reason_does_not_contradict_the_outcome(self):
        """A row that says pay early must be a pull-forward."""
        result = plan(a_book(), funding())
        text = render_plan(result)
        for pull in result.pulls:
            if "pay early" in text.split(pull.order.order_id)[-1][:80]:
                assert pull.outcome is Outcome.PULL_FORWARD


class TestTheFormatting:
    def test_the_report_is_not_empty(self):
        text = render_plan(plan(a_book(), funding()))
        assert len(text) > 500

    def test_the_report_has_no_line_over_a_hundred_characters(self):
        text = render_plan(plan(a_book(), funding()))
        for line in text.splitlines():
            assert len(line) <= 100, line

    def test_the_order_report_has_no_line_over_a_hundred_characters(self):
        result = plan(a_book(), funding())
        text = render_order(result.worth_moving[0])
        for line in text.splitlines():
            assert len(line) <= 100, line

    def test_the_money_is_printed_with_two_decimals(self):
        result = plan(a_book(), funding())
        text = render_plan(result)
        assert f"{result.total_outflow:,.2f}" in text

    def test_the_report_states_the_rate_the_money_costs(self):
        result = plan(a_book(), funding())
        text = render_plan(result)
        assert "8.00%" in text

    def test_a_business_that_borrows_is_printed_at_the_borrowing_rate(self):
        result = plan(a_book(), funding(available_cash=0.0))
        text = render_plan(result)
        assert "12.00%" in text
