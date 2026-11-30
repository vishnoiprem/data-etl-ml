"""Tests for the proposal data model."""

from __future__ import annotations

import datetime as dt

import pytest

from conftest import START
from proposal_generator import Milestone, Proposal, RateCard, Task


def test_a_task_needs_positive_hours():
    with pytest.raises(ValueError, match="positive"):
        Task(name="X", description="d", estimated_hours=0)


def test_a_task_needs_a_name():
    with pytest.raises(ValueError, match="name"):
        Task(name="  ", description="d", estimated_hours=5)


def test_a_milestone_share_must_be_a_fraction():
    with pytest.raises(ValueError, match="share_of_payment"):
        Milestone(name="M", description="", share_of_payment=1.5, due_days=10)


def test_a_negative_due_day_is_rejected():
    with pytest.raises(ValueError, match="due_days"):
        Milestone(name="M", description="", share_of_payment=1.0, due_days=-1)


def test_a_proposal_needs_at_least_one_milestone(rate_card):
    with pytest.raises(ValueError, match="milestone"):
        Proposal(title="t", client="c", summary="s", milestones=(), rate_card=rate_card)


def test_a_margin_of_one_is_rejected(simple_milestone, rate_card):
    with pytest.raises(ValueError, match="target_margin"):
        Proposal(
            title="t", client="c", summary="s",
            milestones=(simple_milestone,), rate_card=rate_card, target_margin=1.0,
        )


def test_base_hours_sum_the_tasks(simple_proposal):
    assert simple_proposal.base_hours() == 30.0


def test_contingency_adds_the_configured_percentage(simple_proposal):
    assert simple_proposal.contingency_hours() == 30.0 * 0.15


def test_total_hours_include_contingency(simple_proposal):
    assert simple_proposal.total_hours() == pytest.approx(34.5)


def test_cost_includes_overhead(simple_proposal):
    # 30 hours x $100 = $3000, +15% contingency = $3450, x1.25 overhead
    assert simple_proposal.cost() == pytest.approx(4312.50)


def test_price_at_margin_inverts_the_margin(simple_proposal):
    price = simple_proposal.price_at_margin(0.5)
    assert price == pytest.approx(simple_proposal.cost() * 2)


def test_gross_profit_matches_price_minus_cost(simple_proposal):
    price = simple_proposal.price_at_margin()
    assert simple_proposal.gross_profit(price) == pytest.approx(price - simple_proposal.cost())


def test_the_effective_rate_is_lower_than_the_naive_rate(simple_proposal):
    assert simple_proposal.effective_hourly_rate() < simple_proposal.naive_hourly_rate()


def test_hours_are_grouped_by_role(simple_proposal):
    assert simple_proposal.hours_by_role() == {"engineering": 30.0}


def test_cost_is_grouped_by_role(simple_proposal):
    assert simple_proposal.cost_by_role() == {"engineering": 3000.0}


def test_the_payment_schedule_has_one_row_per_milestone(simple_proposal):
    schedule = simple_proposal.payment_schedule()
    assert len(schedule) == 1
    assert schedule[0]["amount"] == pytest.approx(simple_proposal.price_at_margin())


def test_the_payment_schedule_uses_the_milestone_dates(simple_proposal):
    schedule = simple_proposal.payment_schedule()
    assert schedule[0]["due_date"] == START + dt.timedelta(days=30)


def test_a_dependency_on_a_later_milestone_is_a_violation(rate_card):
    m1 = Milestone(
        name="A", description="", share_of_payment=0.5, due_days=10,
        tasks=(Task(name="Design", description="", estimated_hours=5,
                    depends_on=("Build",)),),
    )
    m2 = Milestone(
        name="B", description="", share_of_payment=0.5, due_days=20,
        tasks=(Task(name="Build", description="", estimated_hours=5),),
    )
    p = Proposal(title="t", client="c", summary="s", milestones=(m1, m2), rate_card=rate_card)
    violations = p.dependency_violations()
    assert len(violations) == 1
    assert "Design" in violations[0]


def test_a_dependency_on_an_unknown_task_is_a_violation(rate_card):
    m1 = Milestone(
        name="A", description="", share_of_payment=1.0, due_days=10,
        tasks=(Task(name="X", description="", estimated_hours=5, depends_on=("Ghost",)),),
    )
    p = Proposal(title="t", client="c", summary="s", milestones=(m1,), rate_card=rate_card)
    assert any("Ghost" in v for v in p.dependency_violations())


def test_a_dependency_within_one_milestone_is_fine(rate_card):
    m1 = Milestone(
        name="A", description="", share_of_payment=1.0, due_days=10,
        tasks=(
            Task(name="X", description="", estimated_hours=5, depends_on=("Y",)),
            Task(name="Y", description="", estimated_hours=5),
        ),
    )
    p = Proposal(title="t", client="c", summary="s", milestones=(m1,), rate_card=rate_card)
    assert p.dependency_violations() == []


def test_a_dependency_on_an_earlier_milestone_is_fine(rate_card):
    m1 = Milestone(
        name="A", description="", share_of_payment=0.5, due_days=10,
        tasks=(Task(name="Design", description="", estimated_hours=5),),
    )
    m2 = Milestone(
        name="B", description="", share_of_payment=0.5, due_days=20,
        tasks=(Task(name="Build", description="", estimated_hours=5, depends_on=("Design",)),),
    )
    p = Proposal(title="t", client="c", summary="s", milestones=(m1, m2), rate_card=rate_card)
    assert p.dependency_violations() == []


def test_an_unknown_role_falls_back_to_the_default_cost(rate_card):
    m1 = Milestone(
        name="A", description="", share_of_payment=1.0, due_days=10,
        tasks=(Task(name="X", description="", estimated_hours=10, role="wizard"),),
    )
    p = Proposal(title="t", client="c", summary="s", milestones=(m1,), rate_card=rate_card)
    assert p.cost_by_role() == {"wizard": 800.0}


def test_a_rate_card_rejects_a_negative_rate():
    with pytest.raises(ValueError, match="positive"):
        RateCard(cost_by_role={"a": -1.0})


def test_an_overhead_multiplier_below_one_is_rejected():
    with pytest.raises(ValueError, match="overhead_multiplier"):
        RateCard(cost_by_role={}, overhead_multiplier=0.5)
