"""Marketplace settlement clawback.

A marketplace earns commission on every sale, holds seller funds until
a payout window opens, and collects payment-processing fees from the
buyer. Somewhere in that chain money goes missing: commission charged
at the wrong tier, a fee kept on a sale that was refunded, a payout
held past the deadline, a refund the platform never clawed back.

The money is already in the platform's hands. That is what makes this a
different problem from chasing a debtor -- the platform is working out
what it already has and never collected, or took and should not have.

This package works out which settlement lines leak money, what the best
recovery route is for each leak, and files it.
"""

from msc.engine import (
    assess,
    expected_commission,
    expected_processing_fee,
    filed_count,
    leak_count,
    leak_counts,
    net_amount,
    settled_revenue,
    tier_rate_for,
    total_costs,
    total_gross_leak,
    total_owed_to_sellers,
    total_recoverable,
    worst_severity,
)
from msc.model import (
    Book,
    Direction,
    Leak,
    LeakKind,
    LineKind,
    Order,
    OrderStatus,
    Policy,
    Route,
    Seller,
    SettlementLine,
    Severity,
    TierReassessment,
)
from msc.report import (
    render_book,
    render_leak,
    render_leaks,
    render_report,
)

__all__ = [
    "Book",
    "Direction",
    "Leak",
    "LeakKind",
    "LineKind",
    "Order",
    "OrderStatus",
    "Policy",
    "Route",
    "Seller",
    "Severity",
    "SettlementLine",
    "TierReassessment",
    "assess",
    "expected_commission",
    "expected_processing_fee",
    "filed_count",
    "leak_count",
    "leak_counts",
    "net_amount",
    "render_book",
    "render_leak",
    "render_leaks",
    "render_report",
    "settled_revenue",
    "tier_rate_for",
    "total_costs",
    "total_gross_leak",
    "total_owed_to_sellers",
    "total_recoverable",
    "worst_severity",
]
