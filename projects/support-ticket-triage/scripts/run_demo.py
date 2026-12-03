#!/usr/bin/env python
"""
run_demo.py -- a support desk mid-morning, triaged end to end.

Run it:

    ../../.venv/bin/python scripts/run_demo.py
"""

from __future__ import annotations

import datetime as dt
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from support_ticket_triage import (  # noqa: E402
    Category,
    Desk,
    Priority,
    RoutingRule,
    Ticket,
    TicketChannel,
    TicketStatus,
    render_full,
    triage,
)

NOW = dt.datetime(2026, 11, 30, 10, 0)


def _hours_ago(hours: float) -> dt.datetime:
    return NOW - dt.timedelta(hours=hours)


def sample_desk() -> Desk:
    """A desk with the usual mix of problems."""
    tickets = [
        Ticket(
            ticket_id="T-1001",
            subject="Site is down for everyone",
            body="None of our team can log in at all. This is a total outage.",
            customer="Halden Analytics",
            account_tier="enterprise",
            channel=TicketChannel.CHAT,
            created_at=_hours_ago(0.5),
            affected_users=340,
            revenue_at_risk=18000.0,
        ),
        Ticket(
            ticket_id="T-1002",
            subject="Possible data leak in webhook logs",
            body="We think customer data leaked into our webhook logs after the migration.",
            customer="Meridian Retail",
            account_tier="enterprise",
            channel=TicketChannel.EMAIL,
            created_at=_hours_ago(2),
            affected_users=50,
            revenue_at_risk=9000.0,
        ),
        Ticket(
            ticket_id="T-1003",
            subject="Charged twice for the March invoice",
            body="We were charged twice for invoice 8842. We would like a refund please.",
            customer="Bluecrest Media",
            account_tier="standard",
            created_at=_hours_ago(20),
        ),
        Ticket(
            ticket_id="T-1004",
            subject="How do I export a quarterly report?",
            body="Is there a way to export the quarterly report as CSV? Looking for a guide.",
            customer="Fenwick Studio",
            account_tier="free",
            created_at=_hours_ago(5),
        ),
        Ticket(
            ticket_id="T-1005",
            subject="Cannot log in after password reset",
            body="I reset my password and now I cannot log in. I am locked out completely.",
            customer="Cobalt Systems",
            account_tier="pro",
            created_at=_hours_ago(30),
            affected_users=1,
            revenue_at_risk=450.0,
        ),
        Ticket(
            ticket_id="T-1006",
            subject="API returns 500 on every request",
            body="Every call to the API throws a 500 exception since this morning. Broken.",
            customer="Redwood Manufacturing",
            account_tier="pro",
            created_at=_hours_ago(6),
            affected_users=8,
            revenue_at_risk=1500.0,
        ),
        Ticket(
            ticket_id="T-1007",
            subject="Feature request: scheduled exports",
            body="It would be great if you could add scheduled exports. Please add this feature.",
            customer="Stark Industrial",
            account_tier="standard",
            created_at=_hours_ago(40),
        ),
        Ticket(
            ticket_id="T-1008",
            subject="Dashboard is extremely slow",
            body="The dashboard has been slow all week. Requests are timing out. Performance issue.",
            customer="Vantage Events",
            account_tier="pro",
            created_at=_hours_ago(50),
            affected_users=25,
            revenue_at_risk=2200.0,
        ),
        Ticket(
            ticket_id="T-1009",
            subject="Zapier integration stopped syncing",
            body="Our Zapier integration stopped syncing contacts two days ago. The webhook is not firing.",
            customer="Kestrel Partners",
            account_tier="standard",
            created_at=_hours_ago(52),
            affected_users=12,
            revenue_at_risk=300.0,
        ),
        Ticket(
            ticket_id="T-1010",
            subject="Third time asking about the SSO option",
            body="This is unacceptable. Still not answered. We are considering cancelling our subscription.",
            customer="Lyra Health",
            account_tier="pro",
            created_at=_hours_ago(70),
            revenue_at_risk=800.0,
        ),
        Ticket(
            ticket_id="T-1011",
            subject="Feature request: bulk user import",
            body="Please add a bulk import for users. This would help us a lot.",
            customer="Northwind Logistics",
            account_tier="standard",
            created_at=_hours_ago(26),
        ),
        Ticket(
            ticket_id="T-1012",
            subject="Sales question about the enterprise plan",
            body="What does the enterprise tier include? We are evaluating a subscription upgrade.",
            customer="Pinnacle Foods",
            account_tier="standard",
            created_at=_hours_ago(3),
        ),
    ]

    rules = (
        RoutingRule(
            name="security to security team",
            category=Category.OTHER,
            queue="security",
            priority=Priority.P1,
            tag="security",
            keywords=("data leak", "leaked", "breach", "compromised", "unauthorized"),
        ),
        RoutingRule(
            name="enterprise bugs to platform",
            category=Category.BUG,
            queue="platform",
            priority=Priority.P2,
            account_tier="enterprise",
        ),
        RoutingRule(
            name="billing to finance desk",
            category=Category.BILLING,
            queue="billing",
        ),
        RoutingRule(
            name="account issues to support",
            category=Category.ACCOUNT,
            queue="account-support",
        ),
        RoutingRule(
            name="integrations to partners",
            category=Category.INTEGRATION,
            queue="integrations",
        ),
        RoutingRule(
            name="performance to platform",
            category=Category.PERFORMANCE,
            queue="platform",
            priority=Priority.P2,
        ),
        RoutingRule(
            name="bugs to platform",
            category=Category.BUG,
            queue="platform",
            priority=Priority.P2,
        ),
        RoutingRule(
            name="how-to to support",
            category=Category.HOW_TO,
            queue="support",
            tag="self-serve",
        ),
        RoutingRule(
            name="feature requests to product",
            category=Category.FEATURE_REQUEST,
            queue="product",
        ),
    )

    return Desk(
        tickets=tickets,
        staffed_hours_per_day=8.0,
        headcount=3,
        tickets_per_agent_hour=2.0,
    ), rules


def main() -> None:
    """Triage the desk and print the report."""
    desk, rules = sample_desk()
    result = triage(desk, rules, now=NOW)
    print(render_full(result))


if __name__ == "__main__":
    main()
