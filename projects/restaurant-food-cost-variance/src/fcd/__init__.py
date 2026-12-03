"""Restaurant food cost variance.

A restaurant knows what a dish should cost to make and what it actually
cost. The gap between the two is money that leaked, and it leaks in
places you can name: an ingredient's price went up and the menu was
never re-costed, the kitchen over-ports, waste runs above the
allowance, a delivery was received but never counted in, the same thing
is bought from two suppliers at two prices, or a dish is sold for less
than it costs to make.

This package works out where the food cost went, and what to do about
it.
"""

from fcd.engine import (
    assess,
    assess_ingredient,
    assess_ingredients,
    assess_item,
    dormant_item_count,
    finding_counts,
    losing_item_count,
    missing_deliveries,
    total_recoverable,
    total_variance,
    worst_severity,
)
from fcd.model import (
    Action,
    Book,
    Finding,
    Ingredient,
    IngredientAssessment,
    ItemAssessment,
    MenuItem,
    Policy,
    Purchase,
    Recipe,
    RecipeLine,
    Sales,
    Severity,
    VarianceKind,
    Waste,
    WasteReason,
)
from fcd.report import (
    render_book,
    render_ingredient,
    render_ingredients,
    render_item,
    render_items,
    render_report,
)

__all__ = [
    "Action",
    "Book",
    "Finding",
    "Ingredient",
    "IngredientAssessment",
    "ItemAssessment",
    "MenuItem",
    "Policy",
    "Purchase",
    "Recipe",
    "RecipeLine",
    "Sales",
    "Severity",
    "VarianceKind",
    "Waste",
    "WasteReason",
    "assess",
    "assess_ingredient",
    "assess_ingredients",
    "assess_item",
    "dormant_item_count",
    "finding_counts",
    "losing_item_count",
    "missing_deliveries",
    "render_book",
    "render_ingredient",
    "render_ingredients",
    "render_item",
    "render_items",
    "render_report",
    "total_recoverable",
    "total_variance",
    "worst_severity",
]
