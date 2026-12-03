"""Tests for the receivables analysis."""

from __future__ import annotations

import datetime as dt

from conftest import TODAY, make_invoice
from invoice_reminder_service import (
    DunningPolicy,
    Invoice,
    InvoiceStatus,
    PaymentCurve,
    Portfolio,
    ReminderStage,
    analyse,
    estimate_recovery,
)


def test_a_current_invoice_has_zero_effort_and_zero_value_per_hour():
    inv = make_invoice(days_overdue=0)
    r = estimate_recovery(inv, TODAY)
    assert r.effort_hours == 0.0
    assert r.value_per_hour == 0.0


def test_an_overdue_invoice_has_a_positive_value_per_hour():
    r = estimate_recovery(make_invoice(days_overdue=10), TODAY)
    assert r.effort_hours > 0
    assert r.value_per_hour > 0


def test_collection_probability_falls_as_the_invoice_ages():
    early = estimate_recovery(make_invoice(days_overdue=2), TODAY)
    late = estimate_recovery(make_invoice(days_overdue=40), TODAY)
    assert early.probability_of_collection > late.probability_of_collection


def test_expected_recovery_never_exceeds_the_invoice_amount():
    for days in (0, 2, 10, 30, 60, 150):
        r = estimate_recovery(make_invoice(amount=1000.0, days_overdue=days), TODAY)
        assert r.expected_recovery <= 1000.0


def test_current_invoices_sort_last_in_the_ranking():
    p = Portfolio(
        invoices=[
            make_invoice(invoice_id="CURRENT", days_overdue=0, amount=5000.0),
            make_invoice(invoice_id="OVERDUE", days_overdue=8, amount=500.0),
        ],
        policy=DunningPolicy(grace_days=0),
        collected_on=TODAY,
    )
    report = analyse(p)
    assert report.recoveries[0].invoice_id == "OVERDUE"
    assert report.recoveries[-1].invoice_id == "CURRENT"


def test_a_recently_overdue_invoice_outranks_a_hopeless_one():
    p = Portfolio(
        invoices=[
            make_invoice(invoice_id="HOPELESS", amount=100.0, days_overdue=150),
            make_invoice(invoice_id="GOOD", amount=2000.0, days_overdue=5),
        ],
        policy=DunningPolicy(grace_days=0),
        collected_on=TODAY,
    )
    report = analyse(p)
    assert report.recoveries[0].invoice_id == "GOOD"


def test_expected_in_30_days_excludes_hopeless_invoices():
    p = Portfolio(
        invoices=[
            make_invoice(invoice_id="GOOD", amount=2000.0, days_overdue=5),
            make_invoice(invoice_id="HOPELESS", amount=9000.0, days_overdue=150),
        ],
        policy=DunningPolicy(grace_days=0),
        collected_on=TODAY,
    )
    report = analyse(p)
    assert report.cash.expected_next_30_days < 9000.0


def test_at_risk_captures_the_hopeless_value():
    p = Portfolio(
        invoices=[make_invoice(invoice_id="HOPELESS", amount=9000.0, days_overdue=150)],
        policy=DunningPolicy(grace_days=0),
        collected_on=TODAY,
    )
    report = analyse(p)
    assert report.cash.at_risk == 9000.0


def test_outstanding_excludes_paid_and_written_off_invoices():
    paid = make_invoice(invoice_id="P", amount=100.0, status=InvoiceStatus.PAID)
    written_off = make_invoice(invoice_id="W", amount=200.0, status=InvoiceStatus.WRITTEN_OFF)
    open_inv = make_invoice(invoice_id="O", amount=300.0)
    p = Portfolio(invoices=[paid, written_off, open_inv], collected_on=TODAY)
    assert p.total_outstanding() == 300.0


def test_the_cash_position_totals_add_up():
    p = Portfolio(
        invoices=[
            make_invoice(invoice_id="A", amount=1000.0, days_overdue=5),
            make_invoice(invoice_id="B", amount=2000.0, days_overdue=0),
        ],
        policy=DunningPolicy(grace_days=0),
        collected_on=TODAY,
    )
    report = analyse(p)
    assert report.cash.outstanding == 3000.0
    assert report.cash.overdue == 1000.0


def test_a_custom_curve_changes_the_recovery_estimate():
    inv = make_invoice(days_overdue=10)
    default = estimate_recovery(inv, TODAY)
    optimistic = estimate_recovery(
        inv,
        TODAY,
        PaymentCurve(
            p_paid_by_stage={
                ReminderStage.NONE: 0.9,
                ReminderStage.COURTESY: 0.9,
                ReminderStage.SECOND: 0.9,
                ReminderStage.FINAL: 0.9,
                ReminderStage.ESCALATION: 0.9,
            },
            days_to_pay=20.0,
        ),
    )
    assert optimistic.expected_recovery > default.expected_recovery


def test_the_report_carries_through_the_payment_history():
    paid = make_invoice(invoice_id="P", amount=100.0, status=InvoiceStatus.PAID)
    paid = Invoice(
        invoice_id=paid.invoice_id,
        customer=paid.customer,
        amount=paid.amount,
        issued_on=paid.issued_on,
        due_on=paid.due_on,
        paid_on=paid.due_on,          # paid on time
        status=InvoiceStatus.PAID,
    )
    p = Portfolio(invoices=[paid], collected_on=TODAY)
    report = analyse(p)
    assert report.on_time_rate == 1.0
    assert report.collection_rate == 1.0


def test_a_recovery_estimate_is_json_friendly():
    r = estimate_recovery(make_invoice(days_overdue=10), TODAY)
    payload = r.as_dict()
    assert payload["invoice_id"]
    assert "value_per_hour" in payload
    assert isinstance(payload["reason"], str)
