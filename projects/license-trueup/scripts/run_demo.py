#!/usr/bin/env python3
"""Run the true-up demo.

Five accounts, each a different trap. Read the output critically: the
point of the demo is not that it runs, but that it says something true
about what a true-up is worth.
"""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from license_trueup import (  # noqa: E402
    Account,
    BillingBasis,
    Commitment,
    Policy,
    PriceBand,
    TrueUpKind,
    Usage,
    UsageSource,
    judge_portfolio,
)
from license_trueup.report import (  # noqa: E402
    render_account,
    render_account_list,
    render_summary,
)


def northgate() -> tuple[Account, Usage]:
    """The plain case: a per-seat customer, a small overage, billed."""
    account = Account(
        account_id="A-1001",
        name="Northgate Foods",
        segment="mid-market",
        billing_basis=BillingBasis.PER_SEAT,
        commitment=Commitment(
            seats=100,
            price_per_seat=Decimal("50"),
            term_months=12,
            term_value=Decimal("60000"),
            committed_from="2026-01-01",
            true_up_window_days=30,
            grace_seats=5,
        ),
        churn_probability=Decimal("0.15"),
    )
    usage = Usage(
        period_end="2026-12-31",
        active_seats=110,
        peak_seats=108,
        source=UsageSource.ACTIVITY,
        confidence=Decimal("0.95"),
    )
    return account, usage


def halcyon() -> tuple[Account, Usage]:
    """The login-count trap: the count is inflated by sign-ins."""
    account = Account(
        account_id="A-1002",
        name="Halcyon Foods",
        segment="enterprise",
        billing_basis=BillingBasis.PER_SEAT,
        commitment=Commitment(
            seats=200,
            price_per_seat=Decimal("80"),
            term_months=12,
            term_value=Decimal("192000"),
            committed_from="2026-01-01",
            true_up_window_days=30,
            grace_seats=10,
        ),
        churn_probability=Decimal("0.25"),
    )
    usage = Usage(
        period_end="2026-12-31",
        active_seats=260,
        peak_seats=240,
        source=UsageSource.LOGIN,
        confidence=Decimal("0.80"),
    )
    return account, usage


def bright() -> tuple[Account, Usage]:
    """The flat-licence trap: the customer bought a product, not seats."""
    account = Account(
        account_id="A-1003",
        name="Bright & Co",
        segment="smb",
        billing_basis=BillingBasis.FLAT,
        commitment=Commitment(
            seats=0,
            price_per_seat=Decimal("0"),
            term_months=12,
            term_value=Decimal("24000"),
            committed_from="2026-01-01",
            true_up_window_days=30,
        ),
        churn_probability=Decimal("0.05"),
    )
    usage = Usage(
        period_end="2026-12-31",
        active_seats=45,
        peak_seats=40,
        source=UsageSource.ACTIVITY,
        confidence=Decimal("0.98"),
    )
    return account, usage


def meridian() -> tuple[Account, Usage]:
    """The churn trap: the overage is smaller than the customer is worth."""
    account = Account(
        account_id="A-1004",
        name="Meridian Freight",
        segment="enterprise",
        billing_basis=BillingBasis.PER_SEAT,
        commitment=Commitment(
            seats=300,
            price_per_seat=Decimal("100"),
            term_months=12,
            term_value=Decimal("360000"),
            committed_from="2026-01-01",
            true_up_window_days=30,
            grace_seats=0,
        ),
        churn_probability=Decimal("0.60"),
    )
    usage = Usage(
        period_end="2026-12-31",
        active_seats=315,
        peak_seats=310,
        source=UsageSource.ACTIVITY,
        confidence=Decimal("0.95"),
    )
    return account, usage


def cobalt() -> tuple[Account, Usage]:
    """The window trap: the true-up can no longer be invoiced."""
    account = Account(
        account_id="A-1005",
        name="Cobalt Health",
        segment="enterprise",
        billing_basis=BillingBasis.BANDED,
        price_bands=(
            PriceBand(upto=100, price_per_seat=Decimal("40")),
            PriceBand(upto=200, price_per_seat=Decimal("60")),
            PriceBand(upto=400, price_per_seat=Decimal("90")),
        ),
        commitment=Commitment(
            seats=150,
            price_per_seat=Decimal("60"),
            term_months=12,
            term_value=Decimal("108000"),
            committed_from="2025-07-01",
            true_up_window_days=30,
        ),
        churn_probability=Decimal("0.20"),
    )
    usage = Usage(
        period_end="2025-12-31",
        active_seats=280,
        peak_seats=265,
        source=UsageSource.CUSTOMER_REPORTED,
        confidence=Decimal("0.92"),
        reported_seats=280,
    )
    return account, usage


def main() -> int:
    policy = Policy(
        true_up_kind=TrueUpKind.INVOICE,
        overage_multiplier=Decimal("1.5"),
        discount_multiplier=Decimal("1"),
        minimum_churn_worth=Decimal("500"),
        max_overage_share=Decimal("0.25"),
        dispute_threshold=Decimal("20000"),
        max_confidence=Decimal("0.90"),
    )

    pairs = [northgate(), halcyon(), bright(), meridian(), cobalt()]
    accounts = [account for account, _ in pairs]
    usages = {account.account_id: usage for account, usage in pairs}

    # The decision is being made on this day. Cobalt's period ended
    # long enough ago that its window has closed; everybody else's is
    # still open.
    as_of = "2026-12-15"
    portfolio = judge_portfolio(accounts, usages, policy, as_of)

    positions = list(portfolio.positions)
    for position in positions:
        print(render_account(position))

    print(render_account_list(tuple(positions)))
    print(render_summary(portfolio))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
