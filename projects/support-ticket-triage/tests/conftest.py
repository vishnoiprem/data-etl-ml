"""Shared fixtures for the support triage tests."""

from __future__ import annotations

import datetime as dt
import pathlib
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from support_ticket_triage import Desk, RoutingRule, Ticket, TicketStatus  # noqa: E402

NOW = dt.datetime(2026, 11, 30, 10, 0)


@pytest.fixture
def now() -> dt.datetime:
    """The fixed moment the tests measure against."""
    return NOW


def make_ticket(
    ticket_id: str = "T-1",
    subject: str = "Something is wrong",
    body: str = "",
    customer: str = "Acme",
    tier: str = "standard",
    hours_old: float = 1.0,
    affected_users: int = 1,
    revenue_at_risk: float = 0.0,
    status: TicketStatus = TicketStatus.NEW,
) -> Ticket:
    """Build a ticket relative to NOW."""
    return Ticket(
        ticket_id=ticket_id,
        subject=subject,
        body=body,
        customer=customer,
        account_tier=tier,
        created_at=NOW - dt.timedelta(hours=hours_old),
        affected_users=affected_users,
        revenue_at_risk=revenue_at_risk,
        status=status,
    )


@pytest.fixture
def desk_factory():
    """Build a desk from a list of tickets."""
    def _build(tickets, **kwargs):
        return Desk(tickets=list(tickets), **kwargs)
    return _build
