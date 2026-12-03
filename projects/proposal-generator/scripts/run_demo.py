#!/usr/bin/env python
"""
run_demo.py -- a realistic proposal, costed end to end.

Run it:

    ../../.venv/bin/python scripts/run_demo.py
"""

from __future__ import annotations

import datetime as dt
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from proposal_generator import (  # noqa: E402
    Milestone,
    Proposal,
    RateCard,
    Task,
    estimate,
    render_internal,
    render_proposal,
    render_scope,
)

START = dt.date(2026, 12, 1)


def sample_proposal() -> Proposal:
    """A data-platform build for a mid-sized retailer."""
    discovery = Milestone(
        name="Discovery and data audit",
        description=(
            "We review the existing systems, agree the data model, and "
            "confirm what is in scope before any build starts."
        ),
        share_of_payment=0.20,
        due_days=14,
        tasks=(
            Task(
                name="Stakeholder interviews",
                description="Two sessions with the ops and finance teams",
                estimated_hours=12,
                role="delivery",
            ),
            Task(
                name="Source system audit",
                description="Review the ERP and POS exports, document the gaps",
                estimated_hours=20,
                role="engineering",
            ),
            Task(
                name="Data model workshop",
                description="Agree the entities and the grain of every table",
                estimated_hours=16,
                role="engineering",
            ),
        ),
    )

    build = Milestone(
        name="Pipeline build",
        description=(
            "The ingestion and transformation layer, with tests and "
            "documentation, running against a copy of your data."
        ),
        share_of_payment=0.45,
        due_days=49,
        tasks=(
            Task(
                name="Ingestion layer",
                description="Scheduled extract and load for each source",
                estimated_hours=45,
                role="engineering",
            ),
            Task(
                name="Transformation models",
                description="Dbt models for the agreed data model",
                estimated_hours=38,
                role="engineering",
            ),
            Task(
                name="Data quality tests",
                description="Freshness, uniqueness and reconciliation tests",
                estimated_hours=16,
                role="engineering",
            ),
            Task(
                name="Dashboard",
                description="A dbt-based reporting layer for the finance team",
                estimated_hours=30,
                role="analytics",
                depends_on=("Transformation models",),
            ),
        ),
    )

    handover = Milestone(
        name="Handover and enablement",
        description=(
            "Two weeks of support while your team takes over, plus the "
            "documentation and runbook."
        ),
        share_of_payment=0.35,
        due_days=70,
        tasks=(
            Task(
                name="Runbook and documentation",
                description="Written runbook covering every pipeline and alert",
                estimated_hours=14,
                role="delivery",
            ),
            Task(
                name="Team training",
                description="Two half-day sessions with your analysts",
                estimated_hours=10,
                role="delivery",
            ),
            Task(
                name="Hypercare support",
                description="Two weeks of on-call support after go-live",
                estimated_hours=20,
                role="engineering",
            ),
        ),
    )

    return Proposal(
        title="Retail data platform build",
        client="Meridian Retail Group",
        summary=(
            "We will build a data platform that pulls your store, inventory "
            "and finance systems into one warehouse and turns them into "
            "reports your team can run without help.\n\n"
            "The work is fixed-price. You sign off each milestone before the "
            "next starts, and you own everything we build at every stage."
        ),
        milestones=(discovery, build, handover),
        rate_card=RateCard(
            cost_by_role={
                "engineering": 95.0,
                "analytics": 80.0,
                "delivery": 70.0,
            },
            default_cost=90.0,
            overhead_multiplier=1.35,
        ),
        target_margin=0.45,
        start_date=START,
        currency="$",
        contingency_pct=0.15,
        valid_until_days=30,
    )


def main() -> None:
    """Cost the proposal and print every view."""
    proposal = sample_proposal()
    est = estimate(proposal)

    print(render_internal(est))
    print()
    print("=" * 70)
    print("  CHECKS")
    print("=" * 70)
    if not est.findings:
        print("  No findings. This proposal is safe to send.")
    for f in est.findings:
        label = f.severity.upper()
        print(f"  [{label}] {f.title}")
        print()
        for para in f.detail.split(". "):
            if para.strip():
                print(f"      {para.strip().rstrip('.')}.")
        ev = ", ".join(f"{k}={v}" for k, v in f.evidence.items())
        print(f"      evidence: {ev}")
        print()

    print(render_proposal(est))
    print()
    print(render_scope(est))


if __name__ == "__main__":
    main()
