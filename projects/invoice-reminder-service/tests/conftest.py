"""Shared fixtures for the invoice reminder tests."""

from __future__ import annotations

import datetime as dt
import pathlib
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from invoice_reminder_service import (  # noqa: E402
    DunningPolicy,
    Invoice,
    InvoiceStatus,
    Portfolio,
    ReminderStage,
)

TODAY = dt.date(2026, 11, 30)


@pytest.fixture
def policy() -> DunningPolicy:
    """A standard dunning policy."""
    return DunningPolicy(
        grace_days=3,
        stop_at_stage=ReminderStage.FINAL,
        minimum_amount=0.0,
        contact_after_final=True,
        early_reminder_days=0,
    )


def make_invoice(
    invoice_id: str = "INV-1",
    amount: float = 1000.0,
    days_overdue: int = 0,
    status: InvoiceStatus = InvoiceStatus.SENT,
    customer: str = "Acme",
) -> Invoice:
    """Build an invoice relative to TODAY."""
    due = TODAY - dt.timedelta(days=days_overdue)
    return Invoice(
        invoice_id=invoice_id,
        customer=customer,
        amount=amount,
        issued_on=due - dt.timedelta(days=30),
        due_on=due,
        status=status,
        contact_email="ap@acme.example",
    )


@pytest.fixture
def portfolio_factory():
    """Build a portfolio from a list of invoices."""
    def _build(invoices, pol=None, as_of=TODAY):
        return Portfolio(
            invoices=list(invoices),
            policy=pol if pol is not None else DunningPolicy(),
            collected_on=as_of,
        )
    return _build
