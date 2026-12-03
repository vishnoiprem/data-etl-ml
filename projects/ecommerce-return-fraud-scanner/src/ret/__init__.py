"""Ecommerce return fraud scanner.

An online retailer takes returns back. Most returns are honest. Some
are not, and the ways they are dishonest repeat often enough to be
worth looking for: a box that comes back empty, an item that was
already refunded, a replacement that comes straight back, a refund
paid to a card that did not pay for the order.

The cost of a return is not the refund. It is the money the goods
cost, less what came back, plus the handling, the shipping, and the
margin on the sale that was never made.

This package works out which returns are worth a person's time, which
customers are costing the business money, and what to do about each.
"""

from ret.engine import (
    assess,
    assess_customer,
    assess_customers,
    assess_return,
    blocked_count,
    flag_counts,
    repeat_offender_count,
    severity_for,
    suspicious_count,
    suspicious_net_cost,
    total_customer_cost,
    total_net_cost,
    worst_severity,
)
from ret.model import (
    Action,
    Book,
    Customer,
    CustomerAssessment,
    Flag,
    FlagFinding,
    ItemCondition,
    Order,
    OrderItem,
    Policy,
    Return,
    ReturnAssessment,
    ReturnItem,
    ReturnReason,
    Severity,
)
from ret.report import (
    render_book,
    render_customers,
    render_report,
    render_return,
    render_returns,
)

__all__ = [
    "Action",
    "Book",
    "Customer",
    "CustomerAssessment",
    "Flag",
    "FlagFinding",
    "ItemCondition",
    "Order",
    "OrderItem",
    "Policy",
    "Return",
    "ReturnAssessment",
    "ReturnItem",
    "ReturnReason",
    "Severity",
    "assess",
    "assess_customer",
    "assess_customers",
    "assess_return",
    "blocked_count",
    "flag_counts",
    "repeat_offender_count",
    "render_book",
    "render_customers",
    "render_report",
    "render_return",
    "render_returns",
    "severity_for",
    "suspicious_count",
    "suspicious_net_cost",
    "total_customer_cost",
    "total_net_cost",
    "worst_severity",
]
