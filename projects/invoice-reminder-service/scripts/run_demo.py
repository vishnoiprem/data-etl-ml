#!/usr/bin/env python
"""
run_demo.py -- a small receivables book, analysed end to end.

Run it:

    ../../.venv/bin/python scripts/run_demo.py
"""

from __future__ import annotations

import datetime as dt
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from invoice_reminder_service import (  # noqa: E402
    DunningPolicy,
    Invoice,
    InvoiceStatus,
    Portfolio,
    ReminderStage,
    analyse,
    render_full,
)

TODAY = dt.date(2026, 11, 30)


def sample_portfolio() -> Portfolio:
    """A receivables book with a realistic spread of good and bad cases."""
    invoices = [
        # Paid, and paid on time.
        Invoice(
            invoice_id="INV-1001",
            customer="Northwind Logistics",
            amount=4800.0,
            issued_on=dt.date(2026, 9, 1),
            due_on=dt.date(2026, 9, 30),
            paid_on=dt.date(2026, 9, 26),
            status=InvoiceStatus.PAID,
            contact_email="ap@northwind.example",
        ),
        Invoice(
            invoice_id="INV-1002",
            customer="Bluecrest Media",
            amount=1250.0,
            issued_on=dt.date(2026, 10, 5),
            due_on=dt.date(2026, 11, 4),
            paid_on=dt.date(2026, 11, 19),
            status=InvoiceStatus.PAID,
            contact_email="billing@bluecrest.example",
        ),
        # Current, not yet due.
        Invoice(
            invoice_id="INV-1003",
            customer="Halden Analytics",
            amount=3200.0,
            issued_on=dt.date(2026, 11, 10),
            due_on=dt.date(2026, 12, 10),
            status=InvoiceStatus.SENT,
            contact_email="finance@halden.example",
        ),
        # Big, recently overdue - the obvious thing to chase.
        Invoice(
            invoice_id="INV-1004",
            customer="Redwood Manufacturing",
            amount=18500.0,
            issued_on=dt.date(2026, 10, 1),
            due_on=dt.date(2026, 10, 31),
            status=InvoiceStatus.OVERDUE,
            contact_email="ap@redwood-mfg.example",
        ),
        # Moderately overdue, decent size.
        Invoice(
            invoice_id="INV-1005",
            customer="Cobalt Systems",
            amount=6400.0,
            issued_on=dt.date(2026, 10, 12),
            due_on=dt.date(2026, 11, 11),
            status=InvoiceStatus.OVERDUE,
            contact_email="accounts@cobalt.example",
        ),
        # Old and small - probably not worth the effort.
        Invoice(
            invoice_id="INV-1006",
            customer="Fenwick Studio",
            amount=180.0,
            issued_on=dt.date(2026, 8, 20),
            due_on=dt.date(2026, 9, 19),
            status=InvoiceStatus.OVERDUE,
            contact_email="hello@fenwick.example",
        ),
        # Very old and large - escalated.
        Invoice(
            invoice_id="INV-1007",
            customer="Stark Industrial",
            amount=12400.0,
            issued_on=dt.date(2026, 6, 1),
            due_on=dt.date(2026, 7, 1),
            status=InvoiceStatus.OVERDUE,
            contact_email="payables@stark.example",
        ),
        # Disputed - needs a human, not a reminder.
        Invoice(
            invoice_id="INV-1008",
            customer="Lyra Health",
            amount=2900.0,
            issued_on=dt.date(2026, 10, 2),
            due_on=dt.date(2026, 11, 1),
            status=InvoiceStatus.DISPUTED,
            dispute_reason="Scope changed mid-project; agreed fee was different",
            contact_email="finance@lyra.example",
        ),
        # Written off - gone.
        Invoice(
            invoice_id="INV-1009",
            customer="Vantage Events",
            amount=760.0,
            issued_on=dt.date(2026, 7, 15),
            due_on=dt.date(2026, 8, 14),
            status=InvoiceStatus.WRITTEN_OFF,
        ),
        # Not yet due, but close - the early reminder should catch it.
        Invoice(
            invoice_id="INV-1010",
            customer="Kestrel Partners",
            amount=4100.0,
            issued_on=dt.date(2026, 11, 1),
            due_on=dt.date(2026, 12, 2),
            status=InvoiceStatus.SENT,
            contact_email="ap@kestrel.example",
        ),
    ]

    policy = DunningPolicy(
        grace_days=3,
        stop_at_stage=ReminderStage.FINAL,
        minimum_amount=0.0,
        contact_after_final=True,
        early_reminder_days=7,
    )

    return Portfolio(invoices=invoices, policy=policy, collected_on=TODAY)


def main() -> None:
    """Analyse the sample book and print the report."""
    portfolio = sample_portfolio()
    report = analyse(portfolio)
    print(render_full(report))


if __name__ == "__main__":
    main()
