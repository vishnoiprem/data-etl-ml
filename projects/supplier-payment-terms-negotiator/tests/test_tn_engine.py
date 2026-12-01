"""The engine: what the terms are worth, and who to call.

These tests are about arithmetic that is easy to get wrong and hard
to see. Each one pins a number, and each one has a reason it exists.
"""

from __future__ import annotations

import pytest

from terms import (
    Funding,
    Outcome,
    Policy,
    SupplierTerms,
    Target,
    Terms,
    annual_value_of_terms,
    cost_of_money_for,
    credit_against_cycle,
    negotiate,
    plan,
    portfolio_summary,
    saving_from,
    supplier_credit_rate,
)

CLASSIC = Terms(discount_rate=0.02, discount_days=10, net_days=30)
TIGHT = Terms(discount_rate=0.005, discount_days=7, net_days=30)
NET_30 = Terms(discount_rate=0.0, discount_days=0, net_days=30)
NET_60 = Terms(discount_rate=0.0, discount_days=0, net_days=60)
NET_90 = Terms(discount_rate=0.0, discount_days=0, net_days=90)
NET_120 = Terms(discount_rate=0.0, discount_days=0, net_days=120)
NET_15 = Terms(discount_rate=0.0, discount_days=0, net_days=15)

TARGET = Target(discount_rate=0.02, discount_days=10, net_days=30)
POLICY = Policy(standard_net_days=30, min_saving_to_negotiate=500.0)


def funding(
    cash: float = 180_000.00,
    cash_yield: float = 0.08,
    borrowing_rate: float = 0.12,
) -> Funding:
    return Funding(
        available_cash=cash,
        cash_yield=cash_yield,
        borrowing_rate=borrowing_rate,
    )


def supplier(
    name: str = "Ardley Kitchen Supply",
    terms: Terms = CLASSIC,
    spend: float = 148_000.00,
    invoice_count: int = 96,
) -> SupplierTerms:
    return SupplierTerms(
        supplier_name=name,
        terms=terms,
        spend=spend,
        invoice_count=invoice_count,
    )


class TestTheTermsThemselves:
    """What a supplier's terms say."""

    def test_they_know_when_they_offer_a_discount(self):
        assert CLASSIC.has_discount
        assert not NET_30.has_discount

    def test_a_discount_with_no_window_is_not_a_discount(self):
        # "2% off" with no days attached is not an offer anyone can
        # take, so it is not a discount.
        assert not Terms(discount_rate=0.02, discount_days=0, net_days=30).has_discount

    def test_the_discount_costs_the_days_it_demands_early(self):
        # 2/10 net 30 means paying twenty days sooner.
        assert CLASSIC.extra_days == 20

    def test_the_credit_is_the_gap_between_the_two_dates(self):
        assert CLASSIC.credit_days == 20

    def test_terms_with_no_discount_give_the_whole_net_term(self):
        assert NET_90.credit_days == 90

    def test_they_write_themselves_the_way_a_supplier_writes_them(self):
        assert CLASSIC.as_text() == "2/10 net 30"
        assert NET_60.as_text() == "net 60"

    def test_a_fractional_discount_is_written_out(self):
        odd = Terms(discount_rate=0.015, discount_days=20, net_days=45)
        assert odd.as_text() == "1.5/20 net 45"

    def test_a_discount_cannot_run_past_the_day_the_invoice_is_due(self):
        with pytest.raises(ValueError):
            Terms(discount_rate=0.02, discount_days=40, net_days=30)

    def test_a_discount_is_a_share_of_the_invoice(self):
        with pytest.raises(ValueError):
            Terms(discount_rate=1.5, discount_days=10, net_days=30)

    def test_a_net_term_cannot_be_negative(self):
        with pytest.raises(ValueError):
            Terms(discount_rate=0.0, discount_days=0, net_days=-1)


class TestTheCreditRate:
    """What the supplier charges for credit, per year."""

    def test_the_classic_terms_charge_thirty_six_and_a_half_percent(self):
        # Two percent for twenty days is a 36.50% annual rate. This is
        # the same number the early-payment analyser reports, and the
        # two tools have to agree or one of them is wrong.
        assert supplier_credit_rate(CLASSIC) == pytest.approx(0.365)

    def test_a_short_window_makes_the_rate_bigger_not_smaller(self):
        # A discount for a short window buys few days of cash, so it
        # annualises to a bigger rate. "2/5 net 30" demands the cash
        # twenty-five days early and charges 29.20% a year; "2/25 net
        # 30" demands it five days early and charges 146.00%.
        short = Terms(discount_rate=0.02, discount_days=5, net_days=30)
        long = Terms(discount_rate=0.02, discount_days=25, net_days=30)
        assert supplier_credit_rate(short) < supplier_credit_rate(long)

    def test_a_supplier_that_states_nothing_charges_nothing(self):
        assert supplier_credit_rate(NET_90) == 0.0

    def test_the_rate_is_never_negative(self):
        assert supplier_credit_rate(NET_60) >= 0.0


class TestTheCostOfMoney:
    """What the business's own money costs it."""

    def test_cash_that_earns_is_the_cost_when_there_is_cash(self):
        assert cost_of_money_for(funding(cash_yield=0.04, borrowing_rate=0.12)) == 0.04

    def test_borrowing_is_the_cost_when_there_is_no_cash(self):
        no_cash = Funding(available_cash=0.0, cash_yield=0.04, borrowing_rate=0.12)
        assert cost_of_money_for(no_cash) == 0.12

    def test_cash_that_earns_nothing_is_not_a_benchmark(self):
        # Cash that sits at zero does not make waiting free.
        flat = Funding(available_cash=100_000.0, cash_yield=0.0, borrowing_rate=0.12)
        assert cost_of_money_for(flat) == 0.12

    def test_it_is_never_negative(self):
        assert cost_of_money_for(funding(cash_yield=0.0, borrowing_rate=0.0)) >= 0.0


class TestTheValueOfTerms:
    """What the terms are worth the business, against its own cycle."""

    def test_the_businesss_own_cycle_is_worth_nothing(self):
        # Net 30 on a 30-day cycle is exactly what the business would
        # have done anyway.
        assert annual_value_of_terms(NET_30, 100_000.0, 0.08, POLICY) == 0.0

    def test_extra_credit_is_worth_the_cash_it_holds(self):
        # Net 60 on a 30-day cycle gives thirty days of cash. At 8%
        # a year, thirty days of 100,000 is 657.53.
        expected = 100_000.0 * 0.08 * (30 / 365)
        assert annual_value_of_terms(NET_60, 100_000.0, 0.08, POLICY) == pytest.approx(
            expected
        )

    def test_credit_shorter_than_the_cycle_is_worth_less_than_nothing(self):
        # Net 15 on a 30-day cycle makes the business pay early, and
        # that is a cost.
        assert annual_value_of_terms(NET_15, 100_000.0, 0.08, POLICY) < 0.0

    def test_taking_a_discount_is_worth_the_rebate_less_the_cash_it_costs(self):
        # Two percent of 100,000 is 2,000. The cash given up is
        # twenty days at 8% a year, which is 438.36. So 1,561.64.
        expected = 2_000.0 - 100_000.0 * 0.08 * (20 / 365)
        assert annual_value_of_terms(CLASSIC, 100_000.0, 0.08, POLICY) == pytest.approx(
            expected
        )

    def test_the_business_waits_when_the_discount_is_not_worth_taking(self):
        # A 0.5% discount for seven days is a 7.93% annual return,
        # which is less than the 8% the business earns. Taking it
        # would destroy value, so the value is the waiting value.
        tight_value = annual_value_of_terms(TIGHT, 100_000.0, 0.08, POLICY)
        assert tight_value == pytest.approx(0.0)

    def test_the_business_takes_when_the_discount_beats_its_money(self):
        # The same discount against a business whose money costs 3%.
        tight_value = annual_value_of_terms(TIGHT, 100_000.0, 0.03, POLICY)
        expected = 500.0 - 100_000.0 * 0.03 * (23 / 365)
        assert tight_value == pytest.approx(expected)

    def test_the_value_scales_with_the_spend(self):
        one = annual_value_of_terms(CLASSIC, 100_000.0, 0.08, POLICY)
        two = annual_value_of_terms(CLASSIC, 200_000.0, 0.08, POLICY)
        assert two == pytest.approx(2 * one)

    def test_a_bigger_discount_is_worth_more(self):
        smaller = annual_value_of_terms(
            Terms(discount_rate=0.01, discount_days=10, net_days=30), 100_000.0, 0.08, POLICY
        )
        bigger = annual_value_of_terms(CLASSIC, 100_000.0, 0.08, POLICY)
        assert bigger > smaller


class TestTheCreditAgainstTheCycle:
    """How many days of credit the terms give beyond the cycle."""

    def test_the_businesss_own_cycle_gives_nothing_extra(self):
        assert credit_against_cycle(NET_30, POLICY) == 0

    def test_a_long_net_term_gives_days(self):
        assert credit_against_cycle(NET_90, POLICY) == 60

    def test_a_short_net_term_takes_days_away(self):
        assert credit_against_cycle(NET_15, POLICY) == -15

    def test_a_discount_means_paying_on_the_discount_date(self):
        # 2/10 net 30 taken means paying on day 10, which is twenty
        # days before the 30-day cycle.
        assert credit_against_cycle(CLASSIC, POLICY) == 20


class TestTheNegotiation:
    """One supplier, and what to do about it."""

    def test_a_supplier_already_on_the_target_has_nothing_to_gain(self):
        result = negotiate(supplier(terms=CLASSIC), TARGET, funding(), POLICY)
        assert result.annual_saving == pytest.approx(0.0)
        assert result.outcome is Outcome.ACCEPT

    def test_a_supplier_on_the_businesss_own_cycle_is_still_worth_asking(self):
        # Net 30 is what the business would have done anyway, so the
        # terms are worth nothing to it -- but the business is not
        # being offered any rebate, and asking for 2/10 net 30 would
        # be worth real money.
        result = negotiate(supplier(terms=NET_30), TARGET, funding(), POLICY)
        assert result.annual_value == 0.0
        assert result.outcome is Outcome.NEGOTIATE

    def test_a_supplier_already_offering_the_best_terms_is_left_alone(self):
        # The target is what the business asks for. A supplier already
        # on it has nothing to gain.
        result = negotiate(supplier(terms=CLASSIC), TARGET, funding(), POLICY)
        assert result.outcome is Outcome.ACCEPT
        assert result.annual_saving == 0.0

    def test_a_supplier_worse_than_the_cycle_is_worth_negotiating(self):
        # Net 15 on a 30-day cycle makes the business pay early.
        result = negotiate(
            supplier(terms=NET_15, spend=60_000.00), TARGET, funding(), POLICY
        )
        assert result.outcome is Outcome.NEGOTIATE
        assert result.annual_saving > 0

    def test_the_saving_is_the_difference_in_worth(self):
        s = supplier(terms=NET_15, spend=60_000.00)
        result = negotiate(s, TARGET, funding(), POLICY)
        expected = saving_from(s, TARGET, 0.08, POLICY)
        assert result.annual_saving == pytest.approx(expected)

    def test_the_saving_is_the_difference_between_the_two_values(self):
        result = negotiate(
            supplier(terms=NET_15, spend=60_000.00), TARGET, funding(), POLICY
        )
        assert result.annual_saving == pytest.approx(
            result.target_value - result.annual_value
        )

    def test_a_small_spend_is_not_worth_a_call(self):
        # The terms are bad but the business buys almost nothing.
        result = negotiate(
            supplier(terms=NET_15, spend=1_200.00), TARGET, funding(), POLICY
        )
        assert result.outcome is Outcome.ACCEPT
        assert result.annual_saving < POLICY.min_saving_to_negotiate

    def test_a_big_spend_on_the_same_bad_terms_is_worth_a_call(self):
        result = negotiate(
            supplier(terms=NET_15, spend=60_000.00), TARGET, funding(), POLICY
        )
        assert result.outcome is Outcome.NEGOTIATE

    def test_the_threshold_is_the_businesss_policy_not_the_tools(self):
        # A saving of 94.52 a year is not worth a call at 500, and is
        # worth one at 50.
        cheap = Policy(standard_net_days=30, min_saving_to_negotiate=50.0)
        result = negotiate(
            supplier(terms=NET_15, spend=5_000.00), TARGET, funding(), cheap
        )
        assert result.outcome is Outcome.NEGOTIATE

    def test_the_same_saving_is_not_worth_a_call_at_a_higher_threshold(self):
        dear = Policy(standard_net_days=30, min_saving_to_negotiate=500.0)
        result = negotiate(
            supplier(terms=NET_15, spend=5_000.00), TARGET, funding(), dear
        )
        assert result.outcome is Outcome.ACCEPT

    def test_a_small_improvement_on_fine_terms_is_not_worth_a_call(self):
        # The terms are fine -- net 30 is the business's own cycle --
        # and the improvement is worth 468.49 a year, which is under
        # the 500 threshold. The threshold has to apply here too, and
        # not only to the bad terms.
        result = negotiate(
            supplier(terms=NET_30, spend=30_000.00), TARGET, funding(), POLICY
        )
        assert result.annual_value == 0.0
        assert result.annual_saving == pytest.approx(468.49, abs=0.01)
        assert result.outcome is Outcome.ACCEPT

    def test_the_same_improvement_is_worth_a_call_at_a_lower_threshold(self):
        cheap = Policy(standard_net_days=30, min_saving_to_negotiate=400.0)
        result = negotiate(
            supplier(terms=NET_30, spend=30_000.00), TARGET, funding(), cheap
        )
        assert result.outcome is Outcome.NEGOTIATE

    def test_there_is_nothing_to_ask_for_without_a_discount(self):
        no_discount = Target(discount_rate=0.0, discount_days=0, net_days=30)
        result = negotiate(supplier(terms=NET_15), no_discount, funding(), POLICY)
        assert result.outcome is Outcome.NOTHING_TO_DO

    def test_a_target_worse_than_what_the_business_has_is_worth_nothing(self):
        # A supplier on net 120 gives ninety days of credit beyond
        # the business's cycle and asks for nothing. Asking them for
        # 2/10 net 30 would trade ninety days of cash for two
        # percent, and at 8% the cash is worth more than the rebate.
        # The tool must not recommend it.
        result = negotiate(supplier(terms=NET_120), TARGET, funding(), POLICY)
        assert result.annual_value > 0
        assert result.annual_saving <= 0
        assert result.outcome is Outcome.ACCEPT

    def test_it_says_the_target_would_not_make_the_terms_better(self):
        result = negotiate(supplier(terms=NET_120), TARGET, funding(), POLICY)
        assert "would not make them any better" in result.reason

    def test_a_discount_the_business_could_not_capture_is_not_worth_asking_for(self):
        # The business's money costs 20%, so a 0.5% discount for
        # seven days -- a 7.93% annual rate -- is worth less than the
        # money it costs to capture.
        rich = funding(cash_yield=0.20, borrowing_rate=0.20)
        target = Target(discount_rate=0.005, discount_days=7, net_days=30)
        result = negotiate(supplier(terms=NET_30), target, rich, POLICY)
        assert result.can_take_discount is False
        assert result.outcome is Outcome.ACCEPT

    def test_the_reason_says_why_the_ask_is_the_wrong_ask(self):
        rich = funding(cash_yield=0.20, borrowing_rate=0.20)
        target = Target(discount_rate=0.005, discount_days=7, net_days=30)
        result = negotiate(supplier(terms=NET_30), target, rich, POLICY)
        assert "not worth having" in result.reason

    def test_a_supplier_that_cannot_be_improved_is_worth_replacing(self):
        # Even the target leaves the terms worse than the cycle.
        target = Target(discount_rate=0.001, discount_days=5, net_days=10)
        result = negotiate(supplier(terms=NET_15), target, funding(), POLICY)
        assert result.outcome is Outcome.REPLACE

    def test_the_benchmark_is_the_businesss_own_money(self):
        result = negotiate(supplier(terms=CLASSIC), TARGET, funding(), POLICY)
        assert result.benchmark == 0.08

    def test_the_benchmark_follows_the_businesss_cash(self):
        poor = negotiate(
            supplier(terms=CLASSIC),
            TARGET,
            Funding(available_cash=0.0, cash_yield=0.04, borrowing_rate=0.12),
            POLICY,
        )
        assert poor.benchmark == 0.12

    def test_every_supplier_gets_a_reason(self):
        result = negotiate(supplier(terms=NET_90), TARGET, funding(), POLICY)
        assert result.reason
        assert len(result.reason) > 20

    def test_the_discount_on_offer_is_judged_on_its_own_merits(self):
        # Cardew's 0.5/7 is worth less than 8%, so the business
        # should not take it, and the tool says so.
        result = negotiate(supplier(terms=TIGHT), TARGET, funding(), POLICY)
        assert result.discount_on_offer_is_worth_taking is False

    def test_a_good_discount_on_offer_is_worth_taking(self):
        result = negotiate(supplier(terms=CLASSIC), TARGET, funding(), POLICY)
        assert result.discount_on_offer_is_worth_taking is True


class TestThePlan:
    """The whole book, and where to push."""

    def test_the_plan_orders_the_calls_by_money(self):
        # The names are in the reverse of the order they should come
        # out in, so a plan that sorted by name would put them the
        # wrong way round.
        suppliers = [
            supplier(name="Aardvark", terms=NET_15, spend=40_000.00),
            supplier(name="Brackwell", terms=NET_15, spend=140_000.00),
            supplier(name="Cardew", terms=NET_15, spend=90_000.00),
        ]
        result = plan(suppliers, TARGET, funding(), POLICY)
        names = [n.supplier.supplier_name for n in result.worth_negotiating]
        assert names == ["Brackwell", "Cardew", "Aardvark"]

    def test_the_plan_does_not_order_the_calls_by_name(self):
        suppliers = [
            supplier(name="Zephyr", terms=NET_15, spend=140_000.00),
            supplier(name="Alpha", terms=NET_15, spend=40_000.00),
        ]
        result = plan(suppliers, TARGET, funding(), POLICY)
        names = [n.supplier.supplier_name for n in result.worth_negotiating]
        assert names[0] == "Zephyr"

    def test_the_plan_totals_the_savings(self):
        suppliers = [
            supplier(name="A", terms=NET_15, spend=90_000.00),
            supplier(name="B", terms=NET_15, spend=40_000.00),
        ]
        result = plan(suppliers, TARGET, funding(), POLICY)
        expected = sum(n.annual_saving for n in result.worth_negotiating)
        assert result.total_annual_saving == pytest.approx(expected)

    def test_the_plan_says_who_to_call_first(self):
        suppliers = [
            supplier(name="Small", terms=NET_15, spend=5_000.00),
            supplier(name="Big", terms=NET_15, spend=90_000.00),
        ]
        result = plan(suppliers, TARGET, funding(), POLICY)
        assert "Big" in result.reason

    def test_a_book_with_nothing_to_negotiate_says_so(self):
        result = plan([supplier(terms=CLASSIC)], TARGET, funding(), POLICY)
        assert result.worth_negotiating == []
        assert "nothing worth negotiating" in result.reason

    def test_the_plan_records_the_benchmark(self):
        result = plan([supplier()], TARGET, funding(), POLICY)
        assert result.benchmark == 0.08

    def test_the_plan_records_the_policy(self):
        result = plan([supplier()], TARGET, funding(), POLICY)
        assert result.policy.standard_net_days == 30

    def test_an_empty_book_is_handled(self):
        result = plan([], TARGET, funding(), POLICY)
        assert result.negotiations == []
        assert result.total_annual_saving == 0.0


class TestTheSummary:
    """The headline numbers."""

    def test_it_counts_the_suppliers(self):
        suppliers = [supplier(name="A"), supplier(name="B")]
        result = plan(suppliers, TARGET, funding(), POLICY)
        summary = portfolio_summary(result)
        assert summary["suppliers"] == 2

    def test_it_counts_the_outcomes(self):
        suppliers = [
            supplier(name="Good", terms=CLASSIC),
            supplier(name="Bad", terms=NET_15, spend=90_000.00),
        ]
        result = plan(suppliers, TARGET, funding(), POLICY)
        summary = portfolio_summary(result)
        assert summary["negotiate"] == 1
        assert summary["accept"] == 1

    def test_it_totals_the_spend(self):
        suppliers = [
            supplier(name="A", spend=100.0),
            supplier(name="B", spend=250.0),
        ]
        result = plan(suppliers, TARGET, funding(), POLICY)
        summary = portfolio_summary(result)
        assert summary["total_spend"] == pytest.approx(350.0)

    def test_it_carries_the_negotiations_to_call(self):
        suppliers = [supplier(name="Bad", terms=NET_15, spend=90_000.00)]
        result = plan(suppliers, TARGET, funding(), POLICY)
        summary = portfolio_summary(result)
        assert len(summary["negotiations"]) == 1
        assert summary["negotiations"][0].supplier.supplier_name == "Bad"


class TestTheInputs:
    """The model holds what the business knows, and refuses nonsense."""

    def test_spend_cannot_be_negative(self):
        with pytest.raises(ValueError):
            SupplierTerms(supplier_name="A", spend=-1.0)

    def test_an_invoice_count_cannot_be_negative(self):
        with pytest.raises(ValueError):
            SupplierTerms(supplier_name="A", invoice_count=-1)

    def test_cash_cannot_be_negative(self):
        with pytest.raises(ValueError):
            Funding(available_cash=-1.0)

    def test_a_yield_cannot_be_negative(self):
        with pytest.raises(ValueError):
            Funding(cash_yield=-0.01)

    def test_a_borrowing_rate_cannot_be_negative(self):
        with pytest.raises(ValueError):
            Funding(borrowing_rate=-0.01)

    def test_the_cycle_cannot_be_negative(self):
        with pytest.raises(ValueError):
            Policy(standard_net_days=-1)

    def test_the_threshold_cannot_be_negative(self):
        with pytest.raises(ValueError):
            Policy(min_saving_to_negotiate=-1.0)

    def test_an_average_invoice_is_the_spend_over_the_count(self):
        s = supplier(spend=1_000.00, invoice_count=4)
        assert s.average_invoice == pytest.approx(250.0)

    def test_a_supplier_with_no_invoices_has_no_average(self):
        s = supplier(spend=1_000.00, invoice_count=0)
        assert s.average_invoice == 0.0
