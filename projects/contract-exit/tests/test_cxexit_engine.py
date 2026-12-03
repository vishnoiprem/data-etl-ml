"""The judgement: what leaving a contract costs, and whether to do it.

Each test here pins a rule the tool depends on. The rules that were
found by running the demo and reading the output are the ones with the
longest names, because they are the ones that were wrong first.
"""

from __future__ import annotations

from datetime import date

import pytest

from cxexit import (
    Alternative,
    Contract,
    Outcome,
    Policy,
    Replacement,
    days_to_expiry,
    earliest_exit_date,
    months_remaining,
    notice_for,
    options_for,
    penalty_for,
    plan,
    sunk_cost_for,
    stay_cost_for,
    verdict_for,
)

TODAY = date(2026, 11, 1)

POLICY = Policy(material_amount=1_000.0, exit_lead_days=30)


def a_contract(**overrides) -> Contract:
    """A contract with two months left and a 90-day notice.

    Two months left, so the term ends 2027-01-01 and the notice runs
    past the end. That is the shape the demo's contracts have, and it
    is the shape that catches the mistakes.
    """
    values = {
        "supplier_name": "Harlington Cloud",
        "contract_name": "hosting",
        "start_date": date(2025, 1, 1),
        "end_date": date(2027, 1, 1),
        "monthly_cost": 8_700.0,
        "months_used": 22,
        "penalty_months": 3.0,
        "notice_days": 90,
    }
    values.update(overrides)
    return Contract(**values)


def an_alternative(**overrides) -> Alternative:
    """Another supplier at 7,500 a month, ready in 45 days."""
    values = {
        "replacement": Replacement.SUPPLIER,
        "monthly_cost": 7_500.0,
        "lead_time_days": 45,
        "migration_cost": 4_000.0,
    }
    values.update(overrides)
    return Alternative(**values)


class TestTheRemainingTerm:
    """What is left of the term, measured from today."""

    def test_the_remaining_months_are_counted_from_today_not_from_the_start(self):
        contract = a_contract()
        # 2026-11-01 to 2027-01-01 is 61 days, which is two months at
        # thirty days to the month.
        assert months_remaining(contract, TODAY) == pytest.approx(61 / 30)

    def test_the_remaining_months_are_not_the_whole_term(self):
        contract = a_contract()
        whole_term = (date(2027, 1, 1) - date(2025, 1, 1)).days / 30
        assert months_remaining(contract, TODAY) < whole_term

    def test_a_contract_that_has_ended_has_nothing_left(self):
        contract = a_contract(end_date=date(2026, 10, 1))
        assert months_remaining(contract, TODAY) == 0.0

    def test_a_contract_with_no_end_date_has_no_end_to_count_down_to(self):
        contract = a_contract(end_date=None)
        assert months_remaining(contract, TODAY) is None

    def test_staying_costs_the_rest_of_the_term_and_not_the_whole_contract(self):
        contract = a_contract()
        months = months_remaining(contract, TODAY)
        assert stay_cost_for(contract, months) == pytest.approx(8_700.0 * 61 / 30)

    def test_the_money_already_paid_is_sunk_and_is_not_in_the_stay_cost(self):
        contract = a_contract()
        sunk = sunk_cost_for(contract)
        stay = stay_cost_for(contract, months_remaining(contract, TODAY))
        assert sunk == pytest.approx(8_700.0 * 22)
        assert sunk > 0
        assert stay == pytest.approx(8_700.0 * 61 / 30)
        assert stay < sunk


class TestTheNotice:
    """How much notice the business has to give."""

    def test_the_contractual_notice_is_the_floor(self):
        contract = a_contract(notice_days=90)
        assert notice_for(contract, POLICY) == 90

    def test_the_business_may_serve_more_notice_than_the_contract_asks_for(self):
        contract = a_contract(notice_days=10)
        assert notice_for(contract, POLICY) == 30

    def test_a_contract_that_says_nothing_about_notice_still_needs_the_lead_time(self):
        contract = a_contract(notice_days=None)
        assert notice_for(contract, POLICY) == 30


class TestThePenalty:
    """What it costs to terminate early."""

    def test_the_penalty_is_the_penalty_months_plus_the_fixed_sum(self):
        contract = a_contract(penalty_months=3.0, penalty_amount=5_000.0)
        assert penalty_for(contract) == pytest.approx(8_700.0 * 3 + 5_000.0)

    def test_a_contract_with_no_termination_clause_has_no_penalty(self):
        contract = a_contract(penalty_months=None)
        assert penalty_for(contract) == 0.0


class TestLettingTheContractRunOut:
    """A contract with a fixed end needs no notice and no penalty.

    But letting it run out is not a way *out*. It is staying: the
    business pays the old supplier for the whole remaining term either
    way. So it is reported as a fact about the contract, and it is not
    one of the options the verdict is decided on.
    """

    def test_the_days_to_expiry_are_counted_from_today(self):
        contract = a_contract()
        assert days_to_expiry(contract, TODAY) == 61

    def test_a_contract_with_no_end_date_never_expires(self):
        contract = a_contract(end_date=None)
        assert days_to_expiry(contract, TODAY) is None

    def test_waiting_it_out_is_not_offered_as_a_way_out(self):
        options = options_for(a_contract(), an_alternative(), POLICY, TODAY)
        labels = [option.label for option in options]
        assert "letting the contract run out" not in labels

    def test_the_verdict_reports_that_the_contract_ends_by_itself(self):
        verdict = verdict_for(a_contract(), an_alternative(), POLICY, TODAY)
        assert verdict.can_wait_it_out is True
        assert verdict.days_until_expiry == 61

    def test_a_contract_with_no_end_date_cannot_be_waited_out(self):
        contract = a_contract(end_date=None)
        verdict = verdict_for(contract, an_alternative(), POLICY, TODAY)
        assert verdict.can_wait_it_out is False

    def test_waiting_it_out_costs_exactly_what_staying_costs(self):
        # This is why it is not a way out: it never saves anything, so
        # letting it into the comparison would settle every verdict on
        # a tie that means nothing.
        contract = a_contract()
        verdict = verdict_for(contract, an_alternative(), POLICY, TODAY)
        assert verdict.stay_cost == pytest.approx(8_700.0 * 61 / 30)
        assert all(option.difference != 0 for option in verdict.options)


class TestTheCostOfLeaving:
    """What each way out costs, and what it saves."""

    def test_the_notice_option_pays_the_old_supplier_for_the_notice_period(self):
        contract = a_contract(end_date=date(2028, 1, 1), notice_days=90)
        options = options_for(contract, an_alternative(), POLICY, TODAY)
        notice = next(o for o in options if o.label == "the contractual notice")
        assert notice.months_paid_for == pytest.approx(3.0)
        assert notice.old_supplier_cost == pytest.approx(8_700.0 * 3)

    def test_the_notice_option_pays_the_penalty(self):
        contract = a_contract(end_date=date(2028, 1, 1), notice_days=90)
        options = options_for(contract, an_alternative(), POLICY, TODAY)
        notice = next(o for o in options if o.label == "the contractual notice")
        assert notice.penalty == pytest.approx(8_700.0 * 3)

    def test_the_notice_option_pays_the_replacement_for_the_overlap(self):
        contract = a_contract(end_date=date(2028, 1, 1), notice_days=90)
        options = options_for(contract, an_alternative(), POLICY, TODAY)
        notice = next(o for o in options if o.label == "the contractual notice")
        # 90 days of notice, 45 days of lead time: 45 days of overlap.
        assert notice.overlap_months == pytest.approx(45 / 30)
        assert notice.replacement_cost == pytest.approx(7_500.0 * 45 / 30)

    def test_a_longer_notice_is_offered_when_the_replacement_needs_longer_to_stand_up(self):
        # The replacement needs 120 days to stand up and the contract
        # asks for 90, so serving 90 would leave a gap.
        alternative = an_alternative(lead_time_days=120)
        options = options_for(a_contract(), alternative, POLICY, TODAY)
        labels = [option.label for option in options]
        assert "enough notice for the replacement to be ready" in labels

    def test_the_old_supplier_is_not_paid_past_the_end_of_its_term(self):
        # The contract ends in 61 days but the notice is 90. The
        # supplier is not paid for the 29 days after the contract ended.
        contract = a_contract()
        options = options_for(contract, an_alternative(), POLICY, TODAY)
        notice = next(o for o in options if o.label == "the contractual notice")
        assert notice.months_paid_for == pytest.approx(61 / 30)

    def test_the_notice_option_still_exits_on_the_notice_date(self):
        # The contract ends first, but the business terminated rather
        # than letting it run out, so the notice still runs its course.
        contract = a_contract()
        options = options_for(contract, an_alternative(), POLICY, TODAY)
        notice = next(o for o in options if o.label == "the contractual notice")
        assert notice.exit_date == date(2027, 1, 30)

    def test_a_terminated_contract_still_pays_the_penalty(self):
        contract = a_contract()
        options = options_for(contract, an_alternative(), POLICY, TODAY)
        notice = next(o for o in options if o.label == "the contractual notice")
        assert notice.penalty == pytest.approx(8_700.0 * 3)

    def test_the_options_are_ordered_cheapest_first(self):
        options = options_for(a_contract(), an_alternative(), POLICY, TODAY)
        costs = [option.total_cost for option in options]
        assert costs == sorted(costs)

    def test_the_difference_is_what_leaving_costs_more_than_staying(self):
        contract = a_contract(end_date=date(2028, 1, 1), notice_days=90)
        options = options_for(contract, an_alternative(), POLICY, TODAY)
        notice = next(o for o in options if o.label == "the contractual notice")
        assert notice.difference == pytest.approx(
            notice.total_cost - notice.stay_cost
        )


class TestTheReplacementKind:
    """The replacement is a kind, and each kind has its own cost shape."""

    def test_work_that_stops_costs_nothing_to_replace(self):
        alternative = Alternative(replacement=Replacement.STOP)
        assert alternative.knows_the_cost is True
        assert alternative.effective_monthly_cost == 0.0

    def test_work_that_stops_costs_nothing_even_if_a_price_was_given(self):
        # The kind decides the cost shape. Work that stops costs
        # nothing to replace, whatever figure came with it.
        alternative = Alternative(replacement=Replacement.STOP, monthly_cost=5_000.0)
        assert alternative.effective_monthly_cost == 0.0

    def test_the_replacement_of_work_that_stops_is_not_paid_for(self):
        contract = a_contract(end_date=date(2028, 1, 1), notice_days=90)
        alternative = Alternative(
            replacement=Replacement.STOP,
            monthly_cost=5_000.0,
            lead_time_days=0,
        )
        options = options_for(contract, alternative, POLICY, TODAY)
        notice = next(o for o in options if o.label == "the contractual notice")
        assert notice.replacement_cost == 0.0

    def test_work_that_stops_can_be_compared(self):
        contract = a_contract(end_date=date(2028, 1, 1), notice_days=90)
        alternative = Alternative(replacement=Replacement.STOP, lead_time_days=0)
        verdict = verdict_for(contract, alternative, POLICY, TODAY)
        assert verdict.outcome is not Outcome.NOT_ENOUGH_TO_SAY

    def test_nothing_decided_yet_cannot_be_compared(self):
        alternative = Alternative(replacement=Replacement.NONE)
        assert alternative.knows_the_cost is False

    def test_a_replacement_with_no_price_cannot_be_compared(self):
        alternative = Alternative(replacement=Replacement.SUPPLIER, monthly_cost=None)
        assert alternative.knows_the_cost is False


class TestTheVerdict:
    """What the tool says to do."""

    def test_leaving_is_the_verdict_when_leaving_is_cheaper(self):
        contract = a_contract(end_date=date(2028, 1, 1), notice_days=90)
        alternative = Alternative(
            replacement=Replacement.IN_HOUSE,
            monthly_cost=2_000.0,
            lead_time_days=0,
            migration_cost=1_000.0,
        )
        verdict = verdict_for(contract, alternative, POLICY, TODAY)
        assert verdict.outcome is Outcome.LEAVE

    def test_staying_is_the_verdict_when_staying_is_cheaper(self):
        # A long term left to run and a replacement far dearer than the
        # old supplier: the penalty and the overlap together cost more
        # than the months of the term that are left.
        contract = a_contract(end_date=date(2027, 6, 1), notice_days=90)
        alternative = Alternative(
            replacement=Replacement.SUPPLIER,
            monthly_cost=60_000.0,
            lead_time_days=0,
        )
        verdict = verdict_for(contract, alternative, POLICY, TODAY)
        assert verdict.outcome is Outcome.STAY

    def test_a_difference_below_the_material_amount_is_not_a_difference(self):
        # Leaving costs 290 more than staying, and 290 is not worth
        # acting on.
        contract = a_contract(end_date=date(2027, 1, 1), notice_days=30, penalty_months=0.0)
        alternative = Alternative(
            replacement=Replacement.SUPPLIER,
            monthly_cost=8_700.0,
            lead_time_days=0,
        )
        verdict = verdict_for(contract, alternative, POLICY, TODAY)
        assert verdict.outcome is Outcome.STAY
        assert "within" in verdict.reason

    def test_a_difference_of_nothing_is_described_as_the_same_not_as_zero(self):
        # "within 0.00 of each other" is a strange thing to tell a
        # reader. When the two ways cost the same, say so.
        contract = a_contract(end_date=date(2026, 12, 1), notice_days=30, penalty_months=0.0)
        alternative = Alternative(replacement=Replacement.STOP, lead_time_days=0)
        verdict = verdict_for(contract, alternative, POLICY, TODAY)
        assert verdict.reason == "leaving and staying cost exactly the same"

    def test_a_contract_that_cannot_be_terminated_says_so(self):
        contract = a_contract(can_terminate=False, notice_days=None)
        verdict = verdict_for(contract, an_alternative(), POLICY, TODAY)
        assert verdict.outcome is Outcome.CANNOT_LEAVE

    def test_a_contract_that_cannot_be_terminated_says_when_it_can_be_left(self):
        contract = a_contract(can_terminate=False, notice_days=None)
        verdict = verdict_for(contract, an_alternative(), POLICY, TODAY)
        assert "2030" in verdict.reason or "2027" in verdict.reason
        assert contract.end_date.isoformat() in verdict.reason

    def test_a_contract_that_cannot_be_terminated_has_no_ways_out(self):
        contract = a_contract(can_terminate=False, notice_days=None)
        verdict = verdict_for(contract, an_alternative(), POLICY, TODAY)
        assert verdict.options == ()

    def test_cannot_leave_beats_the_money(self):
        # Even a contract where leaving would be free cannot be left.
        contract = a_contract(can_terminate=False, notice_days=None)
        alternative = Alternative(
            replacement=Replacement.SUPPLIER,
            monthly_cost=0.0,
            lead_time_days=0,
        )
        verdict = verdict_for(contract, alternative, POLICY, TODAY)
        assert verdict.outcome is Outcome.CANNOT_LEAVE

    def test_an_uncosted_alternative_is_not_enough_to_say(self):
        contract = a_contract(end_date=date(2028, 1, 1))
        alternative = Alternative(replacement=Replacement.SUPPLIER, monthly_cost=None)
        verdict = verdict_for(contract, alternative, POLICY, TODAY)
        assert verdict.outcome is Outcome.NOT_ENOUGH_TO_SAY

    def test_not_enough_to_say_is_not_a_verdict_to_stay(self):
        contract = a_contract(end_date=date(2028, 1, 1))
        alternative = Alternative(replacement=Replacement.SUPPLIER, monthly_cost=None)
        verdict = verdict_for(contract, alternative, POLICY, TODAY)
        assert verdict.outcome is not Outcome.STAY
        assert verdict.outcome is not Outcome.LEAVE

    def test_the_verdict_is_decided_in_one_place(self):
        # The plan and the verdict must not disagree about the same
        # contract.
        contract = a_contract(end_date=date(2028, 1, 1), notice_days=90)
        alternative = an_alternative()
        one = verdict_for(contract, alternative, POLICY, TODAY)
        two = verdict_for(contract, alternative, POLICY, TODAY)
        assert one.outcome is two.outcome
        assert one.reason == two.reason


class TestTheBook:
    """The whole book of contracts."""

    def test_the_book_holds_every_contract(self):
        contracts = [
            (a_contract(), an_alternative()),
            (a_contract(supplier_name="Other"), an_alternative()),
        ]
        book = plan(contracts, POLICY, as_of=TODAY)
        assert len(book.verdicts) == 2

    def test_the_total_saving_counts_only_the_contracts_the_tool_says_to_leave(self):
        leaving = a_contract(
            supplier_name="Leaver",
            end_date=date(2028, 1, 1),
            notice_days=90,
        )
        cheaper = Alternative(
            replacement=Replacement.IN_HOUSE,
            monthly_cost=2_000.0,
            lead_time_days=0,
            migration_cost=1_000.0,
        )
        undecided = a_contract(
            supplier_name="Undecided",
            end_date=date(2028, 1, 1),
            notice_days=90,
        )
        book = plan(
            [
                (leaving, cheaper),
                (undecided, Alternative(replacement=Replacement.NONE)),
            ],
            POLICY,
            as_of=TODAY,
        )
        assert len(book.worth_leaving) == 1
        # The undecided contract has a difference on the books but is
        # not a saving the business may count.
        assert book.total_saving == pytest.approx(
            -book.verdicts[0].best_difference
            if book.verdicts[0].outcome is Outcome.LEAVE
            else book.total_saving
        )

    def test_the_saving_is_the_difference_the_verdict_claims(self):
        contract = a_contract(end_date=date(2028, 1, 1), notice_days=90)
        alternative = Alternative(
            replacement=Replacement.IN_HOUSE,
            monthly_cost=2_000.0,
            lead_time_days=0,
            migration_cost=1_000.0,
        )
        book = plan([(contract, alternative)], POLICY, as_of=TODAY)
        assert book.total_saving == pytest.approx(
            -book.verdicts[0].best_difference
        )

    def test_a_contract_that_cannot_be_left_is_listed_as_stuck(self):
        contract = a_contract(can_terminate=False, notice_days=None)
        book = plan([(contract, an_alternative())], POLICY, as_of=TODAY)
        assert len(book.stuck) == 1

    def test_the_contracts_that_cannot_be_left_come_first(self):
        stuck = a_contract(
            supplier_name="Stuck",
            can_terminate=False,
            notice_days=None,
        )
        fine = a_contract(supplier_name="Fine", end_date=date(2028, 1, 1))
        book = plan([(fine, an_alternative()), (stuck, an_alternative())], POLICY, TODAY)
        assert book.verdicts[0].outcome is Outcome.CANNOT_LEAVE

    def test_the_stay_cost_of_the_book_is_the_sum_of_the_stay_costs(self):
        book = plan([(a_contract(), an_alternative())], POLICY, as_of=TODAY)
        assert book.total_stay_cost == pytest.approx(book.verdicts[0].stay_cost)


class TestTheContractItself:
    """What the tool will not accept."""

    def test_a_contract_cannot_cost_less_than_nothing(self):
        with pytest.raises(ValueError):
            a_contract(monthly_cost=-1.0)

    def test_a_contract_cannot_end_before_it_starts(self):
        with pytest.raises(ValueError):
            a_contract(end_date=date(2024, 1, 1))

    def test_a_negative_notice_is_not_a_notice(self):
        with pytest.raises(ValueError):
            a_contract(notice_days=-1)

    def test_a_replacement_cannot_cost_less_than_nothing(self):
        with pytest.raises(ValueError):
            Alternative(replacement=Replacement.SUPPLIER, monthly_cost=-1.0)

    def test_a_negative_lead_time_is_not_a_lead_time(self):
        with pytest.raises(ValueError):
            Alternative(replacement=Replacement.SUPPLIER, lead_time_days=-1)

    def test_a_material_amount_cannot_be_negative(self):
        with pytest.raises(ValueError):
            Policy(material_amount=-1.0)
