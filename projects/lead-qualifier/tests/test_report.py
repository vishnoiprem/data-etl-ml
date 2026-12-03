"""Tests for the report."""

from __future__ import annotations

from lead_qualifier import render_detail, render_report, run


def test_report_shows_the_pipeline_numbers(profile, hot_lead, cold_lead):
    result = run([hot_lead, cold_lead], profile)
    text = render_report([hot_lead, cold_lead], result, profile)
    assert "Pipeline" in text
    assert "Expected" in text


def test_report_lists_every_lead(profile, hot_lead, cold_lead):
    result = run([hot_lead, cold_lead], profile)
    text = render_report([hot_lead, cold_lead], result, profile)
    assert "Brightpay" in text
    assert "Kettle Foods" in text


def test_report_shows_conflicting_signals(profile):
    from lead_qualifier import CompanySize, FitSignal, IntentSignal, Lead

    lead = Lead(
        lead_id="L-000",
        company="Conflicted",
        size=CompanySize.MID_MARKET,
        fit_signals=frozenset({FitSignal.USES_RELEVANT_STACK, FitSignal.COMPETITOR_STACK}),
        intent_signals=frozenset(
            {IntentSignal.USING_COMPETITOR, IntentSignal.EVALUATING_ALTERNATIVES}
        ),
    )
    result = run([lead], profile)
    text = render_report([lead], result, profile)
    assert "CONFLICTING SIGNALS" in text
    assert "Conflicted" in text


def test_report_shows_dropped_leads(profile, do_not_contact_lead):
    result = run([do_not_contact_lead], profile)
    text = render_report([do_not_contact_lead], result, profile)
    assert "DROPPED" in text


def test_detail_explains_every_signal(profile, hot_lead):
    result = run([hot_lead], profile)
    text = render_detail(hot_lead, result.by_lead()[hot_lead.lead_id], profile)
    assert "requested_demo" in text
    assert "target_industry" in text


def test_report_handles_an_empty_list(profile):
    result = run([], profile)
    text = render_report([], result, profile)
    assert "Leads        : 0" in text
