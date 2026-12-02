"""Receivables collection prioritisation.

Works out which overdue invoices are worth chasing, in what order,
and for how much. The money a merchant can actually get back depends
as much on who owes it and how they have paid before as on how much
they owe.
"""

from .engine import build_plan, estimate, group_by_customer
from .model import (
    CollectionPlan,
    CollectionPolicy,
    Customer,
    Debt,
    DisputeStatus,
    PaymentBehaviour,
    RecoveryEstimate,
)
from .report import (
    render_customers,
    render_plan,
    render_plan_detail,
    render_skipped,
)

__all__ = [
    "CollectionPlan",
    "CollectionPolicy",
    "Customer",
    "Debt",
    "DisputeStatus",
    "PaymentBehaviour",
    "RecoveryEstimate",
    "build_plan",
    "estimate",
    "group_by_customer",
    "render_customers",
    "render_plan",
    "render_plan_detail",
    "render_skipped",
]
