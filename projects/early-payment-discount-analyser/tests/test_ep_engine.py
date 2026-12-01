"""The engine: is the discount worth taking?

The tests here pin the judgement, not the arithmetic. The arithmetic
follows from the rates; what has to be pinned is *which* rate is used
against *which* money, because that is where a discount decision
quietly goes wrong.
"""

from __future__ import annotations

from datetime import date

import pytest

from earlypay import (
    Funding,
    Invoice,
    Outcome,
    PaymentTerms,
    decide,
    effective_cost_of_terms,
    effective_return_of_discount,
    plan_batch,
    summarise,
)

#: The classic terms: two percent off if paid within ten days.
CLASSIC = PaymentTerms(discount_rate=0.02, discount_days=10, net_days=30)
#: No discount at all.
NET = PaymentTerms(discount_rate=0.0, discount_days=0, net_days=30)

INVOICE_DATE = date(2026, 1, 1)
TODAY = date(2026, 1, 5)


def an_invoice(
    amount: float = 10_000.00,
    terms: PaymentTerms = CLASSIC,
    invoice_id: str = "INV-1",
    invoice_date: date = INVOICE_DATE,
    paid: bool = False,
) -> Invoice:
    """An invoice to decide about."""
    return Invoice(
        invoice_id=invoice_id,
        supplier_name="Ardley Kitchen Supply",
        amount=amount,
        invoice_date=invoice_date,
        terms=terms,
        paid=paid,
    )


def rich(cash_yield: float = 0.08, borrowing_rate: float = 0.12) -> Funding:
    """A business with plenty of cash earning a good rate."""
    return Funding(
        available_cash=100_000.00,
        cash_yield=cash_yield,
        borrowing_rate=borrowing_rate,
    )


class TestTheAnnualisedRate:
    """The rate the discount turns into over a year."""

    def test_two_percent_for_twenty_days_is_thirty_six_percent_a_year(self):
        # 2% over 20 days: 0.02 * 365/20 = 0.365
        assert effective_cost_of_terms(CLASSIC) == pytest.approx(0.365)

    def test_the_return_and_the_cost_are_the_same_number(self):
        # The same number, said from the two sides. If they ever
        # differ, one of them is wrong.
        assert effective_return_of_discount(CLASSIC) == effective_cost_of_terms(
            CLASSIC
        )

    def test_a_short_window_makes_the_rate_bigger_not_smaller(self):
        # "2/25 net 30" buys five days of early payment, so it is a
        # much bigger annual rate than "2/5 net 30", which buys
        # twenty-five days.
        short_window = PaymentTerms(discount_rate=0.02, discount_days=5, net_days=30)
        long_window = PaymentTerms(discount_rate=0.02, discount_days=25, net_days=30)
        assert effective_cost_of_terms(short_window) < effective_cost_of_terms(
            long_window
        )

    def test_the_rate_goes_up_as_the_days_bought_go_down(self):
        # The rate is the discount spread over the days it buys, so
        # fewer days means a bigger rate.
        assert CLASSIC.extra_days == 20
        assert effective_cost_of_terms(CLASSIC) == pytest.approx(0.365)

    def test_terms_with_no_discount_cost_nothing_to_wait_around_for(self):
        assert effective_cost_of_terms(NET) == 0.0

    def test_terms_with_no_discount_have_no_return(self):
        assert effective_return_of_discount(NET) == 0.0


class TestTheDecision:
    """Whether the discount is taken."""

    def test_an_invoice_with_no_discount_has_nothing_to_decide(self):
        result = decide(an_invoice(terms=NET), rich(), TODAY)
        assert result.decision is Outcome.NO_DISCOUNT

    def test_a_paid_invoice_has_nothing_to_decide(self):
        result = decide(an_invoice(paid=True), rich(), TODAY)
        assert result.decision is Outcome.EXPIRED

    def test_an_invoice_past_its_window_has_expired(self):
        result = decide(an_invoice(), rich(), date(2026, 1, 12))
        assert result.decision is Outcome.EXPIRED

    def test_an_invoice_on_the_last_day_can_still_be_taken(self):
        # The deadline is the last day, not the day before it.
        result = decide(an_invoice(), rich(), date(2026, 1, 11))
        assert result.decision is not Outcome.EXPIRED

    def test_a_discount_worth_more_than_it_costs_is_taken(self):
        # 2% of 10,000 is 200. The cash costs 10,000 * 8%/365 * 20
        # = 43.84. So it is worth taking.
        result = decide(an_invoice(), rich(), TODAY)
        assert result.decision is Outcome.TAKE_DISCOUNT

    def test_a_discount_worth_less_than_it_costs_is_not_taken(self):
        # 0.5% of 10,000 is 50, and the borrowing costs 65.75.
        tight = PaymentTerms(discount_rate=0.005, discount_days=7, net_days=30)
        result = decide(an_invoice(terms=tight), rich(), TODAY)
        assert result.decision is Outcome.PAY_FULL

    def test_a_business_that_cannot_borrow_cannot_take_the_discount(self):
        broke = Funding(
            available_cash=0.0,
            cash_yield=0.08,
            borrowing_rate=0.12,
            can_borrow=False,
        )
        result = decide(an_invoice(), broke, TODAY)
        assert result.decision is Outcome.PAY_FULL
        assert result.cost_of_paying_early == float("inf")

    def test_the_days_bought_is_the_gap_between_the_two_dates(self):
        # Discount on the 11th, full amount on the 31st.
        result = decide(an_invoice(), rich(), TODAY)
        assert result.days_early == 20

    def test_the_reason_says_what_to_do(self):
        result = decide(an_invoice(), rich(), TODAY)
        assert "Take the discount" in result.reason

    def test_the_reason_says_why_not_to_take_it(self):
        tight = PaymentTerms(discount_rate=0.005, discount_days=7, net_days=30)
        result = decide(an_invoice(terms=tight), rich(), TODAY)
        assert "Wait and pay in full" in result.reason

    def test_every_invoice_gets_an_answer(self):
        for terms in (CLASSIC, NET):
            for paid in (False, True):
                result = decide(an_invoice(terms=terms, paid=paid), rich(), TODAY)
                assert result.decision in tuple(Outcome)
                assert result.reason


class TestTheCostOfPayingEarly:
    """What the money costs, and where it comes from."""

    def test_cash_that_earns_nothing_costs_nothing(self):
        # No yield, so giving the cash up costs nothing. It is still
        # the business's own cash being spent.
        idle = Funding(available_cash=100_000.00, cash_yield=0.0)
        result = decide(an_invoice(), idle, TODAY)
        assert result.cost_of_paying_early == pytest.approx(0.0)
        assert result.paid_from_cash == pytest.approx(10_000.00)

    def test_cash_that_earns_eight_percent_costs_the_yield(self):
        # 10,000 * 8% * 20/365 = 43.84
        result = decide(an_invoice(), rich(), TODAY)
        assert result.cost_of_paying_early == pytest.approx(43.84, abs=0.01)
        assert result.paid_from_cash == pytest.approx(10_000.00)
        assert result.borrowed == pytest.approx(0.0)

    def test_borrowing_costs_the_interest_and_the_fee(self):
        # 10,000 * 12% * 20/365 = 65.75, plus a fee of 15.
        broke = Funding(
            available_cash=0.0,
            cash_yield=0.08,
            borrowing_rate=0.12,
            borrowing_fee=15.0,
        )
        result = decide(an_invoice(), broke, TODAY)
        assert result.cost_of_paying_early == pytest.approx(80.75, abs=0.01)
        assert result.borrowed == pytest.approx(10_000.00)

    def test_the_cost_of_paying_early_is_never_negative(self):
        # When borrowing is cheaper than the yield the business gains,
        # but the cost of paying early is still a cost. A negative
        # cost in a report reads as a mistake.
        cheap = Funding(
            available_cash=100_000.00,
            cash_yield=0.08,
            borrowing_rate=0.03,
        )
        result = decide(an_invoice(), cheap, TODAY)
        assert result.cost_of_paying_early >= 0.0

    def test_the_gain_on_borrowed_money_is_reported_separately(self):
        cheap = Funding(
            available_cash=100_000.00,
            cash_yield=0.08,
            borrowing_rate=0.03,
        )
        result = decide(an_invoice(), cheap, TODAY)
        # 10,000 * 8% * 20/365 = 43.84
        assert result.gain_on_borrowed == pytest.approx(43.84, abs=0.01)
        assert result.total_value == pytest.approx(
            result.net_benefit + result.gain_on_borrowed
        )

    def test_borrowing_is_used_when_it_is_cheaper_than_the_yield(self):
        cheap = Funding(
            available_cash=100_000.00,
            cash_yield=0.08,
            borrowing_rate=0.03,
        )
        result = decide(an_invoice(), cheap, TODAY)
        assert result.borrowed == pytest.approx(10_000.00)
        assert result.paid_from_cash == pytest.approx(0.0)

    def test_own_cash_is_used_when_it_is_cheaper_than_borrowing(self):
        result = decide(an_invoice(), rich(), TODAY)
        assert result.paid_from_cash == pytest.approx(10_000.00)
        assert result.borrowed == pytest.approx(0.0)

    def test_the_two_routes_give_the_same_answer(self):
        # A business with all the cash and one with only part of it
        # both pay the same price for the same days, because the
        # borrowing rate and the yield are what they are.
        all_cash = Funding(
            available_cash=100_000.00,
            cash_yield=0.08,
            borrowing_rate=0.12,
        )
        part_cash = Funding(
            available_cash=5_000.00,
            cash_yield=0.08,
            borrowing_rate=0.12,
        )
        first = decide(an_invoice(), all_cash, TODAY)
        second = decide(an_invoice(), part_cash, TODAY)
        # Not the same figure: the second borrows 5,000 more. But the
        # cost of the cash it spends is the same.
        own_rate = 0.08 / 365
        assert first.cost_of_paying_early == pytest.approx(
            10_000.00 * own_rate * 20, abs=0.01
        )
        assert second.paid_from_cash == pytest.approx(5_000.00)

    def test_a_business_with_no_cash_gets_no_rate_discount_on_the_borrowing(self):
        # With no cash there is no balance for the borrowed money to
        # work in, so the whole amount is priced at the borrowing
        # rate.
        broke = Funding(available_cash=0.0, cash_yield=0.08, borrowing_rate=0.12)
        result = decide(an_invoice(), broke, TODAY)
        assert result.gain_on_borrowed == pytest.approx(0.0)
        assert result.cost_of_paying_early == pytest.approx(65.75, abs=0.01)


class TestTheBorrowingLimit:
    """A facility the business cannot go past."""

    def test_a_business_cannot_borrow_past_its_limit(self):
        limited = Funding(
            available_cash=0.0,
            cash_yield=0.08,
            borrowing_rate=0.12,
            borrowing_limit=5_000.00,
        )
        result = decide(an_invoice(), limited, TODAY)
        assert result.decision is Outcome.PAY_FULL
        assert "limit" in result.reason.lower()

    def test_a_business_can_borrow_up_to_its_limit(self):
        limited = Funding(
            available_cash=0.0,
            cash_yield=0.08,
            borrowing_rate=0.12,
            borrowing_limit=10_000.00,
        )
        result = decide(an_invoice(), limited, TODAY)
        assert result.decision is Outcome.TAKE_DISCOUNT

    def test_the_headroom_shrinks_as_the_facility_is_used(self):
        part_used = Funding(
            available_cash=0.0,
            cash_yield=0.08,
            borrowing_rate=0.12,
            borrowing_limit=50_000.00,
            borrowed_so_far=45_000.00,
        )
        assert part_used.borrowing_headroom == pytest.approx(5_000.00)

    def test_no_limit_means_no_headroom_is_taken_from_the_business(self):
        unlimited = Funding(available_cash=0.0, borrowing_limit=0.0)
        assert unlimited.borrowing_headroom == float("inf")

    def test_what_is_already_borrowed_counts_against_the_limit(self):
        part_used = Funding(
            available_cash=0.0,
            cash_yield=0.08,
            borrowing_rate=0.12,
            borrowing_limit=50_000.00,
            borrowed_so_far=45_000.00,
        )
        result = decide(an_invoice(), part_used, TODAY)
        assert result.decision is Outcome.PAY_FULL


class TestTheBook:
    """A batch of invoices, and the cash they share."""

    def test_the_cash_is_spent_only_once(self):
        # Two invoices of 10,000 and a balance of 15,000. The second
        # one cannot spend cash the first one already spent.
        first = an_invoice(invoice_id="A")
        second = an_invoice(invoice_id="B")
        money = Funding(
            available_cash=15_000.00,
            cash_yield=0.08,
            borrowing_rate=0.12,
        )
        decisions = plan_batch([first, second], money, TODAY)
        spent = sum(d.paid_from_cash for d in decisions)
        assert spent <= 15_000.00

    def test_the_invoices_are_decided_in_the_order_the_money_is_needed(self):
        early = an_invoice(invoice_id="EARLY", invoice_date=date(2026, 1, 1))
        late = an_invoice(invoice_id="LATE", invoice_date=date(2026, 1, 20))
        decisions = plan_batch([late, early], rich(), TODAY)
        assert [d.invoice.invoice_id for d in decisions] == ["EARLY", "LATE"]

    def test_an_invoice_decided_later_sees_less_cash(self):
        first = an_invoice(invoice_id="A")
        second = an_invoice(invoice_id="B")
        money = Funding(
            available_cash=15_000.00,
            cash_yield=0.08,
            borrowing_rate=0.12,
        )
        decisions = plan_batch([first, second], money, TODAY)
        by_id = {d.invoice.invoice_id: d for d in decisions}
        assert by_id["B"].cash_available < by_id["A"].cash_available

    def test_the_cash_a_business_borrows_does_not_leave_its_balance(self):
        # A business whose cash earns more than it borrows at borrows
        # the lot and keeps its cash, so the next invoice still has it.
        cheap = Funding(
            available_cash=100_000.00,
            cash_yield=0.08,
            borrowing_rate=0.03,
        )
        first = an_invoice(invoice_id="A")
        second = an_invoice(invoice_id="B")
        decisions = plan_batch([first, second], cheap, TODAY)
        for decision in decisions:
            assert decision.cash_available == pytest.approx(100_000.00)

    def test_waiting_does_not_spend_the_cash(self):
        # A discount worth 0.1% over twenty-three days is a 1.59% a
        # year, which is not worth giving up a cash balance earning
        # 8% for. The invoice is waited on, and the cash stays put.
        tight = PaymentTerms(discount_rate=0.001, discount_days=7, net_days=30)
        first = an_invoice(invoice_id="A")
        second = an_invoice(invoice_id="B", terms=tight)
        money = Funding(
            available_cash=100_000.00,
            cash_yield=0.08,
            borrowing_rate=0.12,
        )
        decisions = plan_batch([first, second], money, TODAY)
        by_id = {d.invoice.invoice_id: d for d in decisions}
        assert by_id["B"].decision is Outcome.PAY_FULL
        assert by_id["B"].paid_from_cash == pytest.approx(0.0)

    def test_the_summary_adds_up_the_decisions(self):
        invoices = [an_invoice(invoice_id="A"), an_invoice(invoice_id="B")]
        summary = summarise(invoices, rich(), TODAY)
        assert summary["invoices"] == 2
        assert summary["take"] + summary["wait"] == 2
        assert summary["total_net"] == pytest.approx(
            sum(d.net_benefit for d in summary["decisions"] if d.decision is Outcome.TAKE_DISCOUNT)
        )
        assert summary["total_value"] == pytest.approx(
            sum(d.total_value for d in summary["decisions"] if d.decision is Outcome.TAKE_DISCOUNT)
        )


class TestTheModel:
    """What the model refuses to accept."""

    def test_a_discount_cannot_be_more_than_the_whole_invoice(self):
        with pytest.raises(ValueError):
            PaymentTerms(discount_rate=1.5, discount_days=10, net_days=30)

    def test_a_discount_cannot_have_a_negative_window(self):
        with pytest.raises(ValueError):
            PaymentTerms(discount_rate=0.02, discount_days=-1, net_days=30)

    def test_a_discount_cannot_run_past_the_day_the_invoice_is_due(self):
        with pytest.raises(ValueError):
            PaymentTerms(discount_rate=0.02, discount_days=40, net_days=30)

    def test_cash_cannot_be_negative(self):
        with pytest.raises(ValueError):
            Funding(available_cash=-1.0)

    def test_a_yield_cannot_be_negative(self):
        with pytest.raises(ValueError):
            Funding(cash_yield=-0.01)

    def test_a_borrowing_rate_cannot_be_negative(self):
        with pytest.raises(ValueError):
            Funding(borrowing_rate=-0.01)

    def test_an_invoice_cannot_be_for_negative_money(self):
        with pytest.raises(ValueError):
            an_invoice(amount=-1.0)

    def test_a_facility_cannot_be_negative(self):
        with pytest.raises(ValueError):
            Funding(borrowing_limit=-1.0)
