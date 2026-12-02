"""Shared fixtures for the proposal generator tests."""

from __future__ import annotations

import datetime as dt
import pathlib
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from proposal_generator import Milestone, Proposal, RateCard, Task  # noqa: E402

START = dt.date(2026, 12, 1)


@pytest.fixture
def rate_card() -> RateCard:
    """A simple rate card."""
    return RateCard(
        cost_by_role={"engineering": 100.0, "delivery": 50.0},
        default_cost=80.0,
        overhead_multiplier=1.25,
    )


@pytest.fixture
def simple_milestone() -> Milestone:
    """One milestone with two tasks."""
    return Milestone(
        name="Build",
        description="Build the thing",
        share_of_payment=1.0,
        due_days=30,
        tasks=(
            Task(name="Design", description="Draw it", estimated_hours=10, role="engineering"),
            Task(name="Code", description="Write it", estimated_hours=20, role="engineering"),
        ),
    )


@pytest.fixture
def simple_proposal(simple_milestone: Milestone, rate_card: RateCard) -> Proposal:
    """A one-milestone proposal."""
    return Proposal(
        title="Test project",
        client="Test client",
        summary="A summary of the work.",
        milestones=(simple_milestone,),
        rate_card=rate_card,
        target_margin=0.45,
        start_date=START,
    )
