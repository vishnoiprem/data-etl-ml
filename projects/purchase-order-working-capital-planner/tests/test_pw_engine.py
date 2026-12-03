"""The engine: when the cash goes out, and what is worth moving.

Every test here pins one rule. The rules were found by running the
engine against books worked out by hand, and a test that cannot fail
on the broken code is not guarding anything -- so the defects are
listed in `check_pw_regressions.py` and put back one at a time.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from purch import (
    Funding,
    Occurrence,
    Outcome,
    Plan,
    Pull,
    PurchaseOrder,
    Recurrence,
    cash_on_hand,
    cash_schedule,
    cost_of_money_for,
    occurrences_of,
    plan,
    pull,
    value_of_moving,
    working_capital,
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


class TestTheDates:
    def test_the_cash_goes_out_on_the_invoice_date_plus_the_terms(self):
        o = order(invoice_date=date(2026, 3, 10), net_days=45)
        assert o.due_date == date(2026, 4, 24)

    def test_the_order_date_is_not_the_date_the_cash_goes_out(self):
        o = order(order_date=JAN, invoice_date=date(2026, 2, 1), net_days=30)
        assert o.order_date != o.due_date
        assert o.due_date == date(2026, 3, 3)

    def test_the_discount_can_be_taken_on_its_last_day(self):
        o = order(invoice_date=JAN, net_days=30, discount_rate=0.02, discount_days=10)
        assert o.discount_date == date(2026, 1, 11)

    def test_the_latest_date_is_the_due_date_plus_the_delay(self):
        o = order(invoice_date=JAN, net_days=30, max_delay_days=15)
        assert o.latest_date == date(2026, 2, 15)

    def test_the_cash_cannot_go_out_before_the_invoice_is_raised(self):
        o = order(invoice_date=JAN)
        assert o.earliest_date == JAN

    def test_a_discount_window_cannot_run_past_the_due_date(self):
        with pytest.raises(ValueError, match="cannot run past the day"):
            order(net_days=10, discount_rate=0.02, discount_days=20)

    def test_a_negative_amount_is_refused(self):
        with pytest.raises(ValueError, match="cannot be negative"):
            order(amount=-1.0)

    def test_a_negative_term_is_refused(self):
        with pytest.raises(ValueError, match="cannot be negative"):
            order(net_days=-1)

    def test_a_discount_is_a_share_of_the_invoice(self):
        with pytest.raises(ValueError, match="share of the invoice"):
            order(discount_rate=1.5, discount_days=1)


class TestTheTerms:
    def test_plain_net_terms_are_written_the_way_a_supplier_writes_them(self):
        assert order(net_days=30).as_text() == "net 30"

    def test_discount_terms_are_written_the_way_a_supplier_writes_them(self):
        o = order(net_days=30, discount_rate=0.02, discount_days=10)
        assert o.as_text() == "2/10 net 30"

    def test_a_fractional_discount_is_written_out(self):
        o = order(net_days=45, discount_rate=0.015, discount_days=20)
        assert o.as_text() == "1.5/20 net 45"

    def test_the_discount_is_worth_a_share_of_the_amount(self):
        o = order(amount=48_000.0, discount_rate=0.02, discount_days=10)
        assert o.discount == pytest.approx(960.0)

    def test_the_net_amount_is_what_the_business_pays(self):
        o = order(amount=48_000.0, discount_rate=0.02, discount_days=10)
        assert o.net_amount == pytest.approx(47_040.0)

    def test_an_order_with_no_discount_says_so(self):
        assert not order().has_discount

    def test_an_order_with_a_rate_but_no_window_offers_no_discount(self):
        assert not order(discount_rate=0.02, discount_days=0).has_discount


class TestTheRecurrence:
    def test_a_one_off_purchase_comes_round_once(self):
        o = order(recurrence=Recurrence(1))
        assert len(o.occurrences()) == 1

    def test_a_monthly_purchase_comes_round_twelve_times(self):
        o = order(recurrence=Recurrence(12), interval_days=30)
        assert len(o.occurrences()) == 12

    def test_each_occurrence_has_its_own_invoice_date(self):
        o = order(recurrence=Recurrence(3), interval_days=10)
        dates = [x.invoice_date for x in o.occurrences()]
        assert dates == [JAN, date(2026, 1, 11), date(2026, 1, 21)]

    def test_each_occurrence_has_its_own_due_date(self):
        o = order(recurrence=Recurrence(3), interval_days=10, net_days=30)
        dues = [x.due_date for x in o.occurrences()]
        assert dues == [date(2026, 1, 31), date(2026, 2, 10), date(2026, 2, 20)]

    def test_a_purchase_cannot_come_round_less_than_once_a_year(self):
        with pytest.raises(ValueError, match="at least once a year"):
            Recurrence(0)

    def test_a_recurring_purchase_says_how_often_it_comes_round(self):
        assert Recurrence(12).as_text() == "monthly"
        assert Recurrence(1).as_text() == "once"


class TestTheCostOfMoney:
    def test_cash_in_hand_is_worth_the_cash_yield(self):
        assert cost_of_money_for(funding()) == pytest.approx(0.08)

    def test_a_business_with_no_cash_borrows(self):
        f = funding(available_cash=0.0)
        assert cost_of_money_for(f) == pytest.approx(0.12)

    def test_cash_that_earns_nothing_is_valued_at_the_borrowing_rate(self):
        f = funding(cash_yield=0.0)
        assert cost_of_money_for(f) == pytest.approx(0.12)


class TestTheSchedule:
    def test_the_cash_goes_out_on_the_due_date(self):
        o = order(invoice_date=JAN, net_days=30)
        assert cash_schedule([o]) == {date(2026, 1, 31): 48_000.0}

    def test_two_orders_due_on_the_same_day_are_added_together(self):
        a = order(order_id="A", invoice_date=JAN, net_days=30)
        b = order(order_id="B", invoice_date=JAN, net_days=30, amount=2_000.0)
        assert cash_schedule([a, b]) == {date(2026, 1, 31): 50_000.0}

    def test_a_day_with_no_payment_is_not_in_the_schedule(self):
        o = order(invoice_date=JAN, net_days=30)
        assert len(cash_schedule([o])) == 1

    def test_a_payment_after_the_horizon_is_not_counted(self):
        o = order(invoice_date=JAN, net_days=30)
        assert cash_schedule([o], horizon_days=10) == {}

    def test_a_monthly_purchase_puts_twelve_payments_on_the_schedule(self):
        o = order(recurrence=Recurrence(12), interval_days=30)
        schedule = cash_schedule([o])
        assert len(schedule) == 12
        assert sum(schedule.values()) == pytest.approx(576_000.0)

    def test_the_schedule_totals_the_books_outflow(self):
        o = order(recurrence=Recurrence(12), interval_days=30)
        result = plan([o], funding())
        assert result.total_outflow == pytest.approx(sum(result.schedule.values()))


class TestTheOccurrences:
    def test_the_book_is_a_list_of_occurrences(self):
        o = order(recurrence=Recurrence(4), interval_days=30)
        found = occurrences_of([o])
        assert len(found) == 4
        assert all(isinstance(x, Occurrence) for x in found)

    def test_the_occurrences_are_in_date_order(self):
        o = order(recurrence=Recurrence(6), interval_days=20)
        found = occurrences_of([o])
        dates = [x.invoice_date for x in found]
        assert dates == sorted(dates)

    def test_an_occurrence_carries_the_amount_of_its_order(self):
        o = order(amount=1_234.0)
        assert o.occurrences()[0].amount == pytest.approx(1_234.0)


class TestTheWorkingCapital:
    def test_the_cash_is_tied_up_between_the_invoice_and_the_payment(self):
        o = order(invoice_date=JAN, net_days=30)
        series, peak, peak_date, average = working_capital([o])
        assert series[JAN] == pytest.approx(48_000.0)
        assert series[date(2026, 1, 30)] == pytest.approx(48_000.0)
        assert series[date(2026, 1, 31)] == pytest.approx(0.0)

    def test_the_peak_is_the_most_tied_up_at_once(self):
        a = order(order_id="A", amount=48_000.0, invoice_date=JAN, net_days=30)
        b = order(order_id="B", amount=32_500.0, invoice_date=date(2026, 1, 15),
                  net_days=15)
        _, peak, peak_date, _ = working_capital([a, b])
        assert peak == pytest.approx(80_500.0)
        assert peak_date == date(2026, 1, 15)

    def test_the_working_capital_clears_when_the_invoice_is_paid(self):
        o = order(invoice_date=JAN, net_days=30)
        series, _, _, _ = working_capital([o])
        assert series[max(series)] == pytest.approx(0.0)

    def test_an_invoice_paid_after_the_horizon_is_left_out(self):
        o = order(invoice_date=JAN, net_days=400)
        series, peak, _, average = working_capital([o])
        assert all(v == pytest.approx(0.0) for v in series.values())
        assert peak == pytest.approx(0.0)

    def test_a_monthly_purchase_ties_up_the_amount_all_year(self):
        o = order(recurrence=Recurrence(12), interval_days=30)
        _, peak, _, average = working_capital([o])
        assert peak == pytest.approx(48_000.0)
        assert average > 40_000.0

    def test_a_steady_book_carries_more_than_a_one_shot_book(self):
        steady = [
            order(order_id="A", invoice_date=JAN, net_days=90),
            order(order_id="B", invoice_date=date(2026, 4, 1), net_days=90),
            order(order_id="C", invoice_date=date(2026, 7, 1), net_days=90),
            order(order_id="D", invoice_date=date(2026, 10, 1), net_days=90),
        ]
        _, _, _, steady_average = working_capital(steady)
        _, _, _, one_average = working_capital([steady[0]])
        assert steady_average > one_average * 3


class TestTheSpareCash:
    def test_the_spare_cash_is_what_is_held_less_what_is_committed(self):
        committed = {JAN: 48_000.0}
        series = cash_on_hand(committed, 100_000.0, start=JAN)
        assert series[JAN] == pytest.approx(52_000.0)

    def test_a_day_with_nothing_committed_leaves_the_cash_alone(self):
        committed = {JAN: 48_000.0}
        series = cash_on_hand(committed, 100_000.0, start=JAN)
        assert series[date(2026, 1, 2)] == pytest.approx(100_000.0)

    def test_a_book_that_commits_more_than_the_business_holds_is_short(self):
        o = order(invoice_date=JAN, net_days=30)
        result = plan([o], funding(available_cash=40_000.0))
        assert result.has_shortfall
        assert result.lowest_balance == pytest.approx(-8_000.0)

    def test_a_healthy_book_has_no_shortfall(self):
        o = order(invoice_date=JAN, net_days=30)
        result = plan([o], funding(available_cash=250_000.0))
        assert not result.has_shortfall
        assert result.lowest_balance == pytest.approx(202_000.0)

    def test_the_shortfall_is_the_deepest_the_hole_gets(self):
        """Not the balance on the first bad day: the worst of it.

        A book that keeps committing goes from 50,000 short to 100,000
        short, and the figure worth quoting is the 100,000. Quoting
        the 50,000 would name the smallest number in the series.
        """
        book = [
            order(order_id="A", amount=30_000.0, invoice_date=JAN, net_days=30,
                  recurrence=Recurrence(6), interval_days=60),
            order(order_id="B", amount=120_000.0,
                  invoice_date=date(2026, 6, 1), net_days=30),
        ]
        result = plan(book, funding(available_cash=50_000.0))
        assert result.shortfall_date == date(2026, 6, 1)
        assert result.lowest_date == date(2026, 6, 30)
        assert result.shortfall == pytest.approx(100_000.0)

    def test_the_shortfall_is_not_the_balance_on_the_first_bad_day(self):
        book = [
            order(order_id="A", amount=30_000.0, invoice_date=JAN, net_days=30,
                  recurrence=Recurrence(6), interval_days=60),
            order(order_id="B", amount=120_000.0,
                  invoice_date=date(2026, 6, 1), net_days=30),
        ]
        result = plan(book, funding(available_cash=50_000.0))
        first_bad = result.cash_series[result.shortfall_date]
        assert result.shortfall != pytest.approx(-first_bad)

    def test_the_spare_cash_is_not_the_bank_balance(self):
        """The business buys and sells. Its bank does not empty."""
        o = order(invoice_date=JAN, net_days=30, recurrence=Recurrence(12),
                  interval_days=30)
        result = plan([o], funding(available_cash=250_000.0))
        assert result.lowest_balance > 0
        assert result.total_outflow > 500_000.0


class TestTheValueOfMoving:
    def test_moving_forward_costs_the_cash_it_takes(self):
        o = order(amount=48_000.0, invoice_date=JAN, net_days=30)
        first = o.occurrences()[0]
        value = value_of_moving(first, date(2026, 1, 11), 0.08)
        assert value == pytest.approx(-48_000.0 * 0.08 * (20 / 365))

    def test_moving_back_is_worth_the_use_of_the_cash(self):
        o = order(amount=21_000.0, invoice_date=JAN, net_days=60, max_delay_days=30)
        first = o.occurrences()[0]
        value = value_of_moving(first, first.latest_date, 0.08)
        assert value == pytest.approx(21_000.0 * 0.08 * (30 / 365))

    def test_the_discount_is_added_to_the_value(self):
        o = order(amount=48_000.0, invoice_date=JAN, net_days=30,
                  discount_rate=0.02, discount_days=10)
        first = o.occurrences()[0]
        without = value_of_moving(first, first.discount_date, 0.08)
        with_discount = value_of_moving(first, first.discount_date, 0.08, 960.0)
        assert with_discount - without == pytest.approx(960.0)


class TestThePull:
    def test_a_discount_worth_taking_is_taken(self):
        o = order(amount=48_000.0, invoice_date=JAN, net_days=30,
                  discount_rate=0.02, discount_days=10)
        result = pull(o, funding())
        assert result.outcome is Outcome.PULL_FORWARD
        assert result.moved_date == date(2026, 1, 11)

    def test_the_discount_captured_is_the_discount_on_the_invoice(self):
        o = order(amount=48_000.0, invoice_date=JAN, net_days=30,
                  discount_rate=0.02, discount_days=10)
        result = pull(o, funding())
        assert result.discount_captured == pytest.approx(960.0)

    def test_a_discount_that_costs_more_than_it_pays_is_not_taken(self):
        o = order(amount=15_000.0, invoice_date=JAN, net_days=30,
                  discount_rate=0.005, discount_days=7)
        result = pull(o, funding())
        assert result.outcome is Outcome.LEAVE

    def test_the_reason_says_the_discount_costs_more_than_it_pays(self):
        o = order(amount=15_000.0, invoice_date=JAN, net_days=30,
                  discount_rate=0.005, discount_days=7)
        result = pull(o, funding())
        assert "worth less than it takes to capture" in result.reason

    def test_a_supplier_who_will_wait_is_pushed_back(self):
        o = order(invoice_date=JAN, net_days=60, max_delay_days=30,
                  recurrence=Recurrence(12))
        result = pull(o, funding())
        assert result.outcome is Outcome.PUSH_BACK
        assert result.moved_date == date(2026, 4, 1)

    def test_pushing_back_captures_no_discount(self):
        o = order(invoice_date=JAN, net_days=60, max_delay_days=30,
                  recurrence=Recurrence(12))
        result = pull(o, funding())
        assert result.discount_captured == pytest.approx(0.0)

    def test_the_days_moved_are_counted_from_the_due_date(self):
        o = order(invoice_date=JAN, net_days=60, max_delay_days=30,
                  recurrence=Recurrence(12))
        result = pull(o, funding())
        assert result.days_moved == -30

    def test_an_order_with_nothing_to_move_is_left_alone(self):
        o = order(invoice_date=JAN, net_days=15)
        result = pull(o, funding())
        assert result.outcome is Outcome.LEAVE
        assert result.annual_value == pytest.approx(0.0)

    def test_the_reason_for_nothing_to_move_says_so(self):
        o = order(invoice_date=JAN, net_days=15)
        result = pull(o, funding())
        assert "nothing to move" in result.reason

    def test_the_value_of_a_move_is_what_one_occurrence_is_worth(self):
        o = order(amount=48_000.0, invoice_date=JAN, net_days=30,
                  discount_rate=0.02, discount_days=10)
        result = pull(o, funding())
        assert result.value_per_occurrence == pytest.approx(749.589041, abs=0.001)

    def test_the_annual_value_counts_the_purchase_as_many_times_as_it_comes_round(
        self,
    ):
        o = order(amount=48_000.0, invoice_date=JAN, net_days=30,
                  discount_rate=0.02, discount_days=10, recurrence=Recurrence(12))
        result = pull(o, funding())
        assert result.annual_value == pytest.approx(
            result.value_per_occurrence * 12
        )

    def test_a_purchase_too_small_to_move_is_left_alone(self):
        o = order(amount=1_000.0, invoice_date=JAN, net_days=30,
                  discount_rate=0.02, discount_days=10)
        result = pull(o, funding())
        assert result.outcome is Outcome.LEAVE
        assert "not worth the business's time" in result.reason

    def test_a_monthly_purchase_too_small_once_is_worth_moving_yearly(self):
        """2,000 a month at 2/10 is 31.23 a month, 374.80 a year."""
        o = order(amount=2_000.0, invoice_date=JAN, net_days=30,
                  discount_rate=0.02, discount_days=10, recurrence=Recurrence(12))
        result = pull(o, funding())
        assert result.outcome is Outcome.PULL_FORWARD
        assert result.annual_value > 250.0

    def test_a_monthly_purchase_too_small_a_year_is_left_alone(self):
        """1,000 a month at 2/10 is 15.62 a month, 187.40 a year."""
        o = order(amount=1_000.0, invoice_date=JAN, net_days=30,
                  discount_rate=0.02, discount_days=10, recurrence=Recurrence(12))
        result = pull(o, funding())
        assert result.outcome is Outcome.LEAVE

    def test_the_threshold_is_applied_to_the_annual_value(self):
        """The same move, once a year and monthly, is judged differently."""
        once = order(amount=1_000.0, invoice_date=JAN, net_days=30,
                     discount_rate=0.02, discount_days=10)
        monthly = order(amount=1_000.0, invoice_date=JAN, net_days=30,
                        discount_rate=0.02, discount_days=10,
                        recurrence=Recurrence(12))
        one_result = pull(once, funding())
        twelve_result = pull(monthly, funding())
        assert one_result.annual_value == pytest.approx(0.0)
        assert one_result.value_per_occurrence < 250.0
        assert twelve_result.value_per_occurrence < 250.0

    def test_a_business_that_cannot_borrow_prefers_to_pay_late(self):
        """No cash, so the money costs 12% and holding it is worth more."""
        o = order(invoice_date=JAN, net_days=60, max_delay_days=30)
        result = pull(o, funding(available_cash=0.0))
        assert result.outcome is Outcome.PUSH_BACK

    def test_the_better_of_the_two_moves_is_chosen(self):
        o = order(amount=48_000.0, invoice_date=JAN, net_days=30,
                  discount_rate=0.02, discount_days=10, max_delay_days=30)
        result = pull(o, funding())
        assert result.outcome is Outcome.PULL_FORWARD

    def test_the_days_moved_are_positive_when_the_cash_moves_earlier(self):
        o = order(amount=48_000.0, invoice_date=JAN, net_days=30,
                  discount_rate=0.02, discount_days=10)
        result = pull(o, funding())
        assert result.days_moved == 20

    def test_the_days_moved_are_negative_when_the_cash_moves_later(self):
        o = order(invoice_date=JAN, net_days=60, max_delay_days=30,
                  recurrence=Recurrence(12))
        result = pull(o, funding())
        assert result.days_moved == -30


class TestThePlan:
    def test_the_plan_holds_a_pull_for_every_order(self):
        orders = [
            order(order_id="A"),
            order(order_id="B", net_days=15),
        ]
        result = plan(orders, funding())
        assert len(result.pulls) == 2

    def test_the_worth_moving_are_ordered_by_money(self):
        """The names and the order of the names must not agree.

        If the fixtures were called Aardvark and Brackwell and the
        alphabet put them in the same order as their value, then a
        plan that sorted by name would pass this test. So the name of
        the worthier order comes *after* the name of the less worthy
        one.
        """
        worthier = order(order_id="Zebra", amount=48_000.0, net_days=30,
                         discount_rate=0.02, discount_days=10)
        lesser = order(order_id="Aardvark", amount=2_000.0, net_days=30,
                       discount_rate=0.02, discount_days=10,
                       recurrence=Recurrence(12))
        result = plan([worthier, lesser], funding())
        worth = result.worth_moving
        assert [p.order.order_id for p in worth] == ["Zebra", "Aardvark"]
        assert worth[0].annual_value > worth[1].annual_value

    def test_the_total_is_the_sum_of_the_worth_moving(self):
        a = order(order_id="A", amount=48_000.0, net_days=30, discount_rate=0.02,
                  discount_days=10)
        b = order(order_id="B", amount=21_000.0, net_days=60, max_delay_days=30)
        result = plan([a, b], funding())
        assert result.total_annual_value == pytest.approx(
            sum(p.annual_value for p in result.worth_moving)
        )

    def test_the_reason_names_the_worthiest_order(self):
        a = order(order_id="AAA", amount=48_000.0, net_days=30, discount_rate=0.02,
                  discount_days=10)
        result = plan([a], funding())
        assert "AAA" in result.reason

    def test_the_reason_says_when_nothing_is_worth_moving(self):
        a = order(order_id="AAA", net_days=15)
        result = plan([a], funding())
        assert "Nothing in the book is worth moving" in result.reason

    def test_the_reason_names_the_heaviest_day(self):
        a = order(order_id="A", invoice_date=JAN, net_days=30)
        result = plan([a], funding())
        assert "heaviest day" in result.reason
        assert "2026-01-31" in result.reason

    def test_an_empty_book_does_not_break_the_plan(self):
        result = plan([], funding())
        assert result.pulls == []
        assert result.schedule == {}

    def test_the_heaviest_day_is_the_biggest_payment(self):
        a = order(order_id="A", amount=48_000.0, invoice_date=JAN, net_days=30)
        b = order(order_id="B", amount=32_500.0, invoice_date=date(2026, 1, 15),
                  net_days=15)
        result = plan([a, b], funding())
        assert result.peak_payment == pytest.approx(48_000.0)
        assert result.peak_payment_day == date(2026, 1, 31)


class TestTheModel:
    def test_the_pull_is_frozen(self):
        """A pull that could be changed after the fact is not a record."""
        o = order()
        result = pull(o, funding())
        with pytest.raises(Exception):
            result.annual_value = 1.0  # type: ignore[misc]

    def test_the_order_is_frozen(self):
        o = order()
        with pytest.raises(Exception):
            o.amount = 1.0  # type: ignore[misc]

    def test_the_pull_carries_its_order(self):
        o = order()
        result = pull(o, funding())
        assert result.order is o

    def test_a_pull_defaults_to_leaving_the_order_alone(self):
        p = Pull(order=order())
        assert p.outcome is Outcome.LEAVE
        assert p.annual_value == pytest.approx(0.0)

    def test_an_empty_plan_has_nothing_worth_moving(self):
        p = Plan()
        assert p.worth_moving == []
        assert p.total_annual_value == pytest.approx(0.0)

    def test_the_window_starts_at_the_earliest_invoice(self):
        a = order(order_id="A", invoice_date=date(2026, 3, 1))
        result = plan([a], funding())
        assert min(result.schedule) >= date(2026, 3, 31)


class TestTheHorizon:
    def test_the_horizon_limits_the_schedule(self):
        o = order(invoice_date=JAN, net_days=30, recurrence=Recurrence(12),
                  interval_days=30)
        schedule = cash_schedule([o], horizon_days=90)
        assert len(schedule) == 3

    def test_a_payment_after_the_horizon_is_not_in_the_schedule(self):
        o = order(invoice_date=JAN, net_days=30, recurrence=Recurrence(12),
                  interval_days=30)
        schedule = cash_schedule([o], horizon_days=45)
        assert max(schedule) == date(2026, 1, 31)

    def test_the_working_capital_stops_at_the_horizon(self):
        o = order(invoice_date=JAN, net_days=30)
        series, _, _, _ = working_capital([o], horizon_days=60)
        assert max(series) == JAN + timedelta(days=60)
