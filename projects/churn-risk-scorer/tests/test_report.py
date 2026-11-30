"""Tests for the churn report rendering."""

from __future__ import annotations

from conftest import TODAY, make_account
from churn_risk_scorer import (
    Signal,
    build_portfolio,
    render_actions,
    render_full,
    render_reasons,
    render_scores,
    render_summary,
)


def _portfolio():
    return build_portfolio(
        [
            make_account(account_id="A", name="Acme Corp", mrr=40000.0,
                         signals=frozenset({Signal.CHURN_INTENT_SIGNAL})),
            make_account(account_id="B", name="Bore Ltd", mrr=200.0,
                         signals=frozenset({Signal.USAGE_DECLINING})),
            make_account(account_id="C", name="Cee Inc", mrr=5000.0,
                         signals=frozenset({Signal.EXPANSION})),
        ],
        today=TODAY,
    )


def test_the_summary_renders():
    text = render_summary(_portfolio())
    assert "CHURN RISK SUMMARY" in text
    assert "Total MRR" in text
    assert "Revenue at risk" in text


def test_the_summary_lists_the_bands():
    text = render_summary(_portfolio())
    assert "healthy" in text or "watch" in text


def test_the_scores_render_with_aligned_columns():
    text = render_scores(_portfolio())
    for line in text.splitlines():
        assert len(line) <= 78, line


def test_the_actions_render():
    text = render_actions(_portfolio())
    assert "WHO TO CONTACT" in text


def test_the_actions_explain_a_score_value_mismatch():
    # Acme has a higher score but Bore is lower value; the report
    # should explain the ranking rather than looking broken.
    portfolio = build_portfolio(
        [
            make_account(account_id="A", name="Small But Doomed", mrr=200.0,
                         signals=frozenset({Signal.CHURN_INTENT_SIGNAL})),
            make_account(account_id="B", name="Big And Drifting", mrr=40000.0,
                         signals=frozenset({Signal.USAGE_DECLINING})),
        ],
        today=TODAY,
    )
    text = render_actions(portfolio)
    assert "ranked by" in text.lower()


def test_the_reasons_render():
    text = render_reasons(_portfolio())
    assert "WHY THESE ACCOUNTS" in text
    assert "contributions:" in text


def test_the_full_report_contains_every_section():
    text = render_full(_portfolio())
    assert "CHURN RISK SUMMARY" in text
    assert "ACCOUNTS BY RISK" in text
    assert "WHO TO CONTACT" in text
    assert "WHY THESE ACCOUNTS" in text


def test_an_empty_portfolio_renders_without_crashing():
    p = build_portfolio([], today=TODAY)
    assert "CHURN RISK SUMMARY" in render_summary(p)
