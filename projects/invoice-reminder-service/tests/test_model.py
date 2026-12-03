"""Tests for the invoice data model."""

from __future__ import annotations

import datetime as dt

import pytest

from conftest import TODAY, make_invoice
from invoice_reminder_service import (
    DunningPolicy,
    Invoice,
    InvoiceStatus,
    Portfolio,
    ReminderStage,
)


def test_a_negative_amount_is_rejected():
    with pytest.raises(ValueError, match="negative"):
        Invoice(
            invoice_id="X",
            customer="C",
            amount=-1.0,
            issued_on=TODAY,
            due_on=TODAY,
        )


def test_a_due_date_before_the_issue_date_is_rejected():
    with pytest.raises(ValueError, match="due date"):
        Invoice(
            invoice_id="X",
            customer="C",
            amount=10.0,
            issued_on=TODAY,
            due_on=TODAY - dt.timedelta(days=1),
        )


def test_days_overdue_is_zero_before_the_due_date():
    inv = make_invoice(days_overdue=-5)
    assert inv.days_overdue(TODAY) == 0


def test_days_overdue_counts_from_the_due_date():
    assert make_invoice(days_overdue=12).days_overdue(TODAY) == 12


def test_a_paid_invoice_is_never_overdue():
    inv = make_invoice(days_overdue=30)
    paid = Invoice(
        invoice_id=inv.invoice_id,
        customer=inv.customer,
        amount=inv.amount,
        issued_on=inv.issued_on,
        due_on=inv.due_on,
        paid_on=TODAY,
        status=InvoiceStatus.PAID,
    )
    assert paid.days_overdue(TODAY) == 0


def test_a_written_off_invoice_is_not_open():
    inv = make_invoice(days_overdue=60, status=InvoiceStatus.WRITTEN_OFF)
    assert not inv.is_open


def test_a_disputed_invoice_is_not_open():
    inv = make_invoice(days_overdue=10, status=InvoiceStatus.DISPUTED)
    assert not inv.is_open


def test_age_buckets():
    assert make_invoice(days_overdue=0).age_bucket(TODAY) == "current"
    assert make_invoice(days_overdue=5).age_bucket(TODAY) == "1-7 days late"
    assert make_invoice(days_overdue=20).age_bucket(TODAY) == "8-30 days late"
    assert make_invoice(days_overdue=45).age_bucket(TODAY) == "31-60 days late"
    assert make_invoice(days_overdue=90).age_bucket(TODAY) == "60+ days late"


def test_collection_rate_is_zero_for_an_empty_portfolio():
    p = Portfolio(invoices=[], collected_on=TODAY)
    assert p.collection_rate() == 0.0


def test_collection_rate_is_never_reported_as_full_when_nothing_is_paid():
    p = Portfolio(invoices=[make_invoice(amount=100.0)], collected_on=TODAY)
    assert p.collection_rate() == 0.0


def test_collection_rate_counts_paid_value():
    paid = Invoice(
        invoice_id="P",
        customer="C",
        amount=100.0,
        issued_on=TODAY - dt.timedelta(days=60),
        due_on=TODAY - dt.timedelta(days=30),
        paid_on=TODAY - dt.timedelta(days=25),
        status=InvoiceStatus.PAID,
    )
    open_inv = make_invoice(invoice_id="O", amount=300.0)
    p = Portfolio(invoices=[paid, open_inv], collected_on=TODAY)
    assert p.collection_rate() == 0.25


def test_weighted_average_days_to_pay_is_none_when_nothing_is_paid():
    p = Portfolio(invoices=[make_invoice()], collected_on=TODAY)
    assert p.weighted_average_days_to_pay() is None


def test_on_time_rate_is_none_when_nothing_is_paid():
    p = Portfolio(invoices=[make_invoice()], collected_on=TODAY)
    assert p.on_time_rate() is None


def test_on_time_rate_counts_payments_made_by_the_due_date():
    on_time = Invoice(
        invoice_id="A",
        customer="C",
        amount=100.0,
        issued_on=TODAY - dt.timedelta(days=60),
        due_on=TODAY - dt.timedelta(days=30),
        paid_on=TODAY - dt.timedelta(days=35),
        status=InvoiceStatus.PAID,
    )
    late = Invoice(
        invoice_id="B",
        customer="C",
        amount=100.0,
        issued_on=TODAY - dt.timedelta(days=60),
        due_on=TODAY - dt.timedelta(days=30),
        paid_on=TODAY - dt.timedelta(days=20),
        status=InvoiceStatus.PAID,
    )
    p = Portfolio(invoices=[on_time, late], collected_on=TODAY)
    assert p.on_time_rate() == 0.5


def test_open_invoices_are_sorted_oldest_due_first():
    p = Portfolio(
        invoices=[
            make_invoice(invoice_id="NEW", days_overdue=1),
            make_invoice(invoice_id="OLD", days_overdue=40),
        ],
        collected_on=TODAY,
    )
    assert [i.invoice_id for i in p.open_invoices()] == ["OLD", "NEW"]


def test_a_negative_grace_period_is_rejected():
    with pytest.raises(ValueError, match="grace_days"):
        DunningPolicy(grace_days=-1)


def test_a_negative_minimum_amount_is_rejected():
    with pytest.raises(ValueError, match="minimum_amount"):
        DunningPolicy(minimum_amount=-1.0)
