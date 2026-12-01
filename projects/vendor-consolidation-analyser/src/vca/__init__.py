"""Vendor consolidation analyser.

**Work out whether buying a category from fewer suppliers is cheaper,
and what stands in the way.**

The exported names are the whole interface.
"""

from .engine import (
    baseline_for,
    consolidate,
    effective_price,
    next_tier,
    options_for,
    plan,
    supplier_cost,
)
from .model import (
    Category,
    Consolidation,
    Option,
    Outcome,
    Plan,
    Policy,
    Supplier,
    Tier,
    TierBasis,
)
from .report import (
    render_consolidation,
    render_option,
    render_plan,
    render_report,
)

__all__ = [
    "Category",
    "Consolidation",
    "Option",
    "Outcome",
    "Plan",
    "Policy",
    "Supplier",
    "Tier",
    "TierBasis",
    "baseline_for",
    "consolidate",
    "effective_price",
    "next_tier",
    "options_for",
    "plan",
    "render_consolidation",
    "render_option",
    "render_plan",
    "render_report",
    "supplier_cost",
]
