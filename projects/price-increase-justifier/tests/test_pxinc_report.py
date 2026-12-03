"""The report: what the reader sees."""

from __future__ import annotations

from datetime import date

from pxinc import Line, Notice, Outcome, Policy, plan, render_line, render_plan, render_report
from pxinc.model import LineVerdict
from pxinc.engine import verdict_for_line

TODAY = date(2026, 11, 1)

POLICY = Policy(
    decision_lead_days=30,
    contract_min_notice_days=90,
    material_amount=500.0,
)


def a_line(**overrides) -> Line:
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
    defaults = {
        "supplier_name": "Harlington Cloud",
        "lines": (a_line(),),
        "effective_date": date(2026, 12, 15),
        "notice_days": 120,
        "received_date": date(2026, 10, 16),
    }
    defaults.update(overrides)
    return Notice(**defaults)


class TestTheLine:
    def test_the_line_shows_what_it_costs_today(self):
        lines = render_line(verdict_for_line(a_line(current_price=10_000.0)))
        assert any("10,000.00" in line for line in lines)

    def test_the_line_shows_the_increase_asked_for(self):
        lines = render_line(verdict_for_line(a_line(requested_increase_pct=9.0)))
        assert any("9.0%" in line for line in lines)

    def test_the_line_shows_what_the_contract_allows(self):
        lines = render_line(verdict_for_line(a_line(contract_cap_pct=3.0)))
        assert any("the contract allows 3.0%" in line for line in lines)

    def test_the_line_shows_what_the_market_allows(self):
        lines = render_line(verdict_for_line(a_line(benchmark_increase_pct=3.5)))
        assert any("the market allows 3.5%" in line for line in lines)

    def test_a_line_with_no_yardstick_says_so(self):
        lines = render_line(
            verdict_for_line(a_line(contract_cap_pct=None, benchmark_increase_pct=None))
        )
        assert any("nothing to measure this against" in line for line in lines)

    def test_the_line_shows_the_money_above_the_yardstick(self):
        lines = render_line(verdict_for_line(a_line(current_price=10_000.0)))
        assert any("600.00" in line for line in lines)

    def test_the_line_shows_the_contract_gap_even_when_the_market_is_the_yardstick(self):
        """The contract's cap is a promise the supplier has broken
        whether or not the market is the lower yardstick.
        """
        lines = render_line(
            verdict_for_line(
                a_line(current_price=42_000.0, requested_increase_pct=6.0,
                       contract_cap_pct=4.0, benchmark_increase_pct=2.5)
            )
        )
        assert any("above the contract by 840.00" in line for line in lines)


class TestTheNotice:
    def _render(self, **overrides) -> str:
        notice = a_notice(**overrides)
        book = plan([notice], POLICY, TODAY)
        return render_report(book)

    def test_the_report_names_the_supplier(self):
        assert "Harlington Cloud" in self._render()

    def test_the_report_shows_the_verdict(self):
        assert "CHALLENGE" in self._render(notice_days=30)

    def test_the_report_shows_what_is_being_asked_for(self):
        assert "95,950.00" in self._render(
            lines=(
                a_line(line_name="hosting", current_price=87_000.0),
                a_line(line_name="licence", current_price=1_000.0, requested_increase_pct=12.0),
            ),
            budgeted_spend=88_000.0,
        )

    def test_the_report_shows_the_enforceable_gap(self):
        assert "above what the contract says 600.00" in self._render()

    def test_the_report_shows_the_arguable_gap(self):
        assert "above what the market says   550.00" in self._render()

    def test_the_report_shows_the_money_in_dispute(self):
        assert "in dispute" in self._render()

    def test_a_notice_with_no_yardstick_says_there_is_nothing_to_measure(self):
        text = self._render(
            lines=(a_line(contract_cap_pct=None, benchmark_increase_pct=None),)
        )
        assert "there is nothing to measure this against" in text

    def test_the_report_shows_the_deadline(self):
        assert "decide by 2026-11-15" in self._render()

    def test_the_report_shows_when_the_money_starts(self):
        assert "the money starts 2026-12-15" in self._render()

    def test_the_report_shows_the_overspend_against_the_budget(self):
        assert "over the budget" in self._render(budgeted_spend=10_000.0)

    def test_the_report_shows_the_short_notice(self):
        assert "the notice was 30 days; the contract asks for 90" in self._render(notice_days=30)

    def test_the_report_says_when_the_deadline_has_passed(self):
        """The WHEN block has to say the date has passed.

        The test looks at the WHEN block on its own, because the same
        words also turn up in the verdict's reason, and a test that
        passes on the broken code is not guarding anything.
        """
        text = self._render(effective_date=date(2026, 11, 5), received_date=date(2026, 10, 6))
        when = text.split("  WHEN")[1].split("  WHAT TO DO")[0]
        assert "the date for deciding has passed" in when

    def test_the_report_shows_the_lines(self):
        text = self._render(
            lines=(
                a_line(line_name="hosting", current_price=87_000.0),
                a_line(line_name="licence", current_price=1_000.0),
            )
        )
        assert "hosting" in text
        assert "licence" in text


class TestTheBook:
    def _render(self, notices) -> str:
        return render_plan(plan(notices, POLICY, TODAY))

    def test_the_book_counts_the_notices(self):
        text = self._render([a_notice(), a_notice(supplier_name="Other")])
        assert "2 notices from suppliers" in text

    def test_the_book_says_how_many_of_each_verdict(self):
        text = self._render(
            [
                a_notice(supplier_name="A", lines=(a_line(requested_increase_pct=2.0),)),
                a_notice(supplier_name="B", lines=(a_line(requested_increase_pct=9.0),)),
            ]
        )
        assert "1 accept" in text
        assert "1 push" in text

    def test_the_book_totals_the_increases(self):
        text = self._render(
            [
                a_notice(lines=(a_line(current_price=10_000.0),)),
                a_notice(supplier_name="Other",
                         lines=(a_line(current_price=20_000.0, requested_increase_pct=6.0),)),
            ]
        )
        assert "2,100.00 of increases in total" in text

    def test_the_book_totals_the_enforceable_gap(self):
        text = self._render([a_notice()])
        assert "600.00 of it is above what the contracts say" in text

    def test_the_book_lists_the_notices_worth_raising(self):
        text = self._render(
            [
                a_notice(supplier_name="Worth Raising",
                         lines=(a_line(requested_increase_pct=9.0),)),
                a_notice(supplier_name="Fine",
                         lines=(a_line(requested_increase_pct=2.0),)),
            ]
        )
        assert "WORTH RAISING" in text
        raising = text.split("WORTH RAISING")[1].split("EVERY NOTICE")[0]
        assert "Worth Raising" in raising
        assert "Fine" not in raising

    def test_the_book_says_when_there_is_nothing_to_raise(self):
        text = self._render(
            [a_notice(lines=(a_line(requested_increase_pct=2.0),))]
        )
        assert "nothing: every notice is either within the contract or unclear" in text

    def test_the_book_shows_how_long_each_notice_has_to_decide(self):
        text = self._render([a_notice()])
        assert "days to decide" in text

    def test_the_book_explains_the_verdicts(self):
        text = self._render([a_notice()])
        assert "WHAT THE VERDICTS MEAN" in text
        assert "no_reference" in text

    def test_an_empty_book_says_so(self):
        assert "no notices" in self._render([])


class TestTheMoney:
    def test_the_money_is_written_with_thousands_separators(self):
        from pxinc.report import money

        assert money(1234567.5) == "1,234,567.50"

    def test_the_percentage_is_written_to_one_place(self):
        from pxinc.report import percent

        assert percent(9.0) == "9.0%"
        assert percent(2.55) == "2.5%"
