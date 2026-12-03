"""Tests for what the business sees.

The report has one job: show the decision, the evidence for it, and
the thing that matters most. These tests assert on what a reader
would actually look for, not on the whole page.
"""

from __future__ import annotations

from decimal import Decimal

from license_trueup import (
    Account,
    BillingBasis,
    Commitment,
    Policy,
    PriceBand,
    Usage,
    UsageSource,
    judge_account,
    judge_portfolio,
)
from license_trueup.report import (
    render_account,
    render_account_list,
    render_summary,
)

WIDE = Policy(
    true_up_kind="invoice",
    overage_multiplier=Decimal("1.5"),
    discount_multiplier=Decimal("1"),
    minimum_churn_worth=Decimal("500"),
    max_overage_share=Decimal("0.25"),
    dispute_threshold=Decimal("20000"),
    max_confidence=Decimal("0.90"),
)


def an_account(**kwargs) -> Account:
    """A per-seat account with a hundred seats on a twelve month term."""
    return Account(**{**{
        "account_id": "A-1",
        "name": "Test Co",
        "billing_basis": BillingBasis.PER_SEAT,
        "commitment": Commitment(
            seats=100,
            price_per_seat=Decimal("50"),
            term_months=12,
            term_value=Decimal("60000"),
            committed_from="2026-01-01",
            true_up_window_days=30,
            grace_seats=0,
        ),
        "churn_probability": Decimal("0"),
    }, **kwargs})


def a_usage(**kwargs) -> Usage:
    """An activity count of a hundred and ten seats."""
    return Usage(**{**{
        "period_end": "2026-12-31",
        "active_seats": 110,
        "peak_seats": 0,
        "source": UsageSource.ACTIVITY,
        "confidence": Decimal("0.95"),
    }, **kwargs})


def a_position(account=None, usage=None, policy=WIDE, as_of="2026-12-31"):
    """A judged position on the defaults."""
    return judge_account(
        account or an_account(),
        usage or a_usage(),
        policy,
        as_of,
    )


def reason_lines(text: str) -> list[str]:
    """The lines of a WHY block."""
    return [
        line.strip()[2:]
        for line in text.splitlines()
        if line.strip().startswith("- ")
    ]


class TestTheAccountPage:
    """What one account looks like."""

    def test_the_account_is_named(self):
        assert "Test Co" in render_account(a_position())

    def test_the_decision_is_shown(self):
        assert "DECISION: INVOICE" in render_account(a_position())

    def test_the_gross_overage_is_shown(self):
        assert "$750.00" in render_account(a_position())

    def test_the_net_value_is_shown(self):
        assert "$750.00" in render_account(a_position())

    def test_the_churn_discount_is_shown(self):
        account = an_account(churn_probability=Decimal("0.5"))
        text = render_account(a_position(account))
        assert "churn discount" in text

    def test_the_billable_seats_are_shown(self):
        assert "billable seats" in render_account(a_position())

    def test_the_count_source_is_shown(self):
        text = render_account(a_position(usage=a_usage(source=UsageSource.LOGIN)))
        assert "login" in text

    def test_the_peak_count_is_shown(self):
        text = render_account(a_position(usage=a_usage(peak_seats=104)))
        assert "peak concurrent" in text
        assert "104" in text

    def test_the_window_is_shown(self):
        text = render_account(a_position())
        assert "30 day(s) left" in text

    def test_the_reasons_are_shown(self):
        text = render_account(a_position())
        assert "WHY" in text
        assert len(reason_lines(text)) > 0

    def test_a_reason_shows_the_money_as_money(self):
        text = render_account(a_position())
        assert any("$" in line for line in reason_lines(text))

    def test_the_lines_are_shown_when_there_are_any(self):
        text = render_account(a_position())
        assert "LINES" in text
        assert "10 seats" in text

    def test_there_are_no_lines_when_there_is_no_overage(self):
        text = render_account(a_position(usage=a_usage(active_seats=80)))
        assert "LINES" not in text

    def test_the_decision_is_in_capital_letters(self):
        text = render_account(a_position(usage=a_usage(confidence=Decimal("0.5"))))
        assert "DECISION: VERIFY" in text

    def test_a_negative_amount_has_the_sign_inside_the_dollar(self):
        account = an_account(
            churn_probability=Decimal("1"),
            commitment=Commitment(
                seats=100, price_per_seat=Decimal("50"), term_value=Decimal("60000"),
            ),
        )
        text = render_account(a_position(account, usage=a_usage(active_seats=400)))
        assert "-$" in text
        assert "$-" not in text


class TestTheAccountList:
    """The book, one line per account."""

    def test_the_account_is_listed(self):
        portfolio = judge_portfolio(
            [an_account()], {"A-1": a_usage()}, WIDE
        )
        assert "Test Co" in render_account_list(portfolio.positions)

    def test_the_action_is_listed(self):
        portfolio = judge_portfolio(
            [an_account()], {"A-1": a_usage()}, WIDE
        )
        assert "invoice" in render_account_list(portfolio.positions)

    def test_the_payable_is_listed(self):
        """The payable column, not the overage column.

        The gross overage and the payable are both $750.00 on this
        account, so a test that looks for the figure anywhere in the
        table passes whichever column is broken.
        """
        portfolio = judge_portfolio(
            [an_account()], {"A-1": a_usage()}, WIDE
        )
        line = next(
            line for line in render_account_list(portfolio.positions).splitlines()
            if "Test Co" in line
        )
        columns = line.split()
        assert columns[-1] == "$750.00"
        assert columns[-2] == "$750.00"

    def test_the_payable_column_is_not_the_overage_column(self):
        """An account whose overage is not payable shows a zero in the
        payable column and the overage in the other one."""
        portfolio = judge_portfolio(
            [an_account()], {"A-1": a_usage(active_seats=101)}, WIDE
        )
        line = next(
            line for line in render_account_list(portfolio.positions).splitlines()
            if "Test Co" in line
        )
        columns = line.split()
        assert columns[-2] == "$75.00"
        assert columns[-1] == "$0.00"

    def test_a_long_name_is_truncated(self):
        portfolio = judge_portfolio(
            [an_account(name="A Very Long Company Name Indeed Limited")],
            {"A-1": a_usage()},
            WIDE,
        )
        text = render_account_list(portfolio.positions)
        assert "…" in text


class TestTheSummary:
    """The whole book."""

    def test_the_number_of_accounts_is_shown(self):
        portfolio = judge_portfolio([an_account()], {"A-1": a_usage()}, WIDE)
        assert "accounts" in render_summary(portfolio)

    def test_the_gross_overage_is_shown(self):
        portfolio = judge_portfolio([an_account()], {"A-1": a_usage()}, WIDE)
        assert "$750.00" in render_summary(portfolio)

    def test_the_absorbed_total_is_shown(self):
        portfolio = judge_portfolio(
            [an_account()], {"A-1": a_usage(active_seats=101)}, WIDE
        )
        text = render_summary(portfolio)
        assert "absorbed" in text
        assert "$75.00" in text

    def test_the_not_billable_total_is_shown(self):
        portfolio = judge_portfolio(
            [an_account()], {"A-1": a_usage()}, WIDE, as_of="2027-02-01"
        )
        text = render_summary(portfolio)
        assert "not billable" in text
        assert "$750.00" in text

    def test_the_warning_names_the_account(self):
        portfolio = judge_portfolio(
            [an_account(name="Bad Co")],
            {"A-1": a_usage(confidence=Decimal("0.5"))},
            WIDE,
        )
        text = render_summary(portfolio)
        assert "WARNING" in text
        assert "Bad Co" in text

    def test_nothing_needs_a_decision_when_nothing_does(self):
        portfolio = judge_portfolio([an_account()], {"A-1": a_usage()}, WIDE)
        text = render_summary(portfolio)
        assert "nothing needs a decision" in text

    def test_the_totals_add_up(self):
        portfolio = judge_portfolio(
            [an_account(account_id="A-1"), an_account(account_id="A-2")],
            {"A-1": a_usage(active_seats=110), "A-2": a_usage(active_seats=101)},
            WIDE,
        )
        text = render_summary(portfolio)
        assert "$825.00" in text

    def test_the_net_value_is_only_what_is_billed(self):
        portfolio = judge_portfolio(
            [an_account()], {"A-1": a_usage()}, WIDE, as_of="2027-02-01"
        )
        text = render_summary(portfolio)
        assert "net value" in text
        assert "$0.00" in text
