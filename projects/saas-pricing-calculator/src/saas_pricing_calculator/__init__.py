"""
saas_pricing_calculator -- pricing and unit-economics modelling for SaaS.

Public API:
    Tier, BusinessInputs, PricingModel -- the data model.
    snapshot, project, find_price_for_target -- the arithmetic.
    analyse -- turns the arithmetic into advice.
    render_summary, render_findings, render_forecast, render_full -- output.
"""

from .model import (
    BusinessInputs,
    BusinessSnapshot,
    PricingModel,
    PriceTarget,
    Tier,
    TierEconomics,
    breakeven_customers,
    cac_payback_months,
    find_price_for_target,
    gross_profit_now,
    ltv,
    months_to_breakeven,
    project,
    scale_inputs,
    snapshot,
    tier_economics,
)
from .recommend import Finding, Recommendation, analyse
from .report import (
    render_findings,
    render_forecast,
    render_full,
    render_summary,
)

__all__ = [
    "BusinessInputs",
    "BusinessSnapshot",
    "PricingModel",
    "PriceTarget",
    "Tier",
    "TierEconomics",
    "Finding",
    "Recommendation",
    "analyse",
    "breakeven_customers",
    "cac_payback_months",
    "find_price_for_target",
    "gross_profit_now",
    "ltv",
    "months_to_breakeven",
    "project",
    "render_findings",
    "render_forecast",
    "render_full",
    "render_summary",
    "scale_inputs",
    "snapshot",
    "tier_economics",
]
