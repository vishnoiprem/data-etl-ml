#!/usr/bin/env python3
"""Four candidates for a million-dollar AI role, worked through."""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from hire_assessment import (  # noqa: E402
    Candidate,
    Evidence,
    EvidenceKind,
    JudgementCall,
    RoleProfile,
    assess,
    render_evidence,
    render_gaps,
    render_plan,
    render_reasons,
    render_role,
    render_summary,
)

ROLE = RoleProfile(
    title="VP of AI",
    budget_required=Decimal("10000000"),
    value_required=Decimal("5000000"),
    users_required=1000,
    team_required=10,
    shipped_required=2,
    months_live_required=6,
)


def candidate() -> Candidate:
    """A candidate, with the defaults the demo does not vary."""
    return Candidate(
        name="Priya Raghunathan",
        current_role="Head of Data Science",
        years_in_ai=8,
    )


def the_hire() -> Candidate:
    """Clears every bar with room to spare."""
    c = candidate()
    c.name = "Priya Raghunathan"
    c.current_role = "Head of AI, Meridian Bank"
    c.years_in_ai = 9
    c.evidence = [
        Evidence(
            title="credit decisioning engine",
            kind=EvidenceKind.BUILT,
            revenue_uplift=Decimal("38000000"),
            cost_removed=Decimal("9000000"),
            budget_owned=Decimal("42000000"),
            users=410000,
            shipped=True,
            months_live=34,
            team_size=28,
        ),
        Evidence(
            title="collections triage assistant",
            kind=EvidenceKind.OWNED,
            revenue_uplift=Decimal("14000000"),
            cost_removed=Decimal("6000000"),
            budget_owned=Decimal("12000000"),
            users=96000,
            shipped=True,
            months_live=19,
            team_size=11,
        ),
        Evidence(
            title="fraud graph scoring",
            kind=EvidenceKind.BUILT,
            revenue_uplift=Decimal("22000000"),
            cost_removed=Decimal("4000000"),
            budget_owned=Decimal("18000000"),
            users=310000,
            shipped=True,
            months_live=25,
            team_size=19,
        ),
    ]
    c.judgement_calls = [
        JudgementCall(
            decision="dropped the feature store in favour of plain SQL",
            outcome="the team shipped in six weeks instead of six months",
        ),
        JudgementCall(
            decision="went to the regulator before the model was ready",
            outcome="the launch was delayed, and the model was defensible",
            was_wrong=False,
            months_to_impact=14,
        ),
    ]
    c.owned_a_mistake = True
    c.has_fired = True
    return c


def the_near_miss() -> Candidate:
    """Clears five bars comfortably and misses the money badly.

    This is the shape the whole assessment exists for. A strong
    average, a good resume, and one gap that decides whether this is a
    million-dollar hire.
    """
    c = candidate()
    c.name = "Daniel Okonkwo"
    c.current_role="Principal ML Engineer"
    c.years_in_ai = 11
    c.evidence = [
        Evidence(
            title="demand forecasting stack",
            kind=EvidenceKind.BUILT,
            revenue_uplift=Decimal("21000000"),
            cost_removed=Decimal("3000000"),
            budget_owned=Decimal("1500000"),
            users=820000,
            shipped=True,
            months_live=41,
            team_size=14,
        ),
        Evidence(
            title="recommendation service",
            kind=EvidenceKind.BUILT,
            revenue_uplift=Decimal("9000000"),
            cost_removed=Decimal("1200000"),
            budget_owned=Decimal("900000"),
            users=1400000,
            shipped=True,
            months_live=28,
            team_size=9,
        ),
        Evidence(
            title="support triage model",
            kind=EvidenceKind.OWNED,
            revenue_uplift=Decimal("4000000"),
            cost_removed=Decimal("2000000"),
            budget_owned=Decimal("600000"),
            users=250000,
            shipped=True,
            months_live=22,
            team_size=7,
        ),
    ]
    c.judgement_calls = [
        JudgementCall(
            decision="shipped the forecasting model before the data was clean",
            outcome="it worked, and it taught them it usually does not",
            was_wrong=True,
            months_to_impact=3,
        ),
    ]
    c.owned_a_mistake = True
    c.has_fired = False
    return c


def the_bystander() -> Candidate:
    """Big numbers, but most of it is somebody else's work."""
    c = candidate()
    c.name = "Marcus Lindqvist"
    c.current_role="Director of Analytics"
    c.years_in_ai = 6
    c.evidence = [
        Evidence(
            title="the pricing platform",
            kind=EvidenceKind.USED,
            revenue_uplift=Decimal("60000000"),
            cost_removed=Decimal("8000000"),
            budget_owned=Decimal("0"),
            users=900000,
            shipped=True,
            months_live=30,
            team_size=0,
        ),
        Evidence(
            title="the data warehouse",
            kind=EvidenceKind.USED,
            revenue_uplift=Decimal("12000000"),
            cost_removed=Decimal("5000000"),
            budget_owned=Decimal("0"),
            users=400000,
            shipped=True,
            months_live=52,
            team_size=0,
        ),
        Evidence(
            title="the churn model",
            kind=EvidenceKind.OWNED,
            revenue_uplift=Decimal("2000000"),
            cost_removed=Decimal("400000"),
            budget_owned=Decimal("500000"),
            users=60000,
            shipped=True,
            months_live=9,
            team_size=4,
        ),
    ]
    c.judgement_calls = [
        JudgementCall(
            decision="promoted the churn model to a pricing experiment",
            outcome="the experiment lost money and was rolled back",
            was_wrong=True,
            months_to_impact=4,
        ),
    ]
    c.owned_a_mistake = True
    c.has_fired = True
    return c


def the_early_career() -> Candidate:
    """Shipped everything, but has not been trusted with money or people."""
    c = candidate()
    c.name = "Sofia Bergstrom"
    c.current_role="Senior Research Engineer"
    c.years_in_ai = 4
    c.evidence = [
        Evidence(
            title="document intelligence pipeline",
            kind=EvidenceKind.BUILT,
            revenue_uplift=Decimal("2400000"),
            cost_removed=Decimal("1800000"),
            budget_owned=Decimal("200000"),
            users=18000,
            shipped=True,
            months_live=14,
            team_size=5,
        ),
        Evidence(
            title="retrieval evaluation harness",
            kind=EvidenceKind.BUILT,
            revenue_uplift=Decimal("400000"),
            cost_removed=Decimal("900000"),
            budget_owned=Decimal("100000"),
            users=3000,
            shipped=True,
            months_live=11,
            team_size=3,
        ),
        Evidence(
            title="the RAG rewrite",
            kind=EvidenceKind.OWNED,
            revenue_uplift=Decimal("1500000"),
            cost_removed=Decimal("600000"),
            budget_owned=Decimal("300000"),
            users=9000,
            shipped=True,
            months_live=8,
            team_size=6,
        ),
    ]
    c.judgement_calls = [
        JudgementCall(
            decision="argued the team should not use a vector database",
            outcome="they used plain search and it was faster to build",
        ),
    ]
    c.owned_a_mistake = False
    c.has_fired = False
    return c


def main() -> None:
    print(render_role(ROLE))

    for c in (the_hire(), the_near_miss(), the_bystander(), the_early_career()):
        a = assess(c, ROLE)
        print(render_summary(a))
        print(render_evidence(c))
        print(render_gaps(a))
        print(render_plan(a))
        print(render_reasons(a))


if __name__ == "__main__":
    main()
