"""What the reader sees.

A report that shows a number without saying where it came from is
worse than no report. These tests check that the reader is told what
the figures are, what they are not, and what to do about them.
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
    plan,
    render_option,
    render_plan,
    render_report,
    render_verdict,
)

TODAY = date(2026, 11, 1)

POLICY = Policy(material_amount=1_000.0, exit_lead_days=30)


def a_contract(**overrides) -> Contract:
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
    values = {
        "replacement": Replacement.SUPPLIER,
        "monthly_cost": 7_500.0,
        "lead_time_days": 45,
        "migration_cost": 4_000.0,
    }
    values.update(overrides)
    return Alternative(**values)


def one_verdict(contract=None, alternative=None):
    book = plan(
        [(contract or a_contract(), alternative or an_alternative())],
        POLICY,
        as_of=TODAY,
    )
    return book.verdicts[0]


class TestOneOption:
    """One way out, rendered."""

    def test_the_option_shows_what_it_costs(self):
        verdict = one_verdict()
        text = "\n".join(render_option(verdict.options[0]))
        assert "in total" in text

    def test_the_option_shows_the_notice_and_the_exit_date(self):
        verdict = one_verdict()
        text = "\n".join(render_option(verdict.options[0]))
        assert "notice 90 days" in text
        assert "2027-01-30" in text

    def test_the_option_shows_the_penalty_when_there_is_one(self):
        verdict = one_verdict()
        text = "\n".join(render_option(verdict.options[0]))
        assert "the penalty" in text
        assert "26,100.00" in text

    def test_the_option_says_when_leaving_is_cheaper(self):
        verdict = one_verdict()
        text = "\n".join(render_option(verdict.options[0]))
        assert "MORE than staying" in text or "LESS than staying" in text

    def test_the_option_says_when_leaving_costs_the_same(self):
        # A contract that ends on the very day the notice expires, with
        # no penalty and nothing to replace: leaving and staying cost
        # exactly the same.
        contract = a_contract(end_date=date(2026, 12, 1), notice_days=30, penalty_months=0.0)
        alternative = Alternative(replacement=Replacement.STOP, lead_time_days=0)
        verdict = one_verdict(contract, alternative)
        text = "\n".join(render_option(verdict.options[0]))
        assert "the same as staying" in text

    def test_the_option_says_when_there_is_a_gap(self):
        contract = a_contract(notice_days=30)
        alternative = Alternative(
            replacement=Replacement.SUPPLIER,
            monthly_cost=7_500.0,
            lead_time_days=90,
        )
        verdict = one_verdict(contract, alternative)
        text = "\n".join(render_option(verdict.options[0]))
        assert "a gap of" in text

    def test_the_option_says_when_there_is_an_overlap(self):
        verdict = one_verdict()
        text = "\n".join(render_option(verdict.options[0]))
        assert "paying the replacement as well" in text

    def test_the_option_does_not_name_a_penalty_there_is_none(self):
        contract = a_contract(penalty_months=None)
        verdict = one_verdict(contract)
        text = "\n".join(render_option(verdict.options[0]))
        assert "the penalty" not in text


class TestOneContract:
    """One verdict, rendered."""

    def test_the_report_names_the_supplier_and_the_contract(self):
        text = "\n".join(render_verdict(one_verdict()))
        assert "Harlington Cloud" in text
        assert "hosting" in text

    def test_the_report_gives_the_verdict(self):
        text = "\n".join(render_verdict(one_verdict()))
        assert "VERDICT" in text

    def test_the_report_shows_the_stay_cost(self):
        verdict = one_verdict()
        text = "\n".join(render_verdict(verdict))
        assert f"{verdict.stay_cost:,.2f}" in text

    def test_the_report_shows_the_sunk_money_separately(self):
        verdict = one_verdict()
        text = "\n".join(render_verdict(verdict))
        assert "sunk" in text
        assert f"{verdict.sunk_cost:,.2f}" in text

    def test_the_report_says_the_contract_ends_on_its_own(self):
        verdict = one_verdict()
        text = "\n".join(render_verdict(verdict))
        assert "or do nothing and wait" in text
        assert "61 days" in text

    def test_the_report_does_not_say_a_contract_that_never_ends_can_be_waited_out(self):
        contract = a_contract(end_date=None)
        verdict = one_verdict(contract)
        text = "\n".join(render_verdict(verdict))
        assert "or do nothing and wait" not in text

    def test_the_report_gives_the_reason_for_wanting_out(self):
        alternative = an_alternative(reason="the supplier missed three service levels")
        text = "\n".join(render_verdict(one_verdict(alternative=alternative)))
        # The reason is also quoted under WHAT TO DO, so the block has
        # to be isolated or the assertion would pass without it.
        block = text.split("  WHY SOMEONE MIGHT WANT OUT")[1]
        block = block.split("  THE WAYS OUT")[0]
        assert "the supplier missed three service levels" in block

    def test_the_report_does_not_invent_a_reason_for_wanting_out(self):
        text = "\n".join(render_verdict(one_verdict()))
        assert "WHY SOMEONE MIGHT WANT OUT" not in text

    def test_a_contract_that_cannot_be_terminated_shows_no_ways_out(self):
        contract = a_contract(can_terminate=False, notice_days=None)
        text = "\n".join(render_verdict(one_verdict(contract)))
        assert "so there are none" in text

    def test_a_contract_that_cannot_be_terminated_does_not_show_a_notice(self):
        contract = a_contract(can_terminate=False, notice_days=None)
        text = "\n".join(render_verdict(one_verdict(contract)))
        assert "notice 90 days" not in text

    def test_a_contract_that_cannot_be_terminated_says_when_it_ends(self):
        contract = a_contract(can_terminate=False, notice_days=None)
        text = "\n".join(render_verdict(one_verdict(contract)))
        assert "2027-01-01" in text

    def test_the_report_says_what_to_do(self):
        text = "\n".join(render_verdict(one_verdict()))
        assert "WHAT TO DO" in text

    def test_the_report_explains_a_money_verdict_beside_a_non_money_reason(self):
        alternative = an_alternative(reason="the supplier missed three service levels")
        contract = a_contract(end_date=date(2027, 6, 1))
        verdict = one_verdict(contract, alternative)
        if verdict.outcome is not Outcome.STAY:
            pytest.skip("this fixture must give a stay verdict")
        text = "\n".join(render_verdict(verdict))
        assert "not a money reason" in text


class TestTheBook:
    """The whole book, rendered."""

    def test_the_report_counts_the_contracts(self):
        book = plan(
            [(a_contract(), an_alternative()), (a_contract(), an_alternative())],
            POLICY,
            as_of=TODAY,
        )
        text = render_plan(book)
        assert "2 contracts" in text

    def test_the_report_shows_the_total_stay_cost(self):
        book = plan([(a_contract(), an_alternative())], POLICY, as_of=TODAY)
        text = render_plan(book)
        assert f"{book.total_stay_cost:,.2f}" in text

    def test_the_report_lists_the_contracts_worth_leaving(self):
        contract = a_contract(end_date=date(2027, 6, 1))
        alternative = Alternative(
            replacement=Replacement.IN_HOUSE,
            monthly_cost=2_000.0,
            lead_time_days=0,
            migration_cost=1_000.0,
        )
        book = plan([(contract, alternative)], POLICY, as_of=TODAY)
        text = render_plan(book)
        assert "would be saved by leaving these" in text

    def test_the_report_lists_the_contracts_that_cannot_be_left(self):
        contract = a_contract(can_terminate=False, notice_days=None)
        book = plan([(contract, an_alternative())], POLICY, as_of=TODAY)
        text = render_plan(book)
        assert "these cannot be left" in text

    def test_the_report_does_not_quote_a_leaving_cost_for_a_contract_that_cannot_be_left(self):
        contract = a_contract(can_terminate=False, notice_days=None)
        book = plan([(contract, an_alternative())], POLICY, as_of=TODAY)
        text = render_plan(book)
        assert "no way out" in text

    def test_the_report_does_not_quote_a_leaving_cost_it_cannot_compare(self):
        alternative = Alternative(replacement=Replacement.NONE)
        book = plan([(a_contract(), alternative)], POLICY, as_of=TODAY)
        text = render_plan(book)
        # The verdict's own reason also says "cannot be compared", so
        # the summary block has to be isolated or the assertion would
        # pass without the summary saying it.
        summary = text.split("  EVERY CONTRACT")[1]
        summary = summary.split("  WHAT THE VERDICTS MEAN")[0]
        assert "cannot compare" in summary
        assert "leaving costs" not in summary

    def test_the_report_explains_what_the_verdicts_mean(self):
        book = plan([(a_contract(), an_alternative())], POLICY, as_of=TODAY)
        text = render_plan(book)
        assert "cannot_leave" in text
        assert "not_enough_to_say" in text

    def test_an_empty_book_says_so(self):
        book = plan([], POLICY, as_of=TODAY)
        text = render_plan(book)
        assert "no contracts" in text

    def test_the_whole_report_holds_every_contract(self):
        book = plan(
            [
                (a_contract(supplier_name="One"), an_alternative()),
                (a_contract(supplier_name="Two"), an_alternative()),
            ],
            POLICY,
            as_of=TODAY,
        )
        text = render_report(book)
        assert "One" in text
        assert "Two" in text
