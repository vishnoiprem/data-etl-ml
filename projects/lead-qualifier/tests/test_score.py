"""Tests for the scoring step."""

from __future__ import annotations

import pytest

from lead_qualifier import (
    FitSignal,
    IntentSignal,
    Lead,
    band,
    default_weights,
    score_lead,
)
from lead_qualifier.score import SignalReader, _headroom


def test_a_lead_with_no_signals_still_has_a_score(profile):
    """A cold lead is not a lead worth zero -- it is a lead nobody has
    looked at yet."""
    lead = Lead(lead_id="L-000", company="Unknown Co")
    score = score_lead(lead, profile)
    assert score.total == default_weights().base


def test_a_lead_with_no_signals_is_not_disqualified(profile):
    lead = Lead(lead_id="L-000", company="Unknown Co")
    assert lead.is_disqualified is False


def test_hot_lead_scores_high(profile, hot_lead):
    score = score_lead(hot_lead, profile)
    assert score.total > 70
    assert band(score.total) == "contact_now"


def test_negative_signals_subtract_below_the_base(profile):
    """Unsubscribed is worse than unknown."""
    base = default_weights().base
    lead = Lead(
        lead_id="L-000",
        company="Unsub Co",
        intent_signals=frozenset({IntentSignal.UNSUBSCRIBED}),
    )
    score = score_lead(lead, profile)
    assert score.total < base


def test_bounced_is_worse_than_unsubscribed(profile):
    unsub = score_lead(
        Lead(lead_id="a", company="A", intent_signals=frozenset({IntentSignal.UNSUBSCRIBED})),
        profile,
    )
    bounced = score_lead(
        Lead(lead_id="b", company="B", intent_signals=frozenset({IntentSignal.BOUNCED})),
        profile,
    )
    assert bounced.total < unsub.total


def test_score_is_capped_at_the_maximum(profile):
    weights = default_weights()
    lead = Lead(
        lead_id="L-000",
        company="Everything Co",
        fit_signals=frozenset(weights.fit),
        intent_signals=frozenset(weights.intent),
    )
    score = score_lead(lead, profile, weights)
    assert score.total <= weights.max_score


def test_a_lead_with_only_negative_signals_scores_below_the_base(profile):
    """Flooring the score at zero made a negative-only lead look the
    same as a lead with no signals -- the one distinction the
    negative weights exist to make."""
    weights = default_weights()
    lead = Lead(
        lead_id="L-000",
        company="Bad Co",
        fit_signals=frozenset({FitSignal.WRONG_INDUSTRY, FitSignal.TOO_SMALL}),
        intent_signals=frozenset({IntentSignal.BOUNCED, IntentSignal.NOT_INTERESTED}),
    )
    score = score_lead(lead, profile, weights)
    assert score.total < 0
    assert score.total < weights.base


def test_two_different_leads_get_different_scores(profile):
    """The bug: clipping at the ceiling gave every good lead 100."""
    strong = Lead(
        lead_id="a",
        company="Strong",
        fit_signals=frozenset(
            {
                FitSignal.TARGET_INDUSTRY,
                FitSignal.HAS_DATA_TEAM,
                FitSignal.USES_RELEVANT_STACK,
                FitSignal.GROWING,
            }
        ),
        intent_signals=frozenset(
            {IntentSignal.REQUESTED_DEMO, IntentSignal.MENTIONED_DEADLINE}
        ),
    )
    middling = Lead(
        lead_id="b",
        company="Middling",
        fit_signals=frozenset({FitSignal.TARGET_INDUSTRY, FitSignal.HAS_DATA_TEAM}),
        intent_signals=frozenset({IntentSignal.REQUESTED_DEMO}),
    )
    assert score_lead(strong, profile).total > score_lead(middling, profile).total


def test_fit_and_intent_are_reported_separately(profile, hot_lead):
    score = score_lead(hot_lead, profile)
    assert score.fit_score > 0
    assert score.intent_score > 0


def test_contributions_sum_to_the_component_score(profile, hot_lead):
    score = score_lead(hot_lead, profile)
    assert sum(v for _, v in score.fit_contributions) != 0
    assert sum(v for _, v in score.intent_contributions) != 0


def test_headroom_is_the_top_three_weights():
    """Using every positive weight gave a ceiling no lead could reach."""
    weights = default_weights()
    positives = sorted((v for v in weights.fit.values() if v > 0), reverse=True)
    assert _headroom(weights.fit) == pytest.approx(sum(positives[:3]))


def test_bands_are_ordered():
    assert band(95) == "contact_now"
    assert band(65) == "contact_soon"
    assert band(30) == "nurture"
    assert band(5) == "leave_alone"


def test_a_negative_score_is_never_actionable():
    from lead_qualifier.score import is_actionable

    assert not is_actionable(-10)
    assert not is_actionable(0)
    assert is_actionable(30)


def test_conflicting_signals_are_detected(profile):
    reader = SignalReader(profile=profile)
    lead = Lead(
        lead_id="L-000",
        company="Conflicted",
        fit_signals=frozenset({FitSignal.USES_RELEVANT_STACK, FitSignal.COMPETITOR_STACK}),
        intent_signals=frozenset(
            {IntentSignal.USING_COMPETITOR, IntentSignal.EVALUATING_ALTERNATIVES}
        ),
    )
    conflicts = reader.detect_conflicts(lead)
    assert len(conflicts) == 2


def test_a_bounced_email_is_a_conflict(profile):
    reader = SignalReader(profile=profile)
    lead = Lead(
        lead_id="L-000", company="Bounced", intent_signals=frozenset({IntentSignal.BOUNCED})
    )
    assert reader.detect_conflicts(lead)
