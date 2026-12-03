"""Shared fixtures for the lead qualifier tests."""

from __future__ import annotations

import datetime as dt

import pytest

from lead_qualifier import (
    CompanySize,
    Disqualifier,
    FitProfile,
    FitSignal,
    IntentSignal,
    Lead,
)


@pytest.fixture
def profile() -> FitProfile:
    """What a good customer looks like."""
    return FitProfile(
        target_industries=frozenset({"saas", "fintech"}),
        adjacent_industries=frozenset({"healthcare"}),
        min_size=CompanySize.SMB,
        preferred_stack=frozenset({"python", "dbt"}),
        competitor_stacks=frozenset({"snowflake"}),
        max_annual_revenue=50_000_000,
    )


@pytest.fixture
def hot_lead() -> Lead:
    """A lead that should be contacted today."""
    return Lead(
        lead_id="L-100",
        company="Brightpay",
        contact_name="Dana Ortiz",
        email="dana@brightpay.example",
        title="Head of Data",
        industry="fintech",
        size=CompanySize.MID_MARKET,
        fit_signals=frozenset(
            {
                FitSignal.TARGET_INDUSTRY,
                FitSignal.HAS_DATA_TEAM,
                FitSignal.USES_RELEVANT_STACK,
                FitSignal.GROWING,
            }
        ),
        intent_signals=frozenset({IntentSignal.REQUESTED_DEMO}),
        annual_revenue=18_000_000,
        deal_size=96_000,
        created_on=dt.date(2026, 11, 2),
    )


@pytest.fixture
def wrong_industry_lead() -> Lead:
    """Strong intent, wrong industry."""
    return Lead(
        lead_id="L-200",
        company="Northgate Insurance",
        contact_name="Priya Nair",
        industry="insurance",
        size=CompanySize.ENTERPRISE,
        fit_signals=frozenset({FitSignal.WRONG_INDUSTRY, FitSignal.NO_RELEVANT_STACK}),
        intent_signals=frozenset(
            {IntentSignal.REQUESTED_DEMO, IntentSignal.EVALUATING_ALTERNATIVES}
        ),
        deal_size=180_000,
    )


@pytest.fixture
def cold_lead() -> Lead:
    """A good fit with no buying intent."""
    return Lead(
        lead_id="L-300",
        company="Kettle Foods",
        contact_name="Sam Oyelaran",
        industry="saas",
        size=CompanySize.SMB,
        fit_signals=frozenset({FitSignal.TARGET_INDUSTRY, FitSignal.HAS_DATA_TEAM}),
        intent_signals=frozenset(),
        deal_size=24_000,
    )


@pytest.fixture
def do_not_contact_lead() -> Lead:
    """A lead who asked to be left alone."""
    return Lead(
        lead_id="L-400",
        company="Quiet Systems",
        contact_name="Ana Reyes",
        industry="healthcare",
        size=CompanySize.SMB,
        fit_signals=frozenset({FitSignal.ADJACENT_INDUSTRY}),
        intent_signals=frozenset({IntentSignal.NOT_INTERESTED}),
        deal_size=8_000,
        disqualifiers=frozenset({Disqualifier.DO_NOT_CONTACT}),
    )
