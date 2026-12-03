"""Shared fixtures for the price monitor tests."""

from __future__ import annotations

import datetime as dt

import pytest

from price_monitor import OurPlan, PricePoint, Segment


@pytest.fixture
def our_plans() -> list[OurPlan]:
    """Our own plans."""
    return [
        OurPlan(
            plan_name="Growth",
            segment=Segment.MID_MARKET,
            price=249,
            annual_price=2_490,
            seats_included=25,
            features=frozenset({"sso", "audit_log", "api_access", "support_24_7"}),
        ),
        OurPlan(
            plan_name="Starter",
            segment=Segment.SMB,
            price=49,
            annual_price=490,
            seats_included=5,
            features=frozenset({"api_access", "email_support"}),
        ),
    ]


@pytest.fixture
def market() -> list[PricePoint]:
    """A snapshot of the market."""
    return [
        PricePoint(
            competitor="Dataflow",
            plan_name="Team",
            segment=Segment.MID_MARKET,
            price=199,
            features=frozenset({"sso", "api_access", "email_support"}),
        ),
        PricePoint(
            competitor="Metrik",
            plan_name="Business",
            segment=Segment.MID_MARKET,
            price=299,
            features=frozenset({"sso", "audit_log", "api_access"}),
        ),
        PricePoint(
            competitor="Dataflow",
            plan_name="Lite",
            segment=Segment.SMB,
            price=39,
            features=frozenset({"api_access"}),
        ),
    ]


@pytest.fixture
def snapshot_date() -> dt.date:
    """The date the snapshot was taken."""
    return dt.date(2026, 11, 30)
