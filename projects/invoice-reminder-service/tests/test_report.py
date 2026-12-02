"""Tests for the text rendering."""

from __future__ import annotations

from conftest import TODAY, make_invoice
from invoice_reminder_service import (
    DunningPolicy,
    Portfolio,
    ReminderStage,
    analyse,
    render_full,
    render_priorities,
    render_reminders,
    render_summary,
)


def _portfolio():
    return Portfolio(
        invoices=[
            make_invoice(invoice_id="INV-A", amount=5000.0, days_overdue=5, customer="Acme"),
            make_invoice(invoice_id="INV-B", amount=500.0, days_overdue=120, customer="Bore"),
            make_invoice(invoice_id="INV-C", amount=2000.0, days_overdue=0, customer="Cee"),
        ],
        policy=DunningPolicy(grace_days=0, stop_at_stage=ReminderStage.FINAL),
        collected_on=TODAY,
    )


def test_summary_shows_the_cash_position():
    text = render_summary(analyse(_portfolio()))
    assert "RECEIVABLES SUMMARY" in text
    assert "Outstanding" in text
    assert "Overdue" in text


def test_summary_lists_the_age_buckets():
    text = render_summary(analyse(_portfolio()))
    assert "60+ days late" in text
    assert "current" in text


def test_priorities_put_overdue_invoices_first():
    report = analyse(_portfolio())
    text = render_priorities(report)
    assert text.index("INV-A") < text.index("INV-C")


def test_reminders_split_into_sendable_and_handoffs():
    report = analyse(_portfolio())
    text = render_reminders(report)
    assert "REMINDERS TO SEND" in text
    assert "HAND TO A PERSON" in text
    sendable = [r for r in report.reminders if r.is_sendable]
    manual = [r for r in report.reminders if not r.is_sendable]
    # INV-A is sendable; INV-B is past the auto-send stage and becomes a
    # handoff. INV-C is not yet due, so no reminder fires for it.
    assert len(sendable) == 1
    assert len(manual) == 1
    assert sendable[0].invoice_id == "INV-A"
    assert manual[0].invoice_id == "INV-B"


def test_a_handoff_appears_in_the_manual_section_only():
    report = analyse(_portfolio())
    text = render_reminders(report)
    sendable_part, _, manual_part = text.partition("HAND TO A PERSON")
    assert "INV-B" not in sendable_part
    assert "INV-B" in manual_part


def test_the_full_report_contains_every_section():
    text = render_full(analyse(_portfolio()))
    assert "RECEIVABLES SUMMARY" in text
    assert "CHASE THESE FIRST" in text
    assert "REMINDERS TO SEND" in text


def test_bodies_can_be_suppressed():
    report = analyse(_portfolio())
    text = render_reminders(report, bodies=False)
    assert "Internal handoff" not in text


def test_an_empty_portfolio_renders_without_crashing():
    p = Portfolio(invoices=[], policy=DunningPolicy(), collected_on=TODAY)
    report = analyse(p)
    assert "RECEIVABLES SUMMARY" in render_summary(report)
    assert "Nothing outstanding." in render_priorities(report)
