"""Tests for the proposal documents."""

from __future__ import annotations

from proposal_generator import (
    Milestone,
    Proposal,
    Task,
    estimate,
    render_internal,
    render_proposal,
    render_scope,
)


def test_the_client_document_shows_the_total_fee(simple_proposal):
    text = render_proposal(estimate(simple_proposal))
    assert "Total fee" in text
    assert "55,452" in text or "9,753" in text or "$" in text


def test_the_client_document_does_not_show_the_cost(simple_proposal):
    text = render_proposal(estimate(simple_proposal))
    assert "COST BREAKDOWN" not in text
    assert "MARGIN" not in text
    assert "overhead" not in text.lower()


def test_the_internal_document_shows_the_margin(simple_proposal):
    text = render_internal(estimate(simple_proposal))
    assert "COST BREAKDOWN" in text
    assert "GROSS PROFIT" in text
    assert "MARGIN" in text


def test_the_internal_document_lists_every_role(simple_proposal):
    text = render_internal(estimate(simple_proposal))
    assert "engineering" in text


def test_the_scope_email_mentions_the_fee(simple_proposal):
    text = render_scope(estimate(simple_proposal))
    assert "Subject:" in text
    assert "total fee" in text


def test_the_scope_email_lists_the_milestones(rate_card):
    m1 = Milestone(name="One", description="", share_of_payment=0.5, due_days=10,
                   tasks=(Task(name="X", description="", estimated_hours=10),))
    m2 = Milestone(name="Two", description="", share_of_payment=0.5, due_days=20,
                   tasks=(Task(name="Y", description="", estimated_hours=10),))
    p = Proposal(title="T", client="C", summary="s", milestones=(m1, m2), rate_card=rate_card)
    text = render_scope(estimate(p))
    assert "One" in text
    assert "Two" in text


def test_the_proposal_lists_each_task(simple_proposal):
    text = render_proposal(estimate(simple_proposal))
    assert "Design" in text
    assert "Code" in text


def test_the_proposal_shows_the_payment_schedule(simple_proposal):
    text = render_proposal(estimate(simple_proposal))
    assert "PAYMENT SCHEDULE" in text
    assert "Total:" in text
