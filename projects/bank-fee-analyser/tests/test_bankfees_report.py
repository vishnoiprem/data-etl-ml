"""The reports: what the merchant actually reads.

A report that leaves trailing whitespace, misaligns its columns or
contradicts itself is not a report, it is a thing to be tidied up
before it can be sent. These tests check the shape, and that the
report does not say two different things at once.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from bankfees import (
    AccountTerms,
    Fee,
    FeeBasis,
    StatementTransaction,
    TransactionKind,
    analyse,
    cost_on_other_terms,
    render_alternatives,
    render_balance,
    render_fees,
    render_summary,
    saving_from,
)

START = date(2026, 9, 1)
END = date(2026, 11, 30)

TERMS = AccountTerms(
    account_name="Business Current",
    fees=(
        Fee(name="account maintenance", basis=FeeBasis.MONTHLY, amount=45.0),
        Fee(name="per transaction", basis=FeeBasis.PER_TRANSACTION, amount=0.20),
        Fee(name="card turnover", basis=FeeBasis.PERCENTAGE, rate=0.008, cap=350.0),
    ),
    interest_rate=0.005,
    interest_free_allowance=5_000.0,
    tier_interest_rate=0.02,
    tier_interest_threshold=50_000.0,
    minimum_balance=2_500.0,
    below_minimum_fee=12.0,
)

ALTERNATIVE = AccountTerms(
    account_name="Business Premium",
    fees=(
        Fee(name="account maintenance", basis=FeeBasis.MONTHLY, amount=120.0),
        Fee(name="card turnover", basis=FeeBasis.PERCENTAGE, rate=0.006, cap=250.0),
    ),
    interest_rate=0.005,
    interest_free_allowance=10_000.0,
    tier_interest_rate=0.035,
    tier_interest_threshold=50_000.0,
    minimum_balance=10_000.0,
    below_minimum_fee=0.0,
)


def scenario():
    """A quarter with a break of the minimum balance in it."""
    transactions = []
    balance = 32_000.0
    for week in range(13):
        day = 1 + week * 7
        standing = 19_400.0 + 16_600.0 + 6_250.0 + 3_100.0
        bill = 66_000.0 if week == 7 else 0.0
        for offset, amount, kind in (
            (0, 42_000.0, TransactionKind.DEPOSIT),
            (1, -19_400.0, TransactionKind.PAYMENT),
            (2, -16_600.0, TransactionKind.PAYMENT),
            (3, -6_250.0, TransactionKind.PAYMENT),
            (4, -3_100.0, TransactionKind.TRANSFER),
            (5, 38_500.0, TransactionKind.DEPOSIT),
        ):
            if week == 7 and offset == 0:
                balance -= 64_600.0
                transactions.append(
                    StatementTransaction(
                        posted_on=START + timedelta(days=day + offset),
                        description="VAT PAYMENT",
                        amount=-64_600.0,
                        kind=TransactionKind.PAYMENT,
                        running_balance=round(balance, 2),
                    )
                )
                continue
            balance += amount
            transactions.append(
                StatementTransaction(
                    posted_on=START + timedelta(days=day + offset),
                    description="MOVEMENT",
                    amount=amount,
                    kind=kind,
                    running_balance=round(balance, 2),
                )
            )
        if week == 7:
            balance -= 1_400.0
            transactions.append(
                StatementTransaction(
                    posted_on=START + timedelta(days=day + 1),
                    description="VAT PAYMENT",
                    amount=-1_400.0,
                    kind=TransactionKind.PAYMENT,
                    running_balance=round(balance, 2),
                )
            )
            balance += 1_400.0
        balance -= 80_500.0 - standing - bill
        transactions.append(
            StatementTransaction(
                posted_on=START + timedelta(days=day + 6),
                description="SUPPLIER PAYMENT",
                amount=-(80_500.0 - standing - bill),
                kind=TransactionKind.PAYMENT,
                running_balance=round(balance, 2),
            )
        )

    return analyse(transactions, TERMS, opening_balance=32_000.0,
                   period_start=START, period_end=END)


class TestSummary:
    def test_it_names_the_account_and_the_period(self):
        text = render_summary(scenario())
        assert "Business Current" in text
        assert "01 Sep 2026" in text
        assert "30 Nov 2026" in text

    def test_it_reports_the_cost(self):
        text = render_summary(scenario())
        assert "NET COST OVER THE PERIOD" in text
        assert "NET COST PER YEAR" in text

    def test_it_reports_the_balances(self):
        text = render_summary(scenario())
        assert "Average balance" in text
        assert "Lowest balance" in text
        assert "Closing balance" in text

    def test_it_says_what_the_account_cost(self):
        text = render_summary(scenario())
        assert "THE VERDICT" in text
        assert "a year, net of interest" in text

    def test_it_names_the_tier(self):
        assert "Tier" in render_summary(scenario())


class TestFeesReport:
    def test_it_lists_every_fee(self):
        text = render_fees(scenario())
        assert "account maintenance" in text
        assert "per transaction" in text
        assert "card turnover" in text

    def test_it_totals_the_fees(self):
        result = scenario()
        text = render_fees(result)
        assert "TOTAL" in text

    def test_it_says_what_the_account_would_have_earned_without_the_fees(self):
        text = render_fees(scenario())
        assert "WITHOUT THE FEES" in text

    def test_it_says_whether_the_account_costs_money(self):
        text = render_fees(scenario())
        assert "costing money" in text or "paying for itself" in text

    def test_an_account_with_no_fees_says_so(self):
        result = analyse([], AccountTerms(account_name="Free"), period_start=START, period_end=END)
        assert "No fees were charged." in render_fees(result)


class TestAlternativesReport:
    def test_it_compares_the_two_accounts(self):
        result = scenario()
        alternative = cost_on_other_terms(
            result.transactions, ALTERNATIVE, opening_balance=32_000.0,
            period_start=START, period_end=END,
        )
        text = render_alternatives(result, alternative, saving_from(result, alternative))
        assert "Business Current" in text
        assert "Business Premium" in text

    def test_it_says_which_one_is_better(self):
        result = scenario()
        alternative = cost_on_other_terms(
            result.transactions, ALTERNATIVE, opening_balance=32_000.0,
            period_start=START, period_end=END,
        )
        text = render_alternatives(result, alternative, saving_from(result, alternative))
        assert "would save" in text or "would cost" in text or "costs the same" in text

    def test_it_does_not_say_saving_and_costing_at_the_same_time(self):
        """The report had said the account was already paying for itself
        while the same report said it was costing money."""
        result = scenario()
        alternative = cost_on_other_terms(
            result.transactions, ALTERNATIVE, opening_balance=32_000.0,
            period_start=START, period_end=END,
        )
        text = render_alternatives(result, alternative, saving_from(result, alternative))
        assert not ("would save" in text and "would cost" in text)


class TestTheColumnsCarryTheNumbers:
    """A report that shows a figure has to show *the* figure.

    Asserting that the word "INTEREST" is on the page is not enough:
    the column could be blank and the test would still pass. These
    tests read the columns out of the rendered rows, so a column that
    loses its number fails.
    """

    def _fee_rows(self, text: str) -> dict[str, list[str]]:
        """The fee table's rows, split at the fixed column positions.

        The fee names have spaces in them, so the columns cannot be
        split on whitespace. The report pads the name to a fixed
        width and right-aligns the numbers after it, and the columns
        are read off those positions.
        """
        rows = {}
        for line in text.splitlines():
            if not line.startswith("  ") or line.startswith("   "):
                continue
            name = line[2:30].strip()
            if not name or name == "TOTAL":
                continue
            rows[name] = [
                line[30:46].strip(),
                line[46:56].strip(),
                line[56:].strip(),
            ]
        return rows

    def _account_rows(self, text: str) -> dict[str, list[str]]:
        """The alternatives table's rows, split at the fixed positions."""
        rows = {}
        for line in text.splitlines():
            if not line.startswith("  Business"):
                continue
            rows[line[2:26].strip()] = [
                line[26:40].strip(),
                line[40:54].strip(),
                line[54:].strip(),
            ]
        return rows

    def test_the_alternatives_table_shows_the_interest_of_each_account(self):
        result = scenario()
        alternative = cost_on_other_terms(
            result.transactions, ALTERNATIVE, opening_balance=32_000.0,
            period_start=START, period_end=END,
        )
        text = render_alternatives(result, alternative, saving_from(result, alternative))
        rows = self._account_rows(text)

        assert rows["Business Current"][1] == "22.07"
        assert rows["Business Premium"][1] == "15.91"

    def test_the_alternatives_table_shows_the_fees_of_each_account(self):
        result = scenario()
        alternative = cost_on_other_terms(
            result.transactions, ALTERNATIVE, opening_balance=32_000.0,
            period_start=START, period_end=END,
        )
        text = render_alternatives(result, alternative, saving_from(result, alternative))
        rows = self._account_rows(text)

        assert rows["Business Current"][0] == "632.80"
        assert rows["Business Premium"][0] == "610.00"

    def test_the_alternatives_table_shows_the_net_cost_a_year(self):
        result = scenario()
        alternative = cost_on_other_terms(
            result.transactions, ALTERNATIVE, opening_balance=32_000.0,
            period_start=START, period_end=END,
        )
        text = render_alternatives(result, alternative, saving_from(result, alternative))
        rows = self._account_rows(text)

        assert rows["Business Current"][2] == "2,476.84"
        assert rows["Business Premium"][2] == "2,409.38"

    def test_the_fee_table_shows_the_share_of_each_fee(self):
        result = scenario()
        text = render_fees(result)
        rows = self._fee_rows(text)

        assert rows["card turnover"][1] == "55.31%"
        assert rows["account maintenance"][1] == "21.33%"

    def test_the_fee_table_shows_the_amount_of_each_fee(self):
        result = scenario()
        text = render_fees(result)
        rows = self._fee_rows(text)

        assert rows["card turnover"][0] == "350.00"
        assert rows["account maintenance"][0] == "135.00"

    def test_the_summary_shows_the_net_cost_a_year(self):
        result = scenario()
        text = render_summary(result)
        line = next(
            line for line in text.splitlines() if "NET COST PER YEAR" in line
        )
        assert "2,476.84" in line


class TestBalanceReport:
    def test_it_says_the_balance_the_account_needs(self):
        text = render_balance(scenario())
        assert "THE BALANCE THE ACCOUNT NEEDS" in text
        assert "Balance needed" in text

    def test_it_says_whether_the_balance_is_enough(self):
        text = render_balance(scenario())
        assert "short of" in text or "above" in text

    def test_an_account_that_pays_no_interest_says_moving_the_money_does_not_help(self):
        result = analyse([], AccountTerms(), period_start=START, period_end=END)
        text = render_balance(result)
        assert "no balance" in text
        assert "Moving the money does not help." in text


class TestFormatting:
    def test_no_line_has_trailing_whitespace(self):
        """Trailing whitespace on a report is the thing a reviewer
        notices first and comments on."""
        result = scenario()
        alternative = cost_on_other_terms(
            result.transactions, ALTERNATIVE, opening_balance=32_000.0,
            period_start=START, period_end=END,
        )
        for text in (
            render_summary(result),
            render_fees(result),
            render_alternatives(result, alternative, saving_from(result, alternative)),
            render_balance(result),
        ):
            for line in text.splitlines():
                assert line == line.rstrip()

    def test_the_reports_end_with_a_newline(self):
        result = scenario()
        for text in (
            render_summary(result),
            render_fees(result),
            render_balance(result),
        ):
            assert text.endswith("\n")

    def test_money_is_written_with_separators_and_two_decimals(self):
        result = scenario()
        text = render_summary(result)
        # The figures the scenario actually produces, written with a
        # thousands separator and two decimals.
        assert f"{result.total_in:,.2f}" in text
        assert f"{result.fees_paid:,.2f}" in text
        assert f"{result.average_balance:,.2f}" in text


class TestTheFeeFreeFigure:
    """The "without the fees" section makes a counterfactual claim.

    "The interest alone would have earned X" is a claim about an
    account that paid no fees. That account would have held more
    money -- the fees come out of the account -- so it would have
    earned more interest. The figure has to be worked out rather
    than restated, and the report has to say which one it is showing.

    The test has to pin the **headline line**, not the figure
    somewhere in the text. The section names the fee-free interest
    twice -- once as the headline and once in the explanation of where
    it comes from -- so a test that asks "is this number in the
    report?" passes whichever of the two it caught. That is the way
    a test stops guarding anything.
    """

    def _headline(self, text: str) -> str:
        """The line that says what the account would have earned."""
        for line in text.splitlines():
            if "would have earned" in line:
                return line
        raise AssertionError("the report does not say what it would have earned")

    def test_the_headline_is_the_recomputed_figure(self):
        result = scenario()
        headline = self._headline(render_fees(result))
        assert f"{result.interest_without_fees:,.2f}" in headline

    def test_the_headline_is_not_the_interest_that_was_actually_paid(self):
        """The two figures are different numbers, and the headline must
        be the recomputed one."""
        result = scenario()
        assert result.interest_without_fees != pytest.approx(result.interest_earned)
        headline = self._headline(render_fees(result))
        assert f"{result.interest_earned:,.2f}" not in headline

    def test_it_says_where_the_figure_comes_from(self):
        """A reader who sees a counterfactual needs to know it is one."""
        result = scenario()
        text = render_fees(result)
        assert "With the fees left in" in text

    def test_it_does_not_claim_a_counterfactual_when_there_were_no_fees(self):
        """With no fees there was nothing to leave in, so there is
        nothing to say."""
        result = analyse([], AccountTerms(account_name="Free"), period_start=START,
                         period_end=END)
        text = render_fees(result)
        assert "With the fees left in" not in text
