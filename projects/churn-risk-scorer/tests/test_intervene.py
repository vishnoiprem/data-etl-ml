"""Tests for the intervention recommendations."""

from __future__ import annotations

import pytest

from conftest import TODAY, make_account
from churn_risk_scorer import (
    Segment,
    Signal,
    build_portfolio,
    recommend_actions,
)


def test_a_healthy_account_is_only_monitored():
    accounts = [make_account(
        signals=frozenset({
            Signal.EXPANSION,
            Signal.HIGH_ENGAGEMENT,
            Signal.LONG_TENURE,
        })
    )]
    actions = recommend_actions(accounts, today=TODAY)
    assert actions[0].intervention == "monitor"


def test_an_explicitly_leaving_account_gets_a_stronger_intervention():
    accounts = [make_account(
        mrr=40000.0,
        signals=frozenset({Signal.CHURN_INTENT_SIGNAL}),
    )]
    actions = recommend_actions(accounts, today=TODAY)
    assert actions[0].intervention == "executive_escalation"


def test_a_small_leaving_account_gets_a_cheaper_intervention():
    accounts = [make_account(
        mrr=180.0,
        signals=frozenset({Signal.CHURN_INTENT_SIGNAL}),
    )]
    actions = recommend_actions(accounts, today=TODAY)
    assert actions[0].intervention == "success_manager_call"


def test_a_tiny_leaving_account_is_not_given_an_executive_escalation():
    accounts = [make_account(
        mrr=45.0,
        signals=frozenset({Signal.CHURN_INTENT_SIGNAL}),
    )]
    actions = recommend_actions(accounts, today=TODAY)
    assert actions[0].intervention != "executive_escalation"


def test_the_actions_are_ranked_by_value_per_hour():
    accounts = [
        make_account(account_id="BIG", mrr=40000.0,
                     signals=frozenset({Signal.USAGE_DECLINING})),
        make_account(account_id="SMALL", mrr=200.0,
                     signals=frozenset({Signal.USAGE_DECLINING})),
    ]
    actions = recommend_actions(accounts, today=TODAY)
    assert actions[0].account_id == "BIG"


def test_monitor_actions_sort_last():
    accounts = [
        make_account(account_id="HEALTHY", mrr=100.0,
                     signals=frozenset({Signal.HIGH_ENGAGEMENT,
                                        Signal.EXPANSION})),
        make_account(account_id="RISKY", mrr=30000.0,
                     signals=frozenset({Signal.CHURN_INTENT_SIGNAL})),
    ]
    actions = recommend_actions(accounts, today=TODAY)
    assert actions[-1].account_id == "HEALTHY"


def test_a_save_offer_is_less_likely_to_work_on_a_low_risk_account():
    accounts = [
        make_account(account_id="LOW", mrr=25000.0,
                     signals=frozenset({Signal.USAGE_DECLINING})),
    ]
    actions = recommend_actions(accounts, today=TODAY)
    action = actions[0]
    # The urgency discount means the expected saving is below the
    # headline success rate applied to the whole amount at stake.
    assert action.expected_saving < action.revenue_at_risk * 0.55
    assert action.expected_saving < action.revenue_at_risk


def test_the_portfolio_totals_the_mrr():
    accounts = [
        make_account(account_id="A", mrr=1000.0),
        make_account(account_id="B", mrr=2000.0),
    ]
    p = build_portfolio(accounts, today=TODAY)
    assert p.total_mrr == pytest.approx(3000.0)


def test_the_portfolio_counts_the_mrr_at_risk():
    accounts = [
        make_account(account_id="SAFE", mrr=1000.0),
        make_account(account_id="RISKY", mrr=2000.0,
                     signals=frozenset({Signal.CHURN_INTENT_SIGNAL})),
    ]
    p = build_portfolio(accounts, today=TODAY)
    assert p.mrr_at_risk == pytest.approx(2000.0)


def test_the_concentration_is_high_when_a_few_accounts_dominate():
    accounts = [
        make_account(account_id="BIG", mrr=50000.0,
                     signals=frozenset({Signal.CHURN_INTENT_SIGNAL})),
    ] + [
        make_account(account_id=f"SMALL{i}", mrr=100.0,
                     signals=frozenset({Signal.USAGE_DECLINING}))
        for i in range(20)
    ]
    p = build_portfolio(accounts, today=TODAY)
    assert p.concentration > 0.5


def test_the_concentration_is_low_when_the_risk_is_spread():
    accounts = [
        make_account(account_id=f"A{i}", mrr=1000.0,
                     signals=frozenset({Signal.USAGE_DECLINING}))
        for i in range(20)
    ]
    p = build_portfolio(accounts, today=TODAY)
    assert p.concentration < 0.3


def test_an_action_is_json_friendly():
    accounts = [make_account(signals=frozenset({Signal.CHURN_INTENT_SIGNAL}))]
    payload = recommend_actions(accounts, today=TODAY)[0].as_dict()
    assert "intervention" in payload
    assert "expected_saving" in payload


def test_an_empty_portfolio_builds():
    p = build_portfolio([], today=TODAY)
    assert p.total_mrr == 0.0
    assert p.actions == []
