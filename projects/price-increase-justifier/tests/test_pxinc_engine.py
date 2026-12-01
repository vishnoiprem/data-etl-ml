"""The engine: what a supplier's price increase means."""

from __future__ import annotations

from datetime import date

import pytest

from pxinc import (
    Line,
    Notice,
    Outcome,
    Policy,
    Reference,
    decision_deadline_for,
    excess_over,
    notice_was_short,
    plan,
    price_at,
    reference_for,
    verdict_for,
    verdict_for_line,
)

TODAY = date(2026, 11, 1)

POLICY = Policy(
    decision_lead_days=30,
    contract_min_notice_days=90,
    material_amount=500.0,
)


def a_line(**overrides) -> Line:
    """A line with sensible defaults, overridable."""
    defaults = {
        "line_name": "hosting",
        "current_price": 10_000.0,
        "requested_increase_pct": 9.0,
        "contract_cap_pct": 3.0,
        "benchmark_increase_pct": 3.5,
    }
    defaults.update(overrides)
    return Line(**defaults)


def a_notice(**overrides) -> Notice:
    """A notice with sensible defaults, overridable.

    The default notice is served *properly* -- 120 days, when the
    contract asks for 90 -- so that a test about the price is not
    accidentally a test about the notice.
    """
    defaults = {
        "supplier_name": "Harlington Cloud",
        "lines": (a_line(),),
        "effective_date": date(2026, 12, 15),
        "notice_days": 120,
        "received_date": date(2026, 10, 16),
    }
    defaults.update(overrides)
    return Notice(**defaults)


class TestTheYardstick:
    def test_a_cap_alone_is_the_yardstick(self):
        line = a_line(contract_cap_pct=3.0, benchmark_increase_pct=None)
        assert reference_for(line) == (Reference.CONTRACT, 3.0)

    def test_a_benchmark_alone_is_the_yardstick(self):
        line = a_line(contract_cap_pct=None, benchmark_increase_pct=4.0)
        assert reference_for(line) == (Reference.BENCHMARK, 4.0)

    def test_neither_is_no_yardstick(self):
        line = a_line(contract_cap_pct=None, benchmark_increase_pct=None)
        assert reference_for(line) == (Reference.NONE, None)

    def test_the_lower_of_the_two_is_the_yardstick(self):
        line = a_line(contract_cap_pct=3.0, benchmark_increase_pct=5.0)
        assert reference_for(line) == (Reference.CONTRACT, 3.0)

    def test_the_benchmark_wins_when_it_is_lower(self):
        line = a_line(contract_cap_pct=4.0, benchmark_increase_pct=2.5)
        assert reference_for(line) == (Reference.BENCHMARK, 2.5)

    def test_a_benchmark_cannot_lift_the_yardstick_above_the_cap(self):
        """Paying the benchmark when the contract caps lower is still an
        overpayment relative to the contract, so the benchmark cannot
        raise the yardstick above the cap.
        """
        line = a_line(contract_cap_pct=2.0, benchmark_increase_pct=9.0)
        reference, pct = reference_for(line)
        assert reference is Reference.CONTRACT
        assert pct == 2.0


class TestTheExcess:
    def test_the_excess_is_the_money_above_the_yardstick(self):
        line = a_line(current_price=10_000.0, requested_increase_pct=9.0)
        assert excess_over(line, 3.0) == pytest.approx(600.0)

    def test_an_excess_is_never_negative(self):
        line = a_line(current_price=10_000.0, requested_increase_pct=2.0)
        assert excess_over(line, 3.0) == 0.0

    def test_the_price_after_an_increase(self):
        line = a_line(current_price=10_000.0)
        assert price_at(line, 9.0) == pytest.approx(10_900.0)


class TestTheLine:
    def test_the_price_if_the_notice_is_accepted(self):
        verdict = verdict_for_line(a_line(current_price=10_000.0, requested_increase_pct=9.0))
        assert verdict.requested_price == pytest.approx(10_900.0)

    def test_the_price_the_contract_entitles_the_buyer_to(self):
        verdict = verdict_for_line(a_line(current_price=10_000.0, contract_cap_pct=3.0))
        assert verdict.entitled_price == pytest.approx(10_300.0)

    def test_the_price_the_market_says_is_fair(self):
        verdict = verdict_for_line(a_line(current_price=10_000.0, benchmark_increase_pct=3.5))
        assert verdict.fair_price == pytest.approx(10_350.0)

    def test_a_line_with_no_cap_has_no_entitled_price(self):
        verdict = verdict_for_line(a_line(contract_cap_pct=None))
        assert verdict.entitled_price is None

    def test_a_line_with_no_benchmark_has_no_fair_price(self):
        verdict = verdict_for_line(a_line(benchmark_increase_pct=None))
        assert verdict.fair_price is None

    def test_the_money_the_increase_adds(self):
        verdict = verdict_for_line(a_line(current_price=10_000.0, requested_increase_pct=9.0))
        assert verdict.increase_amount == pytest.approx(900.0)

    def test_a_line_with_no_yardstick_has_no_excess(self):
        verdict = verdict_for_line(a_line(contract_cap_pct=None, benchmark_increase_pct=None))
        assert verdict.excess_over_reference is None

    def test_the_contract_gap_exists_even_when_the_market_is_the_yardstick(self):
        """The contract cap is a promise the supplier has broken whether
        or not the market is the lower yardstick.
        """
        verdict = verdict_for_line(
            a_line(current_price=42_000.0, requested_increase_pct=6.0,
                   contract_cap_pct=4.0, benchmark_increase_pct=2.5)
        )
        assert verdict.reference is Reference.BENCHMARK
        assert verdict.excess_over_contract == pytest.approx(840.0)
        assert verdict.excess_over_benchmark == pytest.approx(1_470.0)


class TestTheDeadline:
    def test_the_deadline_is_the_effective_date_less_the_lead_time(self):
        notice = a_notice(effective_date=date(2026, 12, 15), received_date=date(2026, 10, 16))
        assert decision_deadline_for(notice, POLICY) == date(2026, 11, 15)

    def test_the_deadline_is_never_before_the_notice_arrived(self):
        """A business cannot be told to decide by a date that had already
        passed when the notice landed on its desk.
        """
        notice = a_notice(
            effective_date=date(2026, 11, 20),
            received_date=date(2026, 11, 1),
        )
        assert decision_deadline_for(notice, POLICY) == date(2026, 11, 1)

    def test_a_zero_lead_time_means_the_effective_date(self):
        notice = a_notice(effective_date=date(2026, 12, 15), received_date=date(2026, 10, 16))
        assert decision_deadline_for(notice, Policy(decision_lead_days=0)) == date(2026, 12, 15)


class TestTheNotice:
    def test_a_short_notice_is_one_served_too_late_to_be_valid(self):
        assert notice_was_short(a_notice(notice_days=60), POLICY) is True

    def test_a_notice_with_enough_days_is_not_short(self):
        assert notice_was_short(a_notice(notice_days=90), POLICY) is False

    def test_without_a_contract_requirement_no_notice_is_short(self):
        policy = Policy(contract_min_notice_days=None)
        assert notice_was_short(a_notice(notice_days=1), policy) is False

    def test_the_basket_costs_what_the_lines_cost_today(self):
        notice = a_notice(
            lines=(
                a_line(line_name="a", current_price=1_000.0),
                a_line(line_name="b", current_price=2_000.0),
            )
        )
        assert notice.current_total == pytest.approx(3_000.0)

    def test_the_basket_costs_more_if_the_notice_is_accepted(self):
        notice = a_notice(
            lines=(
                a_line(line_name="a", current_price=1_000.0, requested_increase_pct=10.0),
                a_line(line_name="b", current_price=2_000.0, requested_increase_pct=5.0),
            )
        )
        assert notice.requested_total == pytest.approx(3_200.0)

    def test_the_overspend_is_measured_against_the_whole_basket(self):
        """The budget belongs to the notice, so a notice covering two
        items does not have its budget counted twice.

        The notice has two lines and one budget. Comparing each line
        against the budget would give -1900 + -800 = -2700, which is
        nonsense; comparing the basket against the budget gives 300.
        """
        notice = a_notice(
            lines=(
                a_line(line_name="a", current_price=1_000.0, requested_increase_pct=10.0),
                a_line(line_name="b", current_price=2_000.0, requested_increase_pct=10.0),
            ),
            budgeted_spend=3_000.0,
        )
        assert notice.overspend_vs_budget == pytest.approx(300.0)

    def test_without_a_budget_there_is_no_overspend(self):
        assert a_notice(budgeted_spend=None).overspend_vs_budget is None


class TestTheVerdict:
    def test_an_ask_within_the_cap_is_accepted(self):
        verdict = verdict_for(
            a_notice(lines=(a_line(requested_increase_pct=2.0, contract_cap_pct=3.0),)),
            POLICY,
            TODAY,
        )
        assert verdict.outcome is Outcome.ACCEPT

    def test_an_ask_above_the_cap_is_worth_pushing(self):
        verdict = verdict_for(
            a_notice(lines=(a_line(requested_increase_pct=9.0, contract_cap_pct=3.0),)),
            POLICY,
            TODAY,
        )
        assert verdict.outcome is Outcome.PUSH

    def test_a_short_notice_is_worth_challenging(self):
        verdict = verdict_for(
            a_notice(lines=(a_line(requested_increase_pct=9.0, contract_cap_pct=3.0),),
                     notice_days=60),
            POLICY,
            TODAY,
        )
        assert verdict.outcome is Outcome.CHALLENGE

    def test_a_short_notice_within_the_cap_is_still_worth_challenging(self):
        """The notice itself is worth asking about even when the price
        is not.
        """
        verdict = verdict_for(
            a_notice(lines=(a_line(requested_increase_pct=2.0, contract_cap_pct=3.0),),
                     notice_days=60),
            POLICY,
            TODAY,
        )
        assert verdict.outcome is Outcome.CHALLENGE

    def test_a_notice_with_no_yardstick_cannot_be_judged(self):
        verdict = verdict_for(
            a_notice(lines=(a_line(contract_cap_pct=None, benchmark_increase_pct=None),)),
            POLICY,
            TODAY,
        )
        assert verdict.outcome is Outcome.NO_REFERENCE

    def test_a_gap_too_small_to_be_worth_the_effort_is_accepted(self):
        policy = Policy(decision_lead_days=30, material_amount=5_000.0)
        verdict = verdict_for(
            a_notice(lines=(a_line(current_price=1_000.0, requested_increase_pct=9.0),)),
            policy,
            TODAY,
        )
        assert verdict.outcome is Outcome.ACCEPT

    def test_a_passed_deadline_is_too_late(self):
        notice = a_notice(effective_date=date(2026, 11, 5), received_date=date(2026, 10, 6))
        verdict = verdict_for(notice, POLICY, TODAY)
        assert verdict.outcome is Outcome.TOO_LATE

    def test_a_too_late_notice_has_no_deadline(self):
        notice = a_notice(effective_date=date(2026, 11, 5), received_date=date(2026, 10, 6))
        verdict = verdict_for(notice, POLICY, TODAY)
        assert verdict.decision_deadline is None

    def test_too_late_beats_the_price(self):
        """A notice whose date has passed is too late whatever the price,
        because the question has been overtaken.
        """
        notice = a_notice(effective_date=date(2026, 11, 5), received_date=date(2026, 10, 6))
        verdict = verdict_for(notice, POLICY, TODAY)
        assert verdict.outcome is Outcome.TOO_LATE

    def test_the_reason_names_the_yardstick_that_decided_it(self):
        verdict = verdict_for(
            a_notice(lines=(a_line(requested_increase_pct=9.0, contract_cap_pct=3.0),)),
            POLICY,
            TODAY,
        )
        assert "the contract" in verdict.reason

    def test_the_reason_names_the_market_when_the_market_decided_it(self):
        verdict = verdict_for(
            a_notice(lines=(a_line(requested_increase_pct=9.0, contract_cap_pct=4.0,
                                   benchmark_increase_pct=2.5),)),
            POLICY,
            TODAY,
        )
        assert "the market" in verdict.reason


class TestTheLines:
    def test_the_lines_are_ranked_by_the_money_at_stake(self):
        """A line where a small percentage is a large amount outranks a
        line where a large percentage is a small amount.

        Both lines are above the cap, so both have money at stake. The
        big line has the smaller percentage and the larger amount, and
        it has to come first.
        """
        notice = a_notice(
            lines=(
                a_line(line_name="big low", current_price=500_000.0, requested_increase_pct=4.0),
                a_line(line_name="small high", current_price=500.0, requested_increase_pct=40.0),
            )
        )
        verdict = verdict_for(notice, POLICY, TODAY)
        assert [v.line.line_name for v in verdict.lines] == ["big low", "small high"]

    def test_a_line_below_the_cap_is_worth_nothing_against_the_bargain(self):
        """A line the supplier is already within the cap on has no
        argument behind it, however big it is.
        """
        notice = a_notice(
            lines=(
                a_line(line_name="big low", current_price=500_000.0, requested_increase_pct=1.0),
                a_line(line_name="small high", current_price=500.0, requested_increase_pct=40.0),
            )
        )
        verdict = verdict_for(notice, POLICY, TODAY)
        assert [v.line.line_name for v in verdict.lines] == ["small high", "big low"]

    def test_the_money_at_stake_is_the_gap_over_the_yardstick(self):
        verdict = verdict_for_line(
            a_line(current_price=10_000.0, requested_increase_pct=9.0, contract_cap_pct=3.0)
        )
        assert verdict.money_at_stake == pytest.approx(600.0)

    def test_a_line_with_no_yardstick_is_worth_nothing_on_the_price(self):
        verdict = verdict_for_line(
            a_line(contract_cap_pct=None, benchmark_increase_pct=None)
        )
        assert verdict.money_at_stake == 0.0


class TestTheNoticeTotals:
    def test_the_enforceable_gap_is_the_money_above_the_caps(self):
        notice = a_notice(
            lines=(
                a_line(current_price=10_000.0, requested_increase_pct=9.0, contract_cap_pct=3.0),
                a_line(current_price=20_000.0, requested_increase_pct=6.0, contract_cap_pct=3.0),
            )
        )
        verdict = verdict_for(notice, POLICY, TODAY)
        assert verdict.enforceable_excess == pytest.approx(1_200.0)

    def test_the_arguable_gap_is_the_money_above_the_benchmarks(self):
        notice = a_notice(
            lines=(
                a_line(current_price=42_000.0, requested_increase_pct=6.0,
                       contract_cap_pct=4.0, benchmark_increase_pct=2.5),
            )
        )
        verdict = verdict_for(notice, POLICY, TODAY)
        assert verdict.arguable_excess == pytest.approx(1_470.0)

    def test_the_disputed_gap_is_the_money_the_negotiation_is_about(self):
        notice = a_notice(
            lines=(
                a_line(current_price=42_000.0, requested_increase_pct=6.0,
                       contract_cap_pct=4.0, benchmark_increase_pct=2.5),
            )
        )
        verdict = verdict_for(notice, POLICY, TODAY)
        assert verdict.disputed_excess == pytest.approx(1_470.0)

    def test_a_notice_with_no_cap_has_no_enforceable_gap(self):
        notice = a_notice(
            lines=(a_line(contract_cap_pct=None, benchmark_increase_pct=4.0),)
        )
        verdict = verdict_for(notice, POLICY, TODAY)
        assert verdict.enforceable_excess is None

    def test_a_notice_with_no_benchmark_has_no_arguable_gap(self):
        notice = a_notice(lines=(a_line(benchmark_increase_pct=None),))
        verdict = verdict_for(notice, POLICY, TODAY)
        assert verdict.arguable_excess is None

    def test_the_increase_is_the_total_of_the_lines(self):
        notice = a_notice(
            lines=(
                a_line(current_price=10_000.0, requested_increase_pct=9.0),
                a_line(current_price=20_000.0, requested_increase_pct=6.0),
            )
        )
        verdict = verdict_for(notice, POLICY, TODAY)
        assert verdict.increase_amount == pytest.approx(2_100.0)

    def test_the_verdict_carries_the_basket_overspend(self):
        """The overspend is one number for the notice, not one per line.
        """
        notice = a_notice(
            lines=(
                a_line(current_price=1_000.0, requested_increase_pct=10.0),
                a_line(current_price=2_000.0, requested_increase_pct=10.0),
            ),
            budgeted_spend=3_000.0,
        )
        verdict = verdict_for(notice, POLICY, TODAY)
        assert verdict.overspend_vs_budget == pytest.approx(300.0)


class TestTheBook:
    def test_the_book_holds_every_notice(self):
        book = plan([a_notice(), a_notice(supplier_name="Other")], POLICY, TODAY)
        assert len(book.verdicts) == 2

    def test_the_book_ranks_the_most_arguable_first(self):
        small = a_notice(
            supplier_name="Small",
            lines=(a_line(current_price=1_000.0, requested_increase_pct=9.0),),
        )
        big = a_notice(
            supplier_name="Big",
            lines=(a_line(current_price=100_000.0, requested_increase_pct=9.0),),
        )
        book = plan([small, big], POLICY, TODAY)
        assert book.verdicts[0].notice.supplier_name == "Big"

    def test_a_short_notice_is_ranked_above_a_merely_expensive_one(self):
        """The notice argument is the stronger one.
        """
        short = a_notice(
            supplier_name="Short",
            lines=(a_line(current_price=10_000.0, requested_increase_pct=9.0),),
            notice_days=30,
        )
        expensive = a_notice(
            supplier_name="Expensive",
            lines=(a_line(current_price=100_000.0, requested_increase_pct=9.0),),
            notice_days=120,
        )
        book = plan([expensive, short], POLICY, TODAY)
        assert book.verdicts[0].notice.supplier_name == "Short"

    def test_only_the_notices_worth_raising_are_on_the_list(self):
        good = a_notice(
            supplier_name="Good",
            lines=(a_line(requested_increase_pct=2.0, contract_cap_pct=3.0),),
        )
        bad = a_notice(
            supplier_name="Bad",
            lines=(a_line(requested_increase_pct=9.0, contract_cap_pct=3.0),),
        )
        book = plan([good, bad], POLICY, TODAY)
        assert [v.notice.supplier_name for v in book.worth_raising] == ["Bad"]

    def test_a_notice_with_no_yardstick_is_not_on_the_list(self):
        unclear = a_notice(
            supplier_name="Unclear",
            lines=(a_line(contract_cap_pct=None, benchmark_increase_pct=None),),
        )
        book = plan([unclear], POLICY, TODAY)
        assert book.worth_raising == ()

    def test_the_book_totals_the_increases(self):
        book = plan(
            [
                a_notice(lines=(a_line(current_price=10_000.0, requested_increase_pct=9.0),)),
                a_notice(supplier_name="Other",
                         lines=(a_line(current_price=20_000.0, requested_increase_pct=6.0),)),
            ],
            POLICY,
            TODAY,
        )
        assert book.total_increase == pytest.approx(2_100.0)

    def test_the_book_totals_the_enforceable_gap(self):
        book = plan(
            [
                a_notice(lines=(a_line(current_price=10_000.0, requested_increase_pct=9.0),)),
            ],
            POLICY,
            TODAY,
        )
        assert book.total_enforceable_excess == pytest.approx(600.0)

    def test_the_book_totals_the_overspend(self):
        book = plan(
            [a_notice(budgeted_spend=10_000.0)],
            POLICY,
            TODAY,
        )
        assert book.total_overspend == pytest.approx(900.0)

    def test_the_book_counts_the_verdicts(self):
        book = plan(
            [
                a_notice(supplier_name="A",
                         lines=(a_line(requested_increase_pct=9.0, contract_cap_pct=3.0),)),
                a_notice(supplier_name="B",
                         lines=(a_line(requested_increase_pct=2.0, contract_cap_pct=3.0),)),
            ],
            POLICY,
            TODAY,
        )
        assert book.counts[Outcome.PUSH] == 1
        assert book.counts[Outcome.ACCEPT] == 1
        assert book.counts[Outcome.CHALLENGE] == 0
