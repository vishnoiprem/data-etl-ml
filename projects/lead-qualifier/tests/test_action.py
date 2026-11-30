"""Tests for the action step."""

from __future__ import annotations

from lead_qualifier import (
    ACTION_CONTACT_NOW,
    ACTION_DROP,
    ACTION_LEAVE_ALONE,
    ACTION_NURTURE,
    build_actions,
    run,
)
from lead_qualifier.action import LeadAdvisor, summarise


def _action(result, lead_id):
    return next(a for a in result.actions if a.lead_id == lead_id)


def test_hot_lead_is_contacted_now(profile, hot_lead):
    result = run([hot_lead], profile)
    assert _action(result, hot_lead.lead_id).action == ACTION_CONTACT_NOW


def test_cold_lead_is_nurtured_not_contacted(profile, cold_lead):
    """A good fit with no intent is worth keeping warm, not calling."""
    result = run([cold_lead], profile)
    assert _action(result, cold_lead.lead_id).action == ACTION_NURTURE


def test_wrong_industry_lead_is_left_alone(profile, wrong_industry_lead):
    """Strong intent at a company that does not need the product is not
    a lead."""
    result = run([wrong_industry_lead], profile)
    assert _action(result, wrong_industry_lead.lead_id).action == ACTION_LEAVE_ALONE


def test_do_not_contact_lead_is_dropped(profile, do_not_contact_lead):
    result = run([do_not_contact_lead], profile)
    action = _action(result, do_not_contact_lead.lead_id)
    assert action.action == ACTION_DROP
    assert action.revenue == 0


def test_a_dropped_lead_gets_no_revenue_in_the_pipeline(profile, do_not_contact_lead):
    result = run([do_not_contact_lead], profile)
    assert result.total_pipeline == 0


def test_revenue_changes_the_priority_not_the_decision(profile):
    """A big deal moves up the queue; it does not get contacted on
    its own."""
    from lead_qualifier import CompanySize, FitSignal, IntentSignal, Lead

    small = Lead(
        lead_id="small",
        company="Small Co",
        size=CompanySize.SMB,
        fit_signals=frozenset({FitSignal.TARGET_INDUSTRY, FitSignal.HAS_DATA_TEAM}),
        intent_signals=frozenset({IntentSignal.REQUESTED_DEMO}),
        deal_size=1_000,
    )
    big = Lead(
        lead_id="big",
        company="Big Co",
        size=CompanySize.ENTERPRISE,
        fit_signals=frozenset({FitSignal.TARGET_INDUSTRY, FitSignal.HAS_DATA_TEAM}),
        intent_signals=frozenset({IntentSignal.REQUESTED_DEMO}),
        deal_size=500_000,
    )
    actions = build_actions([small, big], profile)
    assert actions[0].lead_id == "big"
    assert actions[0].action == actions[1].action


def test_actions_are_sorted_by_priority(profile, hot_lead, cold_lead):
    actions = build_actions([cold_lead, hot_lead], profile)
    assert actions[0].priority >= actions[-1].priority


def test_conflicts_are_reported_in_the_reason(profile):
    from lead_qualifier import CompanySize, FitSignal, IntentSignal, Lead

    lead = Lead(
        lead_id="L-000",
        company="Conflicted",
        size=CompanySize.MID_MARKET,
        fit_signals=frozenset({FitSignal.TARGET_INDUSTRY, FitSignal.HAS_DATA_TEAM}),
        intent_signals=frozenset(
            {IntentSignal.REQUESTED_DEMO, IntentSignal.USING_COMPETITOR}
        ),
    )
    actions = build_actions([lead], profile)
    assert "but:" in actions[0].reason


def test_pipeline_is_the_sum_of_actionable_deals(profile, hot_lead, cold_lead):
    result = run([hot_lead, cold_lead], profile)
    assert result.total_pipeline == hot_lead.deal_size


def test_weighted_pipeline_is_below_the_total(profile, hot_lead, cold_lead):
    """Reporting only the total is how forecasts end up wrong."""
    result = run([hot_lead, cold_lead], profile)
    assert result.weighted_pipeline < result.total_pipeline


def test_disqualified_counts_are_reported(profile, do_not_contact_lead):
    from lead_qualifier import Disqualifier

    result = run([do_not_contact_lead], profile)
    assert result.disqualified.get(Disqualifier.DO_NOT_CONTACT) == 1
