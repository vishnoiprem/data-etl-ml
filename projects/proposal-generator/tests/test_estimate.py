"""Tests for the proposal checks."""

from __future__ import annotations

import pytest

from proposal_generator import (
    Milestone,
    Proposal,
    RateCard,
    Task,
    estimate,
)


def _titles(est, severity=None):
    return [f.title for f in est.findings if severity is None or f.severity == severity]


def _proposal(milestones, rate_card, **kwargs):
    return Proposal(
        title="t",
        client="c",
        summary="s",
        milestones=tuple(milestones),
        rate_card=rate_card,
        **kwargs,
    )


def test_a_healthy_proposal_has_no_critical_findings(simple_proposal):
    assert _titles(estimate(simple_proposal), "critical") == []


def test_a_price_below_cost_is_critical(simple_proposal):
    est = estimate(simple_proposal, price=100.0)
    assert "This project loses money" in _titles(est, "critical")


def test_a_thin_margin_is_critical(simple_proposal):
    est = estimate(simple_proposal, price=simple_proposal.cost() * 1.05)
    assert any("margin is too thin" in t for t in _titles(est, "critical"))


def test_a_margin_below_target_is_a_warning(simple_proposal):
    est = estimate(simple_proposal, price=simple_proposal.cost() * 1.5)
    assert any("below your target" in t for t in _titles(est, "warning"))


def test_an_impossible_dependency_is_critical(rate_card):
    m1 = Milestone(
        name="A", description="", share_of_payment=0.5, due_days=10,
        tasks=(Task(name="Design", description="", estimated_hours=5,
                    depends_on=("Build",)),),
    )
    m2 = Milestone(
        name="B", description="", share_of_payment=0.5, due_days=20,
        tasks=(Task(name="Build", description="", estimated_hours=5),),
    )
    est = estimate(_proposal([m1, m2], rate_card))
    assert any("impossible dependency" in t for t in _titles(est, "critical"))


def test_shares_that_do_not_sum_to_one_are_critical(rate_card):
    m1 = Milestone(
        name="A", description="", share_of_payment=0.5, due_days=10,
        tasks=(Task(name="X", description="", estimated_hours=10),),
    )
    est = estimate(_proposal([m1], rate_card))
    assert any("do not add up" in t for t in _titles(est, "critical"))


def test_one_dominant_task_is_a_warning(rate_card):
    m1 = Milestone(
        name="A", description="", share_of_payment=1.0, due_days=10,
        tasks=(
            Task(name="Giant", description="", estimated_hours=90),
            Task(name="Tiny", description="", estimated_hours=10),
        ),
    )
    est = estimate(_proposal([m1], rate_card))
    assert any("most of the project" in t for t in _titles(est, "warning"))


def test_contingency_drag_is_reported(simple_proposal):
    est = estimate(simple_proposal)
    assert any("cutting your rate" in t for t in _titles(est, "info"))
    assert est.rate_drag > 0


def test_front_loaded_work_with_back_loaded_payment_shows_exposure(rate_card):
    m1 = Milestone(
        name="Heavy", description="", share_of_payment=0.1, due_days=30,
        tasks=(Task(name="H", description="", estimated_hours=100),),
    )
    m2 = Milestone(
        name="Light", description="", share_of_payment=0.9, due_days=60,
        tasks=(Task(name="L", description="", estimated_hours=10),),
    )
    est = estimate(_proposal([m1, m2], rate_card))
    assert est.peak_exposure > 0
    assert any("own pocket" in t for t in _titles(est, "warning"))


def test_matched_work_and_payment_shows_no_exposure(rate_card):
    m1 = Milestone(
        name="One", description="", share_of_payment=0.5, due_days=10,
        tasks=(Task(name="X", description="", estimated_hours=50),),
    )
    m2 = Milestone(
        name="Two", description="", share_of_payment=0.5, due_days=20,
        tasks=(Task(name="Y", description="", estimated_hours=50),),
    )
    est = estimate(_proposal([m1, m2], rate_card))
    assert est.peak_exposure == pytest.approx(0.0, abs=1e-6)


def test_findings_are_ordered_by_severity(simple_proposal):
    est = estimate(simple_proposal, price=10.0)
    order = {"critical": 0, "warning": 1, "info": 2}
    severities = [order[f.severity] for f in est.findings]
    assert severities == sorted(severities)


def test_the_estimate_reports_the_arithmetic(simple_proposal):
    est = estimate(simple_proposal)
    assert est.gross_profit == pytest.approx(est.price - est.cost)
    assert est.gross_margin == pytest.approx(est.gross_profit / est.price)
    assert est.total_hours == pytest.approx(simple_proposal.total_hours())


def test_an_estimate_is_json_friendly(simple_proposal):
    payload = estimate(simple_proposal).as_dict()
    assert "cost" in payload
    assert "findings" in payload
    assert all(isinstance(f, dict) for f in payload["findings"])


def test_a_finding_is_json_friendly():
    from proposal_generator import Finding

    f = Finding(severity="info", title="t", detail="d", evidence={"x": 1})
    assert f.as_dict()["severity"] == "info"
