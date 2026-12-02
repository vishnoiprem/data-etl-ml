"""Tariff classification exposure.

What is wrong with the tariff codes a business has been filing under,
and what a wrong code costs before the authority finds it.
"""

from __future__ import annotations

from crx.model import (
    Book,
    Classification,
    Policy,
    Product,
    ProductAssessment,
    Risk,
    RiskKind,
    Ruling,
    Severity,
)
from crx.engine import (
    MISSTATEMENT_RISKS,
    assess,
    risk_counts,
    total_exposure,
    total_overpaid,
    total_ruling_saving,
    total_underpaid,
    worst_severity,
)
from crx.report import render_book, render_product, render_products, render_report

__all__ = [
    "Book",
    "Classification",
    "MISSTATEMENT_RISKS",
    "Policy",
    "Product",
    "ProductAssessment",
    "Risk",
    "RiskKind",
    "Ruling",
    "Severity",
    "assess",
    "render_book",
    "render_product",
    "render_products",
    "render_report",
    "risk_counts",
    "total_exposure",
    "total_overpaid",
    "total_ruling_saving",
    "total_underpaid",
    "worst_severity",
]
