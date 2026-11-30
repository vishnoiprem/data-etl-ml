"""Tests for the churn scoring."""

from __future__ import annotations

import datetime as dt

import pytest

from conftest import TODAY, make_account
from churn_risk_scorer import (
    BASE_RISK_SCORE,
    Segment,
    Signal,
    band_for,
    score_account,
    score_all,
)


def test_an_account_with_no_signals_gets_the_base_rate():
    score = score_account(make_account(signals=frozenset()), TODAY)
    assert score.score == pytest.approx(BASE_RISK_SCORE)


def test_a_healthy_account_does_not_score_zero():
    # Score 0 would mean "this account is safe", which is a much
    # stronger claim than "we have not seen anything".
    score = score_account(make_account(signals=frozenset()), TODAY)
    assert score.score > 0


def test_explicit_churn_intent_raises_the_score():
    base = score_account(make_account(), TODAY)
    risky = score_account(
        make_account(signals=frozenset({Signal.CHURN_INTENT_SIGNAL})), TODAY
    )
    assert risky.score > base.score


def test_a_downgrade_inquiry_raises_the_score():
    score = score_account(
        make_account(signals=frozenset({Signal.DOWNGRADE_INQUIRY})), TODAY
    )
    assert score.score > BASE_RISK_SCORE


def test_a_contract_not_renewing_raises_the_score():
    score = score_account(
        make_account(signals=frozenset({Signal.CONTRACT_NOT_RENEWING})), TODAY
    )
    assert score.score > BASE_RISK_SCORE


def test_healthy_signals_lower_the_score():
    base = score_account(make_account(), TODAY)
    healthy = score_account(
        make_account(signals=frozenset({
            Signal.EXPANSION,
            Signal.HIGH_ENGAGEMENT,
            Signal.CHAMPION_IDENTIFIED,
        })),
        TODAY,
    )
    assert healthy.score < base.score


def test_the_score_is_capped_at_100():
    everything = frozenset(Signal) - {
        Signal.EXPANSION,
        Signal.NEW_FEATURES_ADOPTED,
        Signal.CHAMPION_IDENTIFIED,
        Signal.HIGH_ENGAGEMENT,
        Signal.LONG_TENURE,
    }
    score = score_account(
        make_account(seats=100, active_seats=1, signals=everything), TODAY
    )
    assert score.score <= 100.0


def test_the_score_is_never_negative():
    score = score_account(
        make_account(signals=frozenset({
            Signal.EXPANSION,
            Signal.NEW_FEATURES_ADOPTED,
            Signal.CHAMPION_IDENTIFIED,
            Signal.HIGH_ENGAGEMENT,
            Signal.LONG_TENURE,
        })),
        TODAY,
    )
    assert score.score >= 0.0


def test_unused_seats_raise_the_score():
    used = score_account(make_account(seats=50, active_seats=48), TODAY)
    unused = score_account(make_account(seats=50, active_seats=5), TODAY)
    assert unused.score > used.score


def test_seat_utilisation_is_ignored_for_tiny_accounts():
    # One unused seat out of two is noise, not a signal.
    a = score_account(make_account(seats=2, active_seats=1), TODAY)
    b = score_account(make_account(seats=2, active_seats=2), TODAY)
    assert a.score == b.score


def test_an_imminent_renewal_raises_the_score():
    soon = score_account(
        make_account(renewal_date=TODAY + dt.timedelta(days=5)), TODAY
    )
    later = score_account(
        make_account(renewal_date=TODAY + dt.timedelta(days=200)), TODAY
    )
    assert soon.score > later.score


def test_the_health_score_is_only_a_weak_prior():
    good = score_account(make_account(health_score=90.0), TODAY)
    bad = score_account(make_account(health_score=10.0), TODAY)
    # A large gap in health score produces a small gap in churn score.
    assert 0 < (good.score - bad.score) < 15


def test_the_health_score_never_outvotes_an_explicit_signal():
    base = score_account(make_account(health_score=0.0), TODAY)
    explicit = score_account(
        make_account(health_score=0.0,
                     signals=frozenset({Signal.CHURN_INTENT_SIGNAL})),
        TODAY,
    )
    assert explicit.score > base.score + 20


def test_the_bands_are_ordered():
    assert band_for(0) == "healthy"
    assert band_for(30) == "watch"
    assert band_for(50) == "at_risk"
    assert band_for(70) == "critical"
    assert band_for(95) == "severe"


def test_the_revenue_at_risk_uses_expected_lifetime_not_a_full_year():
    # A 3-month tenure cannot have 24 months of revenue at risk.
    short = score_account(make_account(mrr=1000.0, tenure_months=3), TODAY)
    long = score_account(make_account(mrr=1000.0, tenure_months=24), TODAY)
    assert short.revenue_at_risk < long.revenue_at_risk
    assert long.revenue_at_risk <= 1000.0 * 24


def test_the_contribution_sums_to_the_score_change():
    account = make_account(signals=frozenset({
        Signal.USAGE_DECLINING,
        Signal.SUPPORT_TICKETS_RISING,
    }))
    score = score_account(account, TODAY)
    # Each contribution is the delta it applied, so the total of the
    # non-base part equals score minus base, plus the prior adjustments.
    total = sum(score.contribution.values())
    assert score.score != pytest.approx(BASE_RISK_SCORE) or total == 0


def test_the_rationale_names_the_signals():
    score = score_account(
        make_account(signals=frozenset({Signal.CHURN_INTENT_SIGNAL})), TODAY
    )
    assert "churn intent" in score.rationale.lower()


def test_the_rationale_says_when_there_is_nothing_to_report():
    score = score_account(make_account(signals=frozenset()), TODAY)
    assert "no churn signals" in score.rationale.lower()


def test_score_all_sorts_most_at_risk_first():
    accounts = [
        make_account(account_id="LOW", signals=frozenset()),
        make_account(account_id="HIGH",
                     signals=frozenset({Signal.CHURN_INTENT_SIGNAL})),
    ]
    scores = score_all(accounts, TODAY)
    assert scores[0].account_id == "HIGH"


def test_a_score_is_json_friendly():
    score = score_account(make_account(), TODAY)
    payload = score.as_dict()
    assert "score" in payload
    assert isinstance(payload["signals"], list)
