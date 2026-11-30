"""Tests for the triage orchestration and rendering."""

from __future__ import annotations

from conftest import NOW, make_ticket
from support_ticket_triage import (
    Category,
    Desk,
    Priority,
    RoutingRule,
    render_assignments,
    render_breaches,
    render_full,
    render_summary,
    triage,
)


def test_every_ticket_gets_an_assignment():
    desk = Desk(tickets=[make_ticket(ticket_id=f"T-{i}") for i in range(5)])
    result = triage(desk, (), now=NOW)
    assert len(result.assignments) == 5


def test_assignments_are_grouped_by_queue():
    t1 = make_ticket(ticket_id="A", subject="Charged twice for the invoice")
    t2 = make_ticket(ticket_id="B", subject="How do I export a report")
    rules = (
        RoutingRule(name="b", category=Category.BILLING, queue="billing"),
        RoutingRule(name="h", category=Category.HOW_TO, queue="support"),
    )
    desk = Desk(tickets=[t1, t2])
    result = triage(desk, rules, now=NOW)
    groups = result.by_queue()
    assert set(groups) == {"billing", "support"}
    assert len(groups["billing"]) == 1


def test_the_counts_by_category_are_right():
    desk = Desk(
        tickets=[
            make_ticket(ticket_id="A", subject="Charged twice for the invoice"),
            make_ticket(ticket_id="B", subject="Charged twice for the invoice"),
            make_ticket(ticket_id="C", subject="How do I export a report"),
        ]
    )
    result = triage(desk, (), now=NOW)
    assert result.by_category()[Category.BILLING] == 2
    assert result.by_category()[Category.HOW_TO] == 1


def test_the_counts_by_priority_are_right():
    desk = Desk(tickets=[make_ticket(affected_users=200)])
    result = triage(desk, (), now=NOW)
    assert result.by_priority()[Priority.P1] == 1


def test_the_summary_renders():
    desk = Desk(tickets=[make_ticket()])
    result = triage(desk, (), now=NOW)
    text = render_summary(result)
    assert "SUPPORT QUEUE SUMMARY" in text
    assert "Daily capacity" in text


def test_the_assignments_render():
    desk = Desk(tickets=[make_ticket(subject="Charged twice for the invoice")])
    result = triage(desk, (), now=NOW)
    text = render_assignments(result)
    assert "TRIAGE DECISIONS" in text
    assert "general" in text


def test_the_breaches_render():
    desk = Desk(tickets=[make_ticket(hours_old=200)])
    result = triage(desk, (), now=NOW)
    text = render_breaches(result)
    assert "PREDICTED BREACHES" in text


def test_no_breaches_renders_a_clear_message():
    desk = Desk(tickets=[make_ticket(hours_old=0.5)])
    result = triage(desk, (), now=NOW)
    assert "No tickets are predicted to breach" in render_breaches(result)


def test_the_full_report_contains_every_section():
    desk = Desk(tickets=[make_ticket(hours_old=200)])
    result = triage(desk, (), now=NOW)
    text = render_full(result)
    assert "SUPPORT QUEUE SUMMARY" in text
    assert "TRIAGE DECISIONS" in text
    assert "PREDICTED BREACHES" in text


def test_an_empty_desk_renders_without_crashing():
    desk = Desk(tickets=[])
    result = triage(desk, (), now=NOW)
    assert "SUPPORT QUEUE SUMMARY" in render_summary(result)
