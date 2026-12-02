#!/usr/bin/env python3
"""
run_demo.py -- qualify a list of leads.

Run it:

    python scripts/run_demo.py
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from lead_qualifier import (  # noqa: E402
    CompanySize,
    Disqualifier,
    FitProfile,
    FitSignal,
    IntentSignal,
    Lead,
    render_detail,
    render_report,
    run,
)

PROFILE = FitProfile(
    target_industries=frozenset({"saas", "fintech", "ecommerce"}),
    adjacent_industries=frozenset({"healthcare", "logistics"}),
    min_size=CompanySize.SMB,
    preferred_stack=frozenset({"python", "snowflake", "dbt"}),
    competitor_stacks=frozenset({"snowflake"}),
    max_annual_revenue=50_000_000,
)

LEADS = [
    Lead(
        lead_id="L-001",
        company="Brightpay",
        contact_name="Dana Ortiz",
        email="dana@brightpay.example",
        title="Head of Data",
        industry="fintech",
        size=CompanySize.MID_MARKET,
        country="AU",
        fit_signals=frozenset(
            {
                FitSignal.TARGET_INDUSTRY,
                FitSignal.HAS_DATA_TEAM,
                FitSignal.USES_RELEVANT_STACK,
                FitSignal.GROWING,
                FitSignal.HAS_BUDGET_SIGNALS,
            }
        ),
        intent_signals=frozenset(
            {
                IntentSignal.REQUESTED_DEMO,
                IntentSignal.MENTIONED_DEADLINE,
                IntentSignal.MULTIPLE_CONTACTS,
            }
        ),
        annual_revenue=18_000_000,
        deal_size=96_000,
        created_on=dt.date(2026, 11, 2),
    ),
    Lead(
        lead_id="L-002",
        company="Kettle Foods",
        contact_name="Sam Oyelaran",
        email="sam@kettlefoods.example",
        title="Analytics Lead",
        industry="ecommerce",
        size=CompanySize.SMB,
        country="SG",
        fit_signals=frozenset({FitSignal.TARGET_INDUSTRY, FitSignal.HAS_DATA_TEAM}),
        intent_signals=frozenset({IntentSignal.VISITED_PRICING_PAGE}),
        annual_revenue=4_200_000,
        deal_size=24_000,
    ),
    Lead(
        lead_id="L-003",
        company="Northgate Insurance",
        contact_name="Priya Nair",
        email="priya@northgate.example",
        title="CTO",
        industry="insurance",
        size=CompanySize.ENTERPRISE,
        country="UK",
        fit_signals=frozenset({FitSignal.WRONG_INDUSTRY, FitSignal.NO_RELEVANT_STACK}),
        intent_signals=frozenset(
            {IntentSignal.REQUESTED_DEMO, IntentSignal.EVALUATING_ALTERNATIVES}
        ),
        annual_revenue=210_000_000,
        deal_size=180_000,
    ),
    Lead(
        lead_id="L-004",
        company="Lumen Health",
        contact_name="Rob Chen",
        email="rob@lumenhealth.example",
        title="Data Engineer",
        industry="healthcare",
        size=CompanySize.MID_MARKET,
        fit_signals=frozenset(
            {FitSignal.ADJACENT_INDUSTRY, FitSignal.USES_RELEVANT_STACK, FitSignal.HAS_DATA_TEAM}
        ),
        intent_signals=frozenset({IntentSignal.REQUESTED_PRICING, IntentSignal.MENTIONED_BUDGET}),
        annual_revenue=22_000_000,
        deal_size=48_000,
    ),
    Lead(
        lead_id="L-005",
        company="Tanaka Consulting",
        contact_name="Kenji Tanaka",
        email="kenji@tanakaconsult.example",
        title="Principal",
        industry="consulting",
        size=CompanySize.STARTUP,
        country="JP",
        fit_signals=frozenset({FitSignal.TOO_SMALL}),
        intent_signals=frozenset({IntentSignal.OPENED_EMAILS}),
        annual_revenue=180_000,
        deal_size=6_000,
    ),
    Lead(
        lead_id="L-006",
        company="Orbit Analytics",
        contact_name="Elena Petrova",
        email="elena@orbit.example",
        title="VP Data",
        industry="saas",
        size=CompanySize.MID_MARKET,
        country="NL",
        fit_signals=frozenset(
            {
                FitSignal.TARGET_INDUSTRY,
                FitSignal.HAS_DATA_TEAM,
                FitSignal.USES_RELEVANT_STACK,
                FitSignal.COMPETITOR_STACK,
                FitSignal.GROWING,
            }
        ),
        intent_signals=frozenset(
            {
                IntentSignal.USING_COMPETITOR,
                IntentSignal.EVALUATING_ALTERNATIVES,
                IntentSignal.MENTIONED_DEADLINE,
            }
        ),
        annual_revenue=31_000_000,
        deal_size=120_000,
    ),
    Lead(
        lead_id="L-007",
        company="Quiet Systems",
        contact_name="Ana Reyes",
        email="ana@quietsystems.example",
        title="Ops Manager",
        industry="logistics",
        size=CompanySize.SMB,
        country="PH",
        fit_signals=frozenset({FitSignal.ADJACENT_INDUSTRY, FitSignal.TOO_SMALL}),
        intent_signals=frozenset({IntentSignal.NOT_INTERESTED}),
        annual_revenue=900_000,
        deal_size=8_000,
        disqualifiers=frozenset({Disqualifier.DO_NOT_CONTACT}),
    ),
]


def main() -> int:
    result = run(LEADS, PROFILE)
    print(render_report(LEADS, result, PROFILE))
    print()
    print(render_detail(LEADS[5], result.by_lead()["L-006"], PROFILE))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
