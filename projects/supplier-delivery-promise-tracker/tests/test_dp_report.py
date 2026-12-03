"""What the report says.

A report that says a figure is worth acting on must show the figure.
A report that shows a figure must not contradict itself.

These tests hold the report to both: every number the engine produces
appears on the page, and the words on the page never contradict the
numbers beside them.
"""

from __future__ import annotations

from datetime import date, timedelta

from deliv import Delivery, Funding, Supplier, plan
from deliv.report import render_plan, render_service

DAY = date(2026, 1, 1)


def delivery(
    delivery_id: str = "D-1",
    amount: float = 10_000.0,
    promised_days: int = 20,
    actual_days: int | None = 20,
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


FUNDING = Funding(
    available_cash=100_000.0,
    cash_yield=0.08,
    carrying_cost=0.20,
    stoppage_cost=18_000.0,
)


class TestTheBookReport:
    def test_the_report_names_every_supplier(self):
        a = supplier(book(5, actual_days=30), daily_demand=1_000.0, name="Aardvark")
        b = supplier(book(5, actual_days=20), daily_demand=1_000.0, name="Zebra")
        text = render_plan(plan([a, b], FUNDING))
        assert "Aardvark" in text
        assert "Zebra" in text

    def test_the_report_shows_the_three_costs_separately(self):
        s = supplier(book(5, actual_days=30, stockout=True), daily_demand=1_000.0)
        text = render_plan(plan([s], FUNDING))
        assert "The stoppages, what they cost" in text
        assert "The late days, as a bill for what happened" in text
        assert "The insurance stock, a year" in text

    def test_the_report_never_puts_the_two_costs_in_one_column(self):
        # The stoppages, the late days and the insurance stock are
        # different kinds of number and must not be summed into a
        # column of their own.
        s = supplier(book(5, actual_days=30, stockout=True), daily_demand=1_000.0)
        text = render_plan(plan([s], FUNDING))
        assert "The unreliability costs" not in text

    def test_the_report_shows_the_total_the_engine_computed(self):
        s = supplier(book(5, actual_days=30), daily_demand=1_000.0)
        result = plan([s], FUNDING)
        text = render_plan(result)
        assert f"{result.total_annual_cost:,.2f}" in text

    def test_the_report_shows_the_stoppage_count(self):
        s = supplier(book(5, actual_days=30, stockout=True), daily_demand=1_000.0)
        text = render_plan(plan([s], FUNDING))
        assert "The deliveries that stopped the business" in text

    def test_the_report_shows_the_money_paid_for_and_not_received(self):
        s = supplier(book(5, actual_days=30))
        result = plan([s], FUNDING)
        text = render_plan(result)
        assert "The money paid for, and not yet received" in text
        assert f"{result.paid_for_nothing:,.2f}" in text

    def test_the_report_says_the_cost_of_money(self):
        text = render_plan(plan([], FUNDING))
        assert "The business's own money costs" in text
        assert "8.0%" in text

    def test_the_report_lists_the_suppliers_worth_a_conversation(self):
        s = supplier(book(5, actual_days=30), daily_demand=1_000.0, name="Talkworthy")
        text = render_plan(plan([s], FUNDING))
        assert "WORTH A CONVERSATION" in text
        assert "Talkworthy" in text

    def test_the_report_names_the_suppliers_that_are_not_worth_it_yet(self):
        s = supplier(book(5, actual_days=30), daily_demand=1.0, name="Cheap")
        text = render_plan(plan([s], FUNDING))
        assert "NOT WORTH A CONVERSATION YET" in text
        assert "Cheap" in text

    def test_the_report_says_why_a_supplier_is_not_on_the_list(self):
        s = supplier(book(5, actual_days=30), daily_demand=1.0)
        text = render_plan(plan([s], FUNDING))
        assert "not unreliable enough" in text

    def test_the_report_ranks_the_table_by_what_it_costs(self):
        # The expensive supplier is SECOND in the book, so only the
        # ranking can put it first in the table. A fixture where it
        # already came first would not test the rule.
        cheap = supplier(book(5, actual_days=20), daily_demand=1_000.0, name="Aardvark")
        dear = supplier(book(5, actual_days=30), daily_demand=1_000.0, name="Zebra")
        text = render_plan(plan([cheap, dear], FUNDING))
        # Scoped to the EVERY SUPPLIER table: the names also appear
        # above it, in the list of suppliers worth a conversation, and
        # that list is ranked for a different reason.
        table = text.split("EVERY SUPPLIER")[1]
        assert table.index("Zebra") < table.index("Aardvark")

    def test_the_report_puts_the_stoppages_first(self):
        # A supplier that halted the works is ahead of one that merely
        # cost money, whatever the money says.
        stoppage = supplier(
            book(5, actual_days=30, stockout=True), daily_demand=1.0, name="Zebra"
        )
        cheap = supplier(book(5, actual_days=30), daily_demand=10_000.0, name="Aardvark")
        text = render_plan(plan([stoppage, cheap], FUNDING))
        assert text.index("Zebra") < text.index("Aardvark")

    def test_the_report_says_when_nothing_can_be_judged(self):
        s = supplier(book(2, actual_days=30))
        text = render_plan(plan([s], FUNDING))
        assert "NOT ENOUGH TO SAY" in text

    def test_the_report_shows_the_verdict_in_words(self):
        s = supplier(book(5, actual_days=30), daily_demand=1_000.0)
        result = plan([s], FUNDING)
        text = render_plan(result)
        assert result.reason[:40] in " ".join(text.split())

    def test_the_report_shows_the_on_time_rate_by_money(self):
        s = supplier(book(5, actual_days=30), daily_demand=1_000.0)
        result = plan([s], FUNDING)
        text = render_plan(result)
        assert "0.0%" in text

    def test_the_report_says_what_worth_a_year_means(self):
        s = supplier(book(5, actual_days=30), daily_demand=1_000.0)
        text = render_plan(plan([s], FUNDING))
        assert "'Worth a year' is the stoppages, the late days" in text
        assert "the insurance stock the business carries to cover them" in text


class TestTheSupplierReport:
    def test_the_report_names_the_supplier(self):
        s = supplier(book(5, actual_days=30), name="Gower Toolworks")
        text = render_service(plan([s], FUNDING).services[0])
        assert "Gower Toolworks" in text

    def test_the_report_shows_the_verdict_in_the_heading(self):
        s = supplier(book(5, actual_days=30), daily_demand=1_000.0)
        text = render_service(plan([s], FUNDING).services[0])
        assert "FIX" in text

    def test_the_report_shows_the_average_and_the_worst(self):
        s = supplier(book(5, actual_days=30), daily_demand=1_000.0)
        text = render_service(plan([s], FUNDING).services[0])
        assert "On average, days late" in text
        assert "The worst, days late" in text

    def test_the_report_shows_both_on_time_rates(self):
        s = supplier(book(5, actual_days=30), daily_demand=1_000.0)
        text = render_service(plan([s], FUNDING).services[0])
        assert "On time, by count" in text
        assert "On time, by money" in text

    def test_the_report_shows_the_promise_gap(self):
        s = supplier(book(5, promised_days=20, actual_days=35), daily_demand=1_000.0)
        text = render_service(plan([s], FUNDING).services[0])
        assert "The lead time promised" in text
        assert "The lead time the record supports" in text
        assert "The gap between them" in text

    def test_the_report_shows_the_three_costs(self):
        s = supplier(book(5, actual_days=30, stockout=True), daily_demand=1_000.0)
        text = render_service(plan([s], FUNDING).services[0])
        assert "THE THREE COSTS" in text
        assert "The stoppages, what they cost" in text
        assert "The late days, a bill for what happened" in text
        assert "The extra stock carried as insurance" in text

    def test_the_report_shows_the_stoppage_cost_in_the_numbers(self):
        # The stoppage cost appears in the numbers block as well as in
        # the costs block, and both must be there: a reader checking
        # the supplier's record looks in the numbers.
        s = supplier(book(5, actual_days=30, stockout=True), daily_demand=1_000.0)
        result = plan([s], FUNDING)
        text = render_service(result.services[0])
        assert "What the stoppages cost" in text
        assert f"{result.services[0].stoppage_loss:,.2f}" in text

    def test_the_report_shows_the_insurance_stock_and_its_annual_cost(self):
        s = supplier(book(5, actual_days=30), daily_demand=1_000.0)
        result = plan([s], FUNDING)
        text = render_service(result.services[0])
        assert f"{result.services[0].insurance_stock:,.2f}" in text
        assert f"{result.services[0].insurance_cost:,.2f}" in text

    def test_the_report_says_a_stoppage_is_not_priced_when_the_business_has_not_said(self):
        s = supplier(book(5, actual_days=30, stockout=True), daily_demand=1_000.0)
        text = render_service(plan([s], Funding(stoppage_cost=0.0)).services[0])
        assert "has not said what a stoppage costs" in text

    def test_the_report_says_the_stoppages_are_the_cost_when_priced(self):
        s = supplier(book(5, actual_days=30, stockout=True), daily_demand=1_000.0)
        text = render_service(plan([s], FUNDING).services[0])
        assert "is the stoppages themselves" in text

    def test_the_report_shows_the_pending_deliveries(self):
        s = supplier(book(4, actual_days=30) + [delivery(actual_days=None)])
        text = render_service(plan([s], FUNDING).services[0])
        assert "Deliveries still to come" in text
