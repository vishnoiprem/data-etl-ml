"""Tests for the intervention recommendations."""

from __future__ import annotations

import pytest

from conftest import TODAY, make_account
from churn_risk_scorer import (
    INTERVENTION_MIN_REVENUE,
    Signal,
    build_portfolio,
    recommend_actions,
)
from churn_risk_scorer.intervene import INTERVENTIONS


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
    """An explicit account below the call's floor gets the email.

    The old code gave it a one-hour success-manager call. The table
    says that call needs $5,000 of revenue at stake, and at $2,160 the
    email returns twice as much per hour of effort.
    """
    accounts = [make_account(
        mrr=180.0,
        signals=frozenset({Signal.CHURN_INTENT_SIGNAL}),
    )]
    actions = recommend_actions(accounts, today=TODAY)
    assert actions[0].revenue_at_risk < 5_000
    assert actions[0].intervention == "email_checkin"


def test_an_explicit_account_above_the_call_floor_gets_the_call():
    """The promotion still works when the money justifies it."""
    accounts = [make_account(
        mrr=600.0,
        tenure_months=12,
        signals=frozenset({Signal.CHURN_INTENT_SIGNAL}),
    )]
    actions = recommend_actions(accounts, today=TODAY)
    assert actions[0].revenue_at_risk >= 5_000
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


class TestTheRevenueTable:
    """The thresholds are in a table, and the table is what is used."""

    def test_the_table_covers_every_intervention(self):
        assert set(INTERVENTION_MIN_REVENUE) == set(INTERVENTIONS)

    def test_the_table_is_ordered_by_cost(self):
        """Each intervention needs more money than the one below it."""
        floors = [
            INTERVENTION_MIN_REVENUE[i]
            for i in INTERVENTIONS
        ]
        assert floors == sorted(floors)

    def test_a_change_to_the_table_changes_the_recommendation(self):
        """The table must be read, not decorative.

        This is the test that fails when the thresholds are hardcoded
        inline: the published table changes, and nothing happens.
        """
        account = make_account(
            account_id="A-1", mrr=300.0, tenure_months=12,
            signals=frozenset({Signal.USAGE_DECLINING}),
        )
        before = recommend_actions([account], today=TODAY)[0].intervention

        original = dict(INTERVENTION_MIN_REVENUE)
        try:
            INTERVENTION_MIN_REVENUE["success_manager_call"] = 100.0
            after = recommend_actions([account], today=TODAY)[0].intervention
        finally:
            INTERVENTION_MIN_REVENUE.update(original)

        assert before == "email_checkin"
        assert after == "success_manager_call"

    def test_an_explicit_account_is_promoted_one_step(self):
        """Explicit intent moves an account up exactly one tier."""
        account = make_account(
            account_id="A-1", mrr=600.0, tenure_months=12,
            signals=frozenset({Signal.CHURN_INTENT_SIGNAL}),
        )
        action = recommend_actions([account], today=TODAY)[0]
        # $7,200 at stake: the plain table gives an email, the explicit
        # signal promotes it to the call, which clears its own $5,000
        # floor.
        assert action.revenue_at_risk == pytest.approx(7_200.0)
        assert action.intervention == "success_manager_call"

    def test_an_explicit_account_is_not_promoted_past_its_revenue(self):
        """Stated intent does not buy an executive's time.

        An explicit account with $19,999 at stake must not get a save
        offer, because the save offer's floor is $20,000.
        """
        account = make_account(
            account_id="A-1", mrr=1_000.0, tenure_months=19,
            signals=frozenset({Signal.CHURN_INTENT_SIGNAL}),
        )
        action = recommend_actions([account], today=TODAY)[0]
        assert action.revenue_at_risk == pytest.approx(19_000.0)
        assert action.intervention != "save_offer"

    def test_an_explicit_account_is_never_left_on_monitor(self):
        """A customer who said they are leaving gets a touch."""
        account = make_account(
            account_id="A-1", mrr=45.0, tenure_months=3,
            signals=frozenset({Signal.CHURN_INTENT_SIGNAL}),
        )
        action = recommend_actions([account], today=TODAY)[0]
        assert action.intervention != "monitor"

    def test_an_explicit_account_with_nothing_at_stake_gets_the_cheapest_touch(self):
        """Not a monitor, but not a call either.

        $45 a month is worth an email. It is not worth an hour of a
        success manager, and the old code gave it one.
        """
        account = make_account(
            account_id="A-1", mrr=45.0, tenure_months=3,
            signals=frozenset({Signal.CHURN_INTENT_SIGNAL}),
        )
        action = recommend_actions([account], today=TODAY)[0]
        assert action.intervention == "email_checkin"

    def test_a_quiet_small_account_is_left_on_monitor(self):
        """The promotion needs the explicit signal."""
        account = make_account(
            account_id="A-1", mrr=45.0, tenure_months=3,
            signals=frozenset({Signal.LOGIN_FREQUENCY_DECLINING}),
        )
        action = recommend_actions([account], today=TODAY)[0]
        assert action.intervention == "monitor"


class TestTheRanking:
    """The list is ordered by what an intervention returns per hour."""

    def test_the_list_is_ranked_by_return_per_hour_not_by_raw_saving(self):
        """The effort an intervention costs is part of the key.

        The two accounts are chosen so the two orderings disagree.
        The $3,000 account saves more money in total, but it needs a
        two-hour save offer; the $1,500 account needs a one-hour call
        and returns more per hour. The list must put the call first.
        """
        accounts = [
            make_account(account_id="BIGGER", mrr=3_000.0,
                         signals=frozenset({Signal.USAGE_DECLINING})),
            make_account(account_id="SMALLER", mrr=1_500.0,
                         signals=frozenset({Signal.USAGE_DECLINING})),
        ]
        actions = recommend_actions(accounts, today=TODAY)
        by_id = {a.account_id: a for a in actions}
        bigger = by_id["BIGGER"]
        smaller = by_id["SMALLER"]

        # The fixtures must actually disagree, or the test proves nothing.
        assert bigger.expected_saving > smaller.expected_saving
        assert smaller.value_per_hour > bigger.value_per_hour
        assert actions[0].account_id == "SMALLER"

    def test_a_monitor_account_sorts_last_even_when_it_is_the_biggest(self):
        """Money alone must not pull a healthy account to the top.

        Both accounts return zero per hour -- a monitor saves nobody,
        and a $0 account has nothing to save -- so the tie is broken
        on revenue at risk. Without the monitor check, the healthy
        $600,000 account would lead the list, which is exactly the
        wrong answer: there is nothing to save it from.
        """
        accounts = [
            make_account(account_id="NOTHING_AT_STAKE", mrr=0.0,
                         signals=frozenset({Signal.CHURN_INTENT_SIGNAL})),
            make_account(account_id="HEALTHY", mrr=50_000.0,
                         signals=frozenset({Signal.HIGH_ENGAGEMENT,
                                            Signal.EXPANSION,
                                            Signal.LONG_TENURE})),
        ]
        actions = recommend_actions(accounts, today=TODAY)
        by_id = {a.account_id: a for a in actions}
        assert by_id["HEALTHY"].revenue_at_risk > by_id["NOTHING_AT_STAKE"].revenue_at_risk
        assert by_id["HEALTHY"].value_per_hour == by_id["NOTHING_AT_STAKE"].value_per_hour
        assert actions[-1].account_id == "HEALTHY"


class TestTheStatedChance:

    def test_the_stated_chance_is_the_chance_that_was_used(self):
        account = make_account(
            account_id="A-1", mrr=25_000.0, tenure_months=24,
            signals=frozenset({Signal.USAGE_DECLINING}),
        )
        action = recommend_actions([account], today=TODAY)[0]
        used = action.expected_saving / action.revenue_at_risk
        assert f"{used:.0%}" in action.rationale

    def test_a_discounted_intervention_does_not_quote_its_headline_rate(self):
        """The urgency discount has to show in the sentence.

        A save offer on a middling-risk account is worth much less
        than its headline 55%. The old rationale quoted 55% anyway,
        while the figure it printed came from 40%.
        """
        account = make_account(
            account_id="A-1", mrr=2_500.0, tenure_months=12,
            signals=frozenset({Signal.USAGE_DECLINING}),
        )
        action = recommend_actions([account], today=TODAY)[0]
        assert action.intervention == "save_offer"
        used = action.expected_saving / action.revenue_at_risk
        assert used < 0.55
        assert "55%" not in action.rationale
        assert f"{used:.0%}" in action.rationale

    def test_the_stated_chance_and_the_expected_saving_agree(self):
        """The two numbers in the sentence describe the same arithmetic."""
        account = make_account(
            account_id="A-1", mrr=2_500.0, tenure_months=12,
            signals=frozenset({Signal.USAGE_DECLINING}),
        )
        action = recommend_actions([account], today=TODAY)[0]
        rate = action.expected_saving / action.revenue_at_risk
        assert f"${action.expected_saving:,.0f} expected back" in action.rationale
        assert f"{rate:.0%}" in action.rationale
        # And the saving is the amount times the stated rate.
        assert action.expected_saving == pytest.approx(
            action.revenue_at_risk * rate
        )
