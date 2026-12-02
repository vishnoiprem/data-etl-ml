"""Shared fixtures for the pricing calculator tests."""

from __future__ import annotations

import pathlib
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from saas_pricing_calculator import BusinessInputs, Tier  # noqa: E402


@pytest.fixture
def simple_tier() -> Tier:
    """A flat tier: $20/month, $1/month to serve."""
    return Tier(name="Basic", monthly_price=20.0, included_units=1, cost_per_unit=1.0)


@pytest.fixture
def simple_business(simple_tier: Tier) -> BusinessInputs:
    """A small, profitable business."""
    return BusinessInputs(
        tiers=(simple_tier,),
        customers_per_tier={"Basic": 100},
        units_per_customer={"Basic": 1},
        monthly_churn_rate=0.05,
        acquisition_cost=100.0,
        fixed_monthly_costs=1000.0,
        months=12,
    )
