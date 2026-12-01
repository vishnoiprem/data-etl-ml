"""Supplier payment terms negotiator.

Which supplier is worth a phone call, and what would the call be worth?

The tool prices each supplier's terms against the business's own
payment cycle, benchmarks them against what the business's money
costs, and says which negotiations would be worth real money a year.
"""

from __future__ import annotations

from .engine import (
    DAYS_IN_YEAR,
    annual_value_of_terms,
    cost_of_money_for,
    credit_against_cycle,
    negotiate,
    plan,
    portfolio_summary,
    saving_from,
    supplier_credit_rate,
)
from .model import (
    Funding,
    Negotiation,
    NegotiationPlan,
    Outcome,
    Policy,
    SupplierTerms,
    Target,
    Terms,
)
from .report import (
    render_plan,
    render_summary,
    render_supplier,
)

__all__ = [
    "DAYS_IN_YEAR",
    "Funding",
    "Negotiation",
    "NegotiationPlan",
    "Outcome",
    "Policy",
    "SupplierTerms",
    "Target",
    "Terms",
    "annual_value_of_terms",
    "cost_of_money_for",
    "credit_against_cycle",
    "negotiate",
    "plan",
    "portfolio_summary",
    "render_plan",
    "render_summary",
    "render_supplier",
    "saving_from",
    "supplier_credit_rate",
]
