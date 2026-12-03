"""Shared fixtures for the churn risk tests."""

from __future__ import annotations

import datetime as dt
import pathlib
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from churn_risk_scorer import Account, Segment, Signal  # noqa: E402

TODAY = dt.date(2026, 11, 30)


def make_account(
    account_id: str = "A-1",
    name: str = "Acme",
    segment: Segment = Segment.SMB,
    mrr: float = 1000.0,
    tenure_months: int = 12,
    seats: int = 10,
    active_seats: int = 10,
    signals: frozenset[Signal] = frozenset(),
    renewal_date: dt.date | None = None,
    health_score: float | None = None,
) -> Account:
    """Build an account for testing."""
    return Account(
        account_id=account_id,
        name=name,
        segment=segment,
        mrr=mrr,
        tenure_months=tenure_months,
        seats=seats,
        active_seats=active_seats,
        signals=signals,
        renewal_date=renewal_date,
        health_score=health_score,
    )


@pytest.fixture
def today() -> dt.date:
    """The fixed day the tests measure against."""
    return TODAY
