"""Tests for the reminder generator."""

from __future__ import annotations

import datetime as dt

import pytest

from conftest import TODAY, make_invoice
from invoice_reminder_service import (
    DunningPolicy,
    InvoiceStatus,
    Portfolio,
    ReminderStage,
    generate_reminders,
    reminder_for,
    reminders_needing_human,
)


def test_no_reminder_before_the_due_date():
    inv = make_invoice(days_overdue=0)
    assert reminder_for(inv, DunningPolicy(), TODAY) is None


def test_no_reminder_during_the_grace_period():
    inv = make_invoice(days_overdue=2)
    assert reminder_for(inv, DunningPolicy(grace_days=3), TODAY) is None


def test_a_courtesy_reminder_fires_after_the_grace_period():
    inv = make_invoice(days_overdue=4)
    r = reminder_for(inv, DunningPolicy(grace_days=3), TODAY)
    assert r is not None
    assert r.stage is ReminderStage.COURTESY


def test_the_stage_climbs_with_age():
    policy = DunningPolicy(grace_days=0)
    assert reminder_for(make_invoice(days_overdue=2), policy, TODAY).stage is ReminderStage.COURTESY
    assert reminder_for(make_invoice(days_overdue=9), policy, TODAY).stage is ReminderStage.SECOND
    assert reminder_for(make_invoice(days_overdue=25), policy, TODAY).stage is ReminderStage.FINAL
    assert reminder_for(make_invoice(days_overdue=50), policy, TODAY).stage is ReminderStage.ESCALATION


def test_a_paid_invoice_gets_no_reminder():
    inv = make_invoice(days_overdue=30, status=InvoiceStatus.PAID)
    assert reminder_for(inv, DunningPolicy(), TODAY) is None


def test_a_disputed_invoice_gets_no_reminder():
    inv = make_invoice(days_overdue=30, status=InvoiceStatus.DISPUTED)
    assert reminder_for(inv, DunningPolicy(), TODAY) is None


def test_an_invoice_below_the_minimum_is_not_chased():
    inv = make_invoice(amount=50.0, days_overdue=30)
    policy = DunningPolicy(minimum_amount=100.0)
    assert reminder_for(inv, policy, TODAY) is None


def test_an_early_reminder_fires_before_the_due_date():
    inv = make_invoice(days_overdue=-3)
    policy = DunningPolicy(early_reminder_days=7)
    r = reminder_for(inv, policy, TODAY)
    assert r is not None
    assert r.stage is ReminderStage.NONE
    assert "due on" in r.subject


def test_no_early_reminder_when_the_invoice_is_further_out():
    inv = make_invoice(days_overdue=-20)
    policy = DunningPolicy(early_reminder_days=7)
    assert reminder_for(inv, policy, TODAY) is None


def test_an_invoice_past_the_auto_send_stage_becomes_a_handoff():
    inv = make_invoice(days_overdue=120)
    policy = DunningPolicy(grace_days=3, stop_at_stage=ReminderStage.FINAL)
    r = reminder_for(inv, policy, TODAY)
    assert r is not None
    assert r.is_handoff
    assert r.requires_human
    assert not r.is_sendable


def test_a_final_notice_is_still_sendable():
    inv = make_invoice(days_overdue=30)
    policy = DunningPolicy(grace_days=3, stop_at_stage=ReminderStage.FINAL)
    r = reminder_for(inv, policy, TODAY)
    assert r.is_sendable
    assert not r.is_handoff


def test_the_final_notice_tells_the_customer_what_happens_next():
    inv = make_invoice(days_overdue=30)
    r = reminder_for(inv, DunningPolicy(grace_days=3), TODAY)
    assert "final reminder" in r.body.lower()
    assert "7 days" in r.body


def test_the_escalation_stage_is_not_used_when_the_policy_stops_earlier():
    inv = make_invoice(days_overdue=120)
    policy = DunningPolicy(grace_days=3, stop_at_stage=ReminderStage.SECOND)
    r = reminder_for(inv, policy, TODAY)
    assert r.is_handoff
    assert r.stage is ReminderStage.ESCALATION


def test_generate_reminders_sorts_most_overdue_first():
    p = Portfolio(
        invoices=[
            make_invoice(invoice_id="MILD", amount=100.0, days_overdue=5),
            make_invoice(invoice_id="BAD", amount=100.0, days_overdue=60),
        ],
        policy=DunningPolicy(grace_days=0, stop_at_stage=ReminderStage.FINAL),
        collected_on=TODAY,
    )
    reminders = generate_reminders(p)
    assert reminders[0].invoice_id == "BAD"


def test_generate_reminders_skips_disputed_invoices():
    p = Portfolio(
        invoices=[make_invoice(days_overdue=30, status=InvoiceStatus.DISPUTED)],
        policy=DunningPolicy(grace_days=0),
        collected_on=TODAY,
    )
    assert generate_reminders(p) == []


def test_reminders_needing_human_returns_the_right_subset():
    p = Portfolio(
        invoices=[
            make_invoice(invoice_id="A", days_overdue=5),
            make_invoice(invoice_id="B", days_overdue=120),
        ],
        policy=DunningPolicy(grace_days=0, stop_at_stage=ReminderStage.FINAL),
        collected_on=TODAY,
    )
    manual = reminders_needing_human(generate_reminders(p))
    assert [r.invoice_id for r in manual] == ["B"]


def test_a_reminder_names_the_amount_and_the_invoice():
    inv = make_invoice(invoice_id="INV-999", amount=4321.0, days_overdue=10)
    r = reminder_for(inv, DunningPolicy(grace_days=0), TODAY)
    assert "INV-999" in r.subject
    assert "4,321.00" in r.body


def test_a_reminder_is_json_friendly():
    inv = make_invoice(days_overdue=10)
    r = reminder_for(inv, DunningPolicy(grace_days=0), TODAY)
    payload = r.as_dict()
    assert payload["invoice_id"] == inv.invoice_id
    assert payload["stage"] == "second"
    assert isinstance(payload["is_handoff"], bool)
