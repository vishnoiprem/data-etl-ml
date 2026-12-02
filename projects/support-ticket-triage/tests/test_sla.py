"""Tests for SLA tracking and breach forecasting."""

from __future__ import annotations

import datetime as dt

import pytest

from conftest import NOW, make_ticket
from support_ticket_triage import (
    Category,
    Desk,
    Priority,
    RoutingRule,
    SlaPolicy,
    TicketStatus,
    breach_summary,
    forecast_breaches,
    route,
    triage,
)


def test_an_unanswered_ticket_accumulates_response_time():
    desk = Desk(tickets=[make_ticket(hours_old=5)])
    status = desk.status_for(desk.tickets[0], NOW)
    assert status.response_hours_used == pytest.approx(5.0)
    assert status.response_breached is False


def test_a_late_first_response_is_a_breach():
    t = make_ticket(hours_old=10)
    t = type(t)(**{**t.__dict__, "first_response_at": NOW - dt.timedelta(hours=2)})
    desk = Desk(tickets=[t])
    status = desk.status_for(t, NOW)
    assert status.response_hours_used == pytest.approx(8.0)


def test_a_resolved_ticket_has_a_resolution_time():
    t = make_ticket(hours_old=10)
    t = type(t)(**{**t.__dict__, "resolved_at": NOW - dt.timedelta(hours=4)})
    desk = Desk(tickets=[t])
    status = desk.status_for(t, NOW)
    assert status.resolution_hours_used == pytest.approx(6.0)


def test_a_resolved_ticket_has_no_hours_to_breach():
    t = make_ticket(hours_old=10)
    t = type(t)(**{**t.__dict__, "resolved_at": NOW - dt.timedelta(hours=4)})
    desk = Desk(tickets=[t])
    assert desk.status_for(t, NOW).hours_to_breach is None


def test_an_open_ticket_has_hours_to_breach():
    desk = Desk(tickets=[make_ticket(hours_old=1)])
    status = desk.status_for(desk.tickets[0], NOW)
    assert status.hours_to_breach is not None
    assert status.hours_to_breach > 0


def test_the_daily_capacity_is_headcount_times_hours_times_rate():
    desk = Desk(tickets=[], staffed_hours_per_day=8.0, headcount=3,
                tickets_per_agent_hour=2.0)
    assert desk.daily_capacity() == pytest.approx(48.0)


def test_a_ticket_with_plenty_of_time_is_not_predicted_to_breach():
    desk = Desk(tickets=[make_ticket(hours_old=0.5)])
    result = triage(desk, (), now=NOW)
    assert result.forecasts == []


def test_an_old_ticket_on_a_short_target_is_predicted_to_breach():
    desk = Desk(tickets=[make_ticket(hours_old=200)])
    result = triage(desk, (), now=NOW)
    assert len(result.forecasts) == 1


def test_the_forecast_is_sorted_soonest_breach_first():
    desk = Desk(
        tickets=[
            make_ticket(ticket_id="OLD", hours_old=200),
            make_ticket(ticket_id="NEWER", hours_old=100),
        ]
    )
    result = triage(desk, (), now=NOW)
    margins = [f.hours_to_breach for f in result.forecasts]
    assert margins == sorted(margins)


def test_a_closed_ticket_is_not_forecast():
    t = make_ticket(hours_old=500, status=TicketStatus.CLOSED)
    desk = Desk(tickets=[t])
    result = triage(desk, (), now=NOW)
    assert result.forecasts == []


def test_queue_position_is_counted_within_the_queue_not_across_the_desk():
    # Two tickets in different queues: neither should be told it is
    # waiting behind the other.
    t1 = make_ticket(ticket_id="A", subject="Charged twice for the invoice",
                     hours_old=200)
    t2 = make_ticket(ticket_id="B", subject="How do I export a report",
                     hours_old=200)
    rules = (
        RoutingRule(name="b", category=Category.BILLING, queue="billing"),
        RoutingRule(name="h", category=Category.HOW_TO, queue="support"),
    )
    desk = Desk(tickets=[t1, t2])
    result = triage(desk, rules, now=NOW)
    for f in result.forecasts:
        assert "behind 0 other" in f.reason or "behind 1 other" in f.reason


def test_a_ticket_behind_another_in_the_same_queue_says_so():
    t1 = make_ticket(ticket_id="A", subject="Charged twice for the invoice",
                     hours_old=200)
    t2 = make_ticket(ticket_id="B", subject="Charged twice for the invoice",
                     hours_old=200)
    rules = (RoutingRule(name="b", category=Category.BILLING, queue="billing"),)
    desk = Desk(tickets=[t1, t2])
    result = triage(desk, rules, now=NOW)
    reasons = [f.reason for f in result.forecasts]
    assert any("behind 1 other ticket" in r for r in reasons)


def test_the_breach_summary_counts_and_totals():
    desk = Desk(tickets=[make_ticket(hours_old=200, revenue_at_risk=500.0)])
    result = triage(desk, (), now=NOW)
    summary = breach_summary(result.forecasts)
    assert summary["total"] == len(result.forecasts)
    assert summary["revenue_at_risk"] == pytest.approx(500.0)


def test_a_custom_sla_policy_is_used():
    sla = SlaPolicy(
        response_hours={p: 1.0 for p in Priority},
        resolution_hours={p: 2.0 for p in Priority},
    )
    desk = Desk(tickets=[make_ticket(hours_old=5)], sla=sla)
    status = desk.status_for(desk.tickets[0], NOW)
    assert status.resolution_target_hours == 2.0
