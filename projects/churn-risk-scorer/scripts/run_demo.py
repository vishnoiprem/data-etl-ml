#!/usr/bin/env python
"""
run_demo.py -- a book of customers, scored and triaged end to end.

Run it:

    ../../.venv/bin/python scripts/run_demo.py
"""

from __future__ import annotations

import datetime as dt
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from churn_risk_scorer import (  # noqa: E402
    Account,
    Segment,
    Signal,
    build_portfolio,
    render_full,
)

TODAY = dt.date(2026, 11, 30)


def sample_accounts() -> list[Account]:
    """A book with one of every interesting case."""
    return [
        # Said out loud that they are leaving. Small account.
        Account(
            account_id="A-1001",
            name="Fenwick Studio",
            segment=Segment.SMB,
            mrr=180.0,
            tenure_months=14,
            seats=6,
            active_seats=2,
            signals=frozenset({
                Signal.CHURN_INTENT_SIGNAL,
                Signal.USAGE_DECLINING,
                Signal.LOGIN_FREQUENCY_DECLINING,
            }),
        ),
        # Big account drifting. The most valuable save in the book.
        Account(
            account_id="A-1002",
            name="Meridian Retail Group",
            segment=Segment.ENTERPRISE,
            mrr=42000.0,
            tenure_months=26,
            seats=300,
            active_seats=140,
            renewal_date=dt.date(2026, 12, 20),
            signals=frozenset({
                Signal.USAGE_DECLINING,
                Signal.SUPPORT_TICKETS_RISING,
                Signal.LOGIN_FREQUENCY_DECLINING,
            }),
        ),
        # Enterprise, saying goodbye, contract not renewing.
        Account(
            account_id="A-1003",
            name="Stark Industrial",
            segment=Segment.ENTERPRISE,
            mrr=28000.0,
            tenure_months=38,
            seats=180,
            active_seats=95,
            renewal_date=dt.date(2026, 11, 15),
            signals=frozenset({
                Signal.CONTRACT_NOT_RENEWING,
                Signal.CHURN_INTENT_SIGNAL,
                Signal.NPS_DETRACTOR,
            }),
        ),
        # Healthy. Nothing to do.
        Account(
            account_id="A-1004",
            name="Kestrel Partners",
            segment=Segment.MID_MARKET,
            mrr=6500.0,
            tenure_months=31,
            seats=45,
            active_seats=41,
            signals=frozenset({
                Signal.EXPANSION,
                Signal.NEW_FEATURES_ADOPTED,
                Signal.CHAMPION_IDENTIFIED,
                Signal.HIGH_ENGAGEMENT,
                Signal.LONG_TENURE,
            }),
        ),
        # One support ticket, nothing else. Should be a watch, not a fire.
        Account(
            account_id="A-1005",
            name="Bluecrest Media",
            segment=Segment.SMB,
            mrr=900.0,
            tenure_months=8,
            seats=12,
            active_seats=10,
            signals=frozenset({Signal.BILLING_COMPLAINT}),
        ),
        # Growing, healthy, mid-market.
        Account(
            account_id="A-1006",
            name="Halden Analytics",
            segment=Segment.MID_MARKET,
            mrr=12000.0,
            tenure_months=19,
            seats=80,
            active_seats=72,
            signals=frozenset({
                Signal.EXPANSION,
                Signal.HIGH_ENGAGEMENT,
                Signal.NEW_FEATURES_ADOPTED,
            }),
        ),
        # Key person left, no other signals.
        Account(
            account_id="A-1007",
            name="Vantage Events",
            segment=Segment.SMB,
            mrr=2400.0,
            tenure_months=11,
            seats=20,
            active_seats=6,
            signals=frozenset({Signal.KEY_PERSON_LEFT}),
        ),
        # Nothing known at all. Base rate, not zero.
        Account(
            account_id="A-1008",
            name="Pinnacle Foods",
            segment=Segment.SMB,
            mrr=750.0,
            tenure_months=5,
            seats=8,
            active_seats=7,
            signals=frozenset(),
        ),
        # Downgrade inquiry on a mid-market account.
        Account(
            account_id="A-1009",
            name="Redwood Manufacturing",
            segment=Segment.MID_MARKET,
            mrr=8500.0,
            tenure_months=22,
            seats=60,
            active_seats=24,
            signals=frozenset({
                Signal.DOWNGRADE_INQUIRY,
                Signal.USAGE_DECLINING,
            }),
        ),
        # Small self-serve account, one signal.
        Account(
            account_id="A-1010",
            name="Northwind Logistics",
            segment=Segment.SELF_SERVE,
            mrr=45.0,
            tenure_months=3,
            seats=2,
            active_seats=2,
            signals=frozenset({Signal.LOGIN_FREQUENCY_DECLINING}),
        ),
    ]


def main() -> None:
    """Score the book and print the report."""
    portfolio = build_portfolio(sample_accounts(), today=TODAY)
    print(render_full(portfolio))


if __name__ == "__main__":
    main()
