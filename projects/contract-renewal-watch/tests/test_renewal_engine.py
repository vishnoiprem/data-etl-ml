"""The engine: when the decision has to be made, and what it is worth."""

from datetime import date
from decimal import Decimal

import pytest

from renewal import Contract, RenewalPolicy, assess, watch

AS_OF = date(2026, 11, 30)

POLICY = RenewalPolicy(
    target_decision_days=60,
    acceptable_over_market=Decimal("0.05"),
    walk_away_increase=Decimal("0.15"),
    minimum_value=Decimal("5000.00"),
)


def contract(supplier: str = "Marchmont Contracts", **kwargs) -> Contract:
    defaults = {
        "service": "delivery and haulage",
        "current_annual_cost": Decimal("48000.00"),
        "renews_on": date(2027, 1, 15),
        "notice_days": 60,
        "expected_increase": Decimal("0.08"),
        "market_price": Decimal("46000.00"),
        "can_exit": True,
        "exit_cost": Decimal("0"),
        "switching_days": 30,
        "service_score": 88.0,
    }
    defaults.update(kwargs)
    return Contract(supplier=supplier, **defaults)


class TestTheDeadline:
    def test_the_deadline_is_the_renewal_less_the_notice_period(self):
        result = assess(contract(), POLICY, AS_OF)
        assert result.urgency.notice_deadline == date(2026, 11, 16)

    def test_the_days_are_counted_from_the_day_asked_for(self):
        result = assess(contract(), POLICY, AS_OF)
        assert result.urgency.days_to_deadline == -14

    def test_a_contract_with_no_notice_period_is_due_on_the_day(self):
        # With no notice period the contract renews whatever happens,
        # so the last day to do anything is the day it renews.
        result = assess(
            contract(renews_on=date(2026, 12, 20), notice_days=0), POLICY, AS_OF
        )
        assert result.urgency.notice_deadline == date(2026, 12, 20)
        assert result.urgency.days_to_deadline == 20

    def test_a_passed_deadline_is_overdue(self):
        result = assess(contract(), POLICY, AS_OF)
        assert result.urgency.overdue is True

    def test_a_future_deadline_is_not_overdue(self):
        result = assess(
            contract(renews_on=date(2027, 6, 1), notice_days=60), POLICY, AS_OF
        )
        assert result.urgency.overdue is False

    def test_the_days_late_are_counted_as_a_positive_number(self):
        # There are not negative days left to do something in.
        result = assess(contract(), POLICY, AS_OF)
        assert result.urgency.days_late == 14
        assert result.urgency.days_late >= 0

    def test_a_contract_not_yet_due_is_not_days_late(self):
        # A deadline still in the future means nothing has been missed.
        # Counting it as negative days late would say the buyer had
        # already blown a deadline it had not yet reached.
        result = assess(
            contract(renews_on=date(2027, 6, 1), notice_days=60), POLICY, AS_OF
        )
        assert result.urgency.days_late == 0
        assert result.urgency.days_late >= 0

    def test_the_date_asked_for_is_the_one_used(self):
        # The same contract asked about on a different day gives a
        # different answer, and the answer has to follow the day.
        result = assess(contract(), POLICY, date(2026, 11, 1))
        assert result.urgency.days_to_deadline == 15


class TestWhatHappensIfNothingIsDone:
    def test_the_renewal_cost_is_the_current_cost_with_the_increase(self):
        result = assess(contract(), POLICY, AS_OF)
        assert result.renewal_cost == Decimal("51840.00")

    def test_the_extra_is_what_the_increase_costs_a_year(self):
        result = assess(contract(), POLICY, AS_OF)
        assert result.annual_increase == Decimal("3840.00")

    def test_the_market_gap_is_the_renewal_cost_less_the_market(self):
        result = assess(contract(), POLICY, AS_OF)
        assert result.market_gap == Decimal("5840.00")

    def test_a_contract_with_no_market_price_has_no_gap(self):
        result = assess(contract(market_price=None), POLICY, AS_OF)
        assert result.market_gap == Decimal("0")

    def test_the_target_is_the_market_price_when_there_is_one(self):
        result = assess(contract(), POLICY, AS_OF)
        assert result.target_cost == Decimal("46000.00")

    def test_the_target_is_never_worse_than_the_renewal_cost(self):
        # A target above the price on the table is not a target, it
        # is a worse deal dressed up as a position to negotiate from.
        result = assess(
            contract(
                market_price=None,
                expected_increase=Decimal("0.02"),
                current_annual_cost=Decimal("10000.00"),
            ),
            POLICY,
            AS_OF,
        )
        assert result.target_cost == Decimal("10200.00")
        assert result.target_cost <= result.renewal_cost


class TestWhatToDo:
    def test_a_contract_that_cannot_be_left_is_to_be_renegotiated(self):
        result = assess(
            contract(can_exit=False, renews_on=date(2027, 6, 1)), POLICY, AS_OF
        )
        assert result.action == "renegotiate"

    def test_a_contract_that_cannot_be_left_is_renegotiated_for_that_reason(self):
        # The action alone does not say why. A contract that is also
        # above the market would be renegotiated whatever, so the
        # reason has to name the real cause.
        result = assess(
            contract(
                can_exit=False,
                renews_on=date(2027, 6, 1),
                market_price=None,
                expected_increase=Decimal("0.02"),
            ),
            POLICY,
            AS_OF,
        )
        assert result.action == "renegotiate"
        assert any("cannot be left" in reason for reason in result.reasons)

    def test_a_contract_that_cannot_be_switched_in_time_is_to_be_renegotiated(self):
        # The choice is not really available, so the only thing to do
        # is to negotiate the price. The renewal is far enough ahead
        # that the notice deadline has not passed.
        # The deadline is 10 days away, and it takes 90 days to move.
        result = assess(
            contract(
                switching_days=90,
                renews_on=date(2027, 1, 9),
                notice_days=30,
                market_price=None,
                expected_increase=Decimal("0.02"),
            ),
            POLICY,
            AS_OF,
        )
        assert result.urgency.days_to_deadline == 10
        assert result.action == "renegotiate"

    def test_a_contract_above_the_market_is_to_be_renegotiated(self):
        # The increase is small enough to be acceptable, so the only
        # thing wrong with this contract is the price.
        result = assess(
            contract(
                renews_on=date(2027, 6, 1),
                market_price=Decimal("46000.00"),
                expected_increase=Decimal("0.02"),
                switching_days=0,
            ),
            POLICY,
            AS_OF,
        )
        assert result.action == "renegotiate"

    def test_a_contract_above_the_market_is_renegotiated_for_that_reason(self):
        # A contract that cannot be left is renegotiated whatever the
        # price, so the reason has to name the money when the money is
        # what is wrong.
        result = assess(
            contract(
                renews_on=date(2027, 6, 1),
                can_exit=True,
                market_price=Decimal("46000.00"),
                expected_increase=Decimal("0.02"),
                switching_days=0,
            ),
            POLICY,
            AS_OF,
        )
        assert result.action == "renegotiate"
        assert any("above the market price" in reason for reason in result.reasons)

    def test_a_passed_deadline_means_the_price_is_committed(self):
        result = assess(contract(), POLICY, AS_OF)
        assert result.action == "price committed"

    def test_a_small_contract_is_only_noted(self):
        result = assess(
            contract(
                current_annual_cost=Decimal("3200.00"),
                renews_on=date(2027, 6, 1),
                switching_days=0,
                market_price=None,
                expected_increase=Decimal("0.05"),
            ),
            POLICY,
            AS_OF,
        )
        assert result.action == "note"

    def test_a_contract_due_soon_is_to_be_decided_now(self):
        # Renewing on 20 December with 30 days of notice means the
        # deadline is 20 November, ten days ago. A contract renewing
        # sooner still, with 14 days of notice, is due on 2 December.
        result = assess(
            contract(
                renews_on=date(2026, 12, 16),
                notice_days=14,
                switching_days=0,
                market_price=None,
                expected_increase=Decimal("0.05"),
            ),
            POLICY,
            AS_OF,
        )
        assert result.urgency.days_to_deadline == 2
        assert result.action == "decide now"

    def test_a_contract_with_time_to_spare_is_only_monitored(self):
        result = assess(
            contract(
                renews_on=date(2027, 6, 1),
                notice_days=60,
                switching_days=0,
                market_price=None,
                expected_increase=Decimal("0.02"),
            ),
            POLICY,
            AS_OF,
        )
        assert result.action == "monitor"


class TestTheReasons:
    def test_a_passed_deadline_is_reported_as_passed(self):
        result = assess(contract(), POLICY, AS_OF)
        assert any("deadline passed" in reason for reason in result.reasons)

    def test_the_price_being_committed_is_said(self):
        result = assess(contract(), POLICY, AS_OF)
        assert any("already committed" in reason for reason in result.reasons)

    def test_the_money_above_the_market_is_said(self):
        result = assess(contract(), POLICY, AS_OF)
        assert any("above the market price" in reason for reason in result.reasons)

    def test_a_contract_that_cannot_be_left_is_said(self):
        result = assess(
            contract(can_exit=False, renews_on=date(2027, 6, 1)), POLICY, AS_OF
        )
        assert any("cannot be left" in reason for reason in result.reasons)

    def test_the_number_of_days_left_is_never_negative(self):
        result = assess(contract(), POLICY, AS_OF)
        for reason in result.reasons:
            assert "-14 days to do it in" not in reason

    def test_one_day_is_said_as_one_day_and_not_one_days(self):
        # The deadline is one day away, so it is "1 day away".
        result = assess(
            contract(
                renews_on=date(2026, 12, 31),
                notice_days=30,
                switching_days=0,
                market_price=None,
                expected_increase=Decimal("0.02"),
            ),
            POLICY,
            AS_OF,
        )
        assert result.urgency.days_to_deadline == 1
        joined = " ".join(result.reasons)
        assert "1 day away" in joined
        assert "1 days" not in joined

    def test_no_time_left_is_not_said_as_zero_days(self):
        result = assess(contract(), POLICY, AS_OF)
        joined = " ".join(result.reasons)
        assert "no time left" in joined
        assert "0 days to do it in" not in joined


class TestTheWholeBook:
    def test_the_book_holds_every_contract(self):
        contracts = [
            contract("A", renews_on=date(2027, 1, 15)),
            contract("B", renews_on=date(2027, 6, 1)),
        ]
        result = watch(contracts, POLICY, AS_OF)
        assert len(result.contracts) == 2

    def test_the_extra_is_the_sum_over_the_whole_book(self):
        contracts = [
            contract("A", current_annual_cost=Decimal("10000.00")),
            contract("B", current_annual_cost=Decimal("20000.00")),
        ]
        result = watch(contracts, POLICY, AS_OF)
        assert result.total_at_stake == Decimal("800.00") + Decimal("1600.00")

    def test_the_money_still_winnable_is_not_the_money_already_committed(self):
        # Two contracts above the market. One has a deadline that has
        # passed and the other has not. The one that has passed is
        # gone, and adding it to the money that can still be saved
        # says the buyer can save money that has already been spent.
        #
        # Both renew at 8% more, so both land 5,800.00 above the
        # 5,000.00 market price.
        contracts = [
            contract(
                "Gone",
                renews_on=date(2026, 12, 1),
                notice_days=60,
                current_annual_cost=Decimal("10000.00"),
                market_price=Decimal("5000.00"),
            ),
            contract(
                "Winnable",
                renews_on=date(2027, 6, 1),
                notice_days=60,
                current_annual_cost=Decimal("10000.00"),
                market_price=Decimal("5000.00"),
            ),
        ]
        result = watch(contracts, POLICY, AS_OF)
        assert result.total_market_gap == Decimal("5800.00") + Decimal("5800.00")
        assert result.committed_gap == Decimal("5800.00")
        assert result.recoverable_gap == Decimal("5800.00")

    def test_the_urgent_ones_are_the_overdue_and_the_due_within_a_month(self):
        contracts = [
            contract("Overdue", renews_on=date(2026, 12, 1), notice_days=60),
            contract("Soon", renews_on=date(2026, 12, 20), notice_days=30),
            contract("Later", renews_on=date(2027, 6, 1), notice_days=60),
        ]
        result = watch(contracts, POLICY, AS_OF)
        assert {a.supplier for a in result.urgent} == {"Overdue", "Soon"}

    def test_a_contract_due_in_months_is_not_urgent(self):
        # A contract with four months to run is not a fire, and calling
        # it one buries the ones that are.
        contracts = [
            contract("Later", renews_on=date(2027, 6, 1), notice_days=60),
        ]
        result = watch(contracts, POLICY, AS_OF)
        assert result.urgent == []

    def test_the_contracts_are_grouped_by_what_to_do(self):
        contracts = [
            contract("Gone", renews_on=date(2026, 12, 1), notice_days=60),
            contract(
                "Fine",
                renews_on=date(2027, 6, 1),
                notice_days=60,
                switching_days=0,
                market_price=None,
                expected_increase=Decimal("0.02"),
            ),
        ]
        result = watch(contracts, POLICY, AS_OF)
        groups = result.by_action
        assert "Gone" in [a.supplier for a in groups["price committed"]]
        assert "Fine" in [a.supplier for a in groups["monitor"]]

    def test_an_empty_book_is_not_a_problem(self):
        result = watch([], POLICY, AS_OF)
        assert result.contracts == []
        assert result.total_at_stake == Decimal("0")
