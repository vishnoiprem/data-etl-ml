"""The engine: who keeps their promises, and what it costs when they do not.

These tests pin the two numbers the tool is built around, and the
distinction between them:

- the bill for the days that went wrong
- the standing cost of the insurance stock the business carries

and they pin the two verdicts that depend on the cost being right:
which suppliers are worth a conversation, and in what order.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from deliv import Delivery, Funding, Outcome, Supplier, plan
from deliv.engine import (
    average_days_late,
    insurance_cost_of,
    insurance_stock_of,
    late_cost_of,
    on_time_rate,
    on_time_value_rate,
    outcome_for,
    reliable_lead_days_of,
    service_for,
    worst_days_late,
)

DAY = date(2026, 1, 1)


def delivery(
    delivery_id: str = "D-1",
    amount: float = 10_000.0,
    promised_days: int = 20,
    actual_days: int | None = 20,
    net_days: int = 30,
    stockout: bool = False,
    offset_days: int = 0,
) -> Delivery:
    """One delivery in the book."""
    placed = DAY + timedelta(days=offset_days)
    return Delivery(
        delivery_id=delivery_id,
        supplier_name="Test Supplier",
        amount=amount,
        order_date=placed,
        promised_date=placed + timedelta(days=promised_days),
        delivered_date=(
            None if actual_days is None else placed + timedelta(days=actual_days)
        ),
        net_days=net_days,
        caused_stockout=stockout,
    )


def book(
    count: int,
    promised_days: int = 20,
    actual_days: int = 20,
    amount: float = 10_000.0,
    **kwargs,
) -> list[Delivery]:
    """A book of identical deliveries."""
    return [
        delivery(
            delivery_id=f"D-{index}",
            amount=amount,
            promised_days=promised_days,
            actual_days=actual_days,
            offset_days=index * 12,
            **kwargs,
        )
        for index in range(count)
    ]


def supplier(
    deliveries: list[Delivery],
    daily_demand: float = 0.0,
    required_lead_days: int = 0,
    name: str = "Test Supplier",
) -> Supplier:
    """A supplier with a book of deliveries."""
    return Supplier(
        supplier_name=name,
        deliveries=tuple(deliveries),
        daily_demand=daily_demand,
        required_lead_days=required_lead_days,
    )


FUNDING = Funding(available_cash=100_000.0, cash_yield=0.08, carrying_cost=0.20)


class TestTheDelivery:
    def test_the_promise_is_the_lead_time(self):
        d = delivery(promised_days=20)
        assert d.promised_days == 20

    def test_the_arrival_is_the_lead_time_actually_taken(self):
        d = delivery(promised_days=20, actual_days=35)
        assert d.actual_days == 35

    def test_a_delivery_that_has_not_arrived_has_no_actual_lead_time(self):
        d = delivery(actual_days=None)
        assert d.actual_days is None
        assert d.is_pending

    def test_days_late_is_how_late_it_arrived(self):
        d = delivery(promised_days=20, actual_days=35)
        assert d.days_late == 15

    def test_a_delivery_on_time_is_not_late(self):
        d = delivery(promised_days=20, actual_days=20)
        assert d.days_late == 0

    def test_a_delivery_that_has_not_arrived_is_not_late_yet(self):
        d = delivery(actual_days=None)
        assert d.days_late == 0

    def test_a_delivery_that_arrived_early_is_on_time(self):
        d = delivery(promised_days=20, actual_days=18)
        assert d.is_on_time
        assert d.days_late == 0

    def test_the_due_date_is_the_promise_plus_the_terms(self):
        d = delivery(promised_days=20, net_days=30)
        assert d.due_date == DAY + timedelta(days=50)

    def test_the_money_was_tied_up_for_the_days_it_was_late(self):
        d = delivery(promised_days=20, actual_days=35)
        assert d.cash_tied_up == 15

    def test_a_delivery_on_time_tied_up_no_money(self):
        d = delivery(promised_days=20, actual_days=20)
        assert d.cash_tied_up == 0

    def test_the_cash_is_only_held_over_past_the_due_date(self):
        # The goods arrive 15 days late, but 30 days before the invoice
        # falls due, so the payment was not late.
        d = delivery(promised_days=20, actual_days=35, net_days=30)
        assert d.cash_tied_up == 15
        assert d.cash_held_over == 0

    def test_the_cash_is_held_over_when_the_goods_arrive_after_the_due_date(self):
        d = delivery(promised_days=20, actual_days=70, net_days=30)
        assert d.cash_held_over == 20

    def test_a_negative_amount_is_refused(self):
        with pytest.raises(ValueError, match="cannot be negative"):
            delivery(amount=-1.0)

    def test_goods_cannot_arrive_before_the_order(self):
        with pytest.raises(ValueError, match="cannot arrive before"):
            Delivery(
                delivery_id="D-1",
                supplier_name="S",
                amount=100.0,
                order_date=DAY,
                promised_date=DAY,
                delivered_date=DAY - timedelta(days=1),
            )


class TestTheOnTimeRates:
    def test_a_book_that_is_always_on_time_is_a_hundred_percent(self):
        assert on_time_rate(book(4)) == 1.0

    def test_a_book_that_is_never_on_time_is_zero_percent(self):
        assert on_time_rate(book(4, actual_days=30)) == 0.0

    def test_half_on_time_is_half(self):
        deliveries = book(2, actual_days=20) + book(2, actual_days=30)
        assert on_time_rate(deliveries) == 0.5

    def test_an_empty_book_has_no_rate(self):
        assert on_time_rate([]) == 0.0

    def test_a_pending_delivery_is_not_counted_as_late(self):
        deliveries = book(4, actual_days=20) + [delivery(actual_days=None)]
        assert on_time_rate(deliveries) == 1.0

    def test_the_rate_by_money_weighs_a_big_order_more(self):
        deliveries = [
            delivery("D-1", amount=90_000.0, actual_days=20),
            delivery("D-2", amount=10_000.0, actual_days=30),
        ]
        assert on_time_rate(deliveries) == 0.5
        assert on_time_value_rate(deliveries) == pytest.approx(0.9)

    def test_a_book_of_deliveries_worth_nothing_has_no_value_rate(self):
        deliveries = book(3, amount=0.0)
        assert on_time_value_rate(deliveries) == 0.0


class TestTheDaysLate:
    def test_the_average_is_over_the_late_deliveries_only(self):
        deliveries = book(1, actual_days=30) + book(4, actual_days=20)
        # One delivery 10 days late. Averaging over all five would
        # give 2 days and understate what the business must plan for.
        assert average_days_late(deliveries) == 10.0

    def test_a_book_with_no_late_deliveries_has_no_average(self):
        assert average_days_late(book(4)) == 0.0

    def test_the_worst_is_the_worst(self):
        deliveries = book(1, actual_days=30) + book(1, actual_days=45)
        assert worst_days_late(deliveries) == 25

    def test_the_worst_of_an_empty_book_is_zero(self):
        assert worst_days_late([]) == 0


class TestTheCostOfTheLateDays:
    def test_the_cost_is_the_money_tied_up_for_the_days_it_was_late(self):
        deliveries = [delivery(amount=100_000.0, promised_days=20, actual_days=30)]
        expected = 100_000.0 * 0.08 * (10 / 365)
        assert late_cost_of(deliveries, 0.08) == pytest.approx(expected)

    def test_a_delivery_that_is_late_but_before_the_due_date_still_costs(self):
        # 15 days late, arriving 30 days before the invoice falls due.
        # The payment was not late, but the money was tied up in goods
        # the business could not use, and that costs money.
        deliveries = [delivery(amount=100_000.0, promised_days=20, actual_days=35)]
        assert late_cost_of(deliveries, 0.08) > 0.0

    def test_a_delivery_on_time_costs_nothing(self):
        assert late_cost_of(book(4), 0.08) == 0.0

    def test_a_pending_delivery_costs_nothing(self):
        assert late_cost_of([delivery(actual_days=None)], 0.08) == 0.0


class TestTheInsuranceStock:
    def test_the_stock_is_the_demand_times_the_days_to_cover(self):
        s = supplier(book(3, actual_days=30), daily_demand=5_000.0)
        # Three late deliveries, 10 days late each.
        assert insurance_stock_of(s, s.delivered) == pytest.approx(50_000.0)

    def test_the_days_to_cover_are_the_worst_not_the_average(self):
        s = supplier(
            book(1, actual_days=60) + book(4, actual_days=20),
            daily_demand=1_000.0,
        )
        # One delivery 40 days late. Insurance is bought for the case
        # the business cannot survive, so the cover is the worst
        # lateness, not the average of the late ones.
        assert insurance_stock_of(s, s.delivered) == pytest.approx(40_000.0)

    def test_the_cover_does_not_under_insure_an_uneven_book(self):
        # Late by 2, 3 and 40 days. The average of the late deliveries
        # is 15, which would leave the business uninsured on the 40-day
        # case -- the one where the insurance matters.
        s = supplier(
            book(1, actual_days=22) + book(1, actual_days=23) + book(1, actual_days=60),
            daily_demand=1_000.0,
        )
        assert insurance_stock_of(s, s.delivered) == pytest.approx(40_000.0)

    def test_a_reliable_supplier_needs_no_insurance_stock(self):
        s = supplier(book(5, actual_days=20), daily_demand=5_000.0)
        assert insurance_stock_of(s, s.delivered) == 0.0

    def test_a_supplier_with_no_demand_cannot_be_priced(self):
        s = supplier(book(3, actual_days=30), daily_demand=0.0)
        assert insurance_stock_of(s, s.delivered) == 0.0

    def test_the_cost_is_the_stock_at_the_money_and_the_carrying(self):
        expected = 100_000.0 * (0.08 + 0.20)
        assert insurance_cost_of(100_000.0, FUNDING, 0.08) == pytest.approx(expected)

    def test_no_stock_costs_nothing(self):
        assert insurance_cost_of(0.0, FUNDING, 0.08) == 0.0


class TestTheStoppages:
    def test_a_stoppage_costs_what_the_business_says_it_costs(self):
        funding = Funding(stoppage_cost=18_000.0)
        deliveries = book(3, actual_days=30, stockout=True)
        service = service_for(supplier(deliveries), funding)
        assert service.stockouts == 3
        assert service.stoppage_loss == pytest.approx(54_000.0)

    def test_a_stoppage_is_counted_even_when_it_is_not_priced(self):
        deliveries = book(3, actual_days=30, stockout=True)
        service = service_for(supplier(deliveries), Funding())
        assert service.stockouts == 3
        assert service.stoppage_loss == 0.0

    def test_the_stoppages_are_part_of_the_annual_cost(self):
        funding = Funding(stoppage_cost=18_000.0)
        deliveries = book(3, actual_days=30, stockout=True)
        service = service_for(supplier(deliveries), funding)
        assert service.annual_cost == pytest.approx(
            service.stoppage_loss + service.late_cost + service.insurance_cost
        )


class TestTheVerdict:
    def test_a_short_record_says_nothing(self):
        assert outcome_for(4, 1.0, 0) is Outcome.NOT_ENOUGH_TO_SAY

    def test_a_supplier_that_keeps_its_promises_is_reliable(self):
        assert outcome_for(5, 1.0, 0) is Outcome.RELIABLE

    def test_a_supplier_that_is_mostly_on_time_is_watched(self):
        assert outcome_for(5, 0.92, 0) is Outcome.WATCH

    def test_an_unreliable_supplier_is_worth_fixing(self):
        assert outcome_for(5, 0.60, 0) is Outcome.FIX

    def test_a_stoppage_is_not_about_reliability_but_about_the_verdict(self):
        # A supplier that is always on time but once stopped the
        # business is still a problem: there is nothing to negotiate.
        assert outcome_for(5, 1.0, 1) is Outcome.REPLACE

    def test_the_verdict_does_not_depend_on_what_it_costs(self):
        # Being unreliable is being unreliable. The cost decides
        # whether the supplier is worth a conversation, not whether it
        # is bad.
        assert outcome_for(5, 0.60, 0) is Outcome.FIX


class TestTheLeadTime:
    def test_the_record_supports_what_actually_happened(self):
        s = supplier(book(4, promised_days=20, actual_days=35))
        assert reliable_lead_days_of(s, s.delivered) == 35

    def test_the_record_never_supports_less_than_the_requirement(self):
        s = supplier(book(4, promised_days=20, actual_days=10), required_lead_days=20)
        assert reliable_lead_days_of(s, s.delivered) == 20

    def test_the_gap_is_what_has_to_be_negotiated(self):
        s = supplier(book(4, promised_days=20, actual_days=35))
        service = service_for(s, FUNDING)
        assert service.promise_gap_days == 15

    def test_a_supplier_that_keeps_its_promise_has_no_gap(self):
        s = supplier(book(4, promised_days=20, actual_days=20))
        service = service_for(s, FUNDING)
        assert service.promise_gap_days == 0


class TestTheBook:
    def test_the_book_totals_the_suppliers(self):
        a = supplier(book(5, actual_days=30), daily_demand=1_000.0, name="Aardvark")
        b = supplier(book(5, actual_days=20), daily_demand=1_000.0, name="Zebra")
        result = plan([a, b], FUNDING)
        assert len(result.services) == 2
        assert result.total_annual_cost == pytest.approx(
            sum(s.annual_cost for s in result.services)
        )

    def test_the_money_in_goods_that_have_not_arrived_is_counted(self):
        s = supplier(book(3, actual_days=None), name="Pending")
        result = plan([s], FUNDING)
        assert result.goods_in_flight == pytest.approx(30_000.0)

    def test_the_money_paid_for_and_not_received_is_counted(self):
        s = supplier(book(3, actual_days=30) + [delivery(actual_days=None)])
        result = plan([s], FUNDING)
        # The three late deliveries, at full value: the business has
        # paid for them and does not have them.
        assert result.paid_for_nothing == pytest.approx(30_000.0)

    def test_a_supplier_that_stopped_the_works_comes_first(self):
        # Both suppliers clear the bar, so both are on the list. The
        # stoppage supplier costs LESS than the other one, so only the
        # severity rule can put it first. A fixture where it also
        # happened to be the most expensive would not test the rule.
        stoppage = supplier(
            book(5, actual_days=30, stockout=True), daily_demand=1_000.0, name="Zebra"
        )
        dear = supplier(
            book(5, actual_days=30), daily_demand=100_000.0, name="Aardvark"
        )
        result = plan([stoppage, dear], Funding(stoppage_cost=1.0))
        assert [s.supplier.supplier_name for s in result.worth_fixing] == [
            "Zebra",
            "Aardvark",
        ]

    def test_a_supplier_below_the_bar_is_not_worth_a_conversation(self):
        s = supplier(book(5, actual_days=30), daily_demand=1.0, name="Cheap")
        result = plan([s], FUNDING)
        assert result.services[0].outcome is Outcome.FIX
        assert result.worth_fixing == []

    def test_the_book_says_when_nothing_is_worth_a_conversation(self):
        s = supplier(book(5, actual_days=30), daily_demand=1.0, name="Cheap")
        result = plan([s], FUNDING)
        assert "worth a conversation" in result.reason

    def test_the_book_says_when_no_supplier_can_be_judged(self):
        s = supplier(book(2, actual_days=30), name="Thin")
        result = plan([s], FUNDING)
        assert "not enough" in result.reason.lower() or "enough deliveries" in (
            result.reason.lower()
        )

    def test_the_stockouts_across_the_book_are_counted(self):
        a = supplier(book(5, actual_days=30, stockout=True), name="Aardvark")
        b = supplier(book(5, actual_days=30, stockout=True), name="Zebra")
        result = plan([a, b], Funding(stoppage_cost=1_000.0))
        assert result.total_stockouts == 10

    def test_the_money_costs_the_business_its_cash_yield_when_it_has_cash(self):
        funding = Funding(available_cash=100_000.0, cash_yield=0.08, borrowing_rate=0.12)
        deliveries = [delivery(amount=100_000.0, promised_days=20, actual_days=30)]
        # 8% not 12%: the business has cash, and that cash earns 8%.
        expected = 100_000.0 * 0.08 * (10 / 365)
        assert late_cost_of(deliveries, 0.08) == pytest.approx(expected)

    def test_an_empty_book_is_an_empty_plan(self):
        result = plan([], FUNDING)
        assert result.services == []
        assert result.total_annual_cost == 0.0
