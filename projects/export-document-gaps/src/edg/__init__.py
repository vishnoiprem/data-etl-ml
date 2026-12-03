"""Export document gaps.

What is wrong with the paperwork behind an export, and what it is
worth fixing before the claim is filed.
"""

from __future__ import annotations

from edg.model import (
    Document,
    DocumentKind,
    DocumentStatus,
    Gap,
    GapKind,
    Import,
    Policy,
    Severity,
    Shipment,
    ShipmentAssessment,
)
from edg.engine import (
    REFUSAL_GAPS,
    UNFIXABLE_GAPS,
    assess,
    gap_counts,
    total_at_stake,
    total_awaiting_work,
    total_blocked,
    total_recoverable,
    worst_severity,
)
from edg.report import render_book, render_report, render_shipment, render_shipments

__all__ = [
    "Document",
    "DocumentKind",
    "DocumentStatus",
    "Gap",
    "GapKind",
    "Import",
    "Policy",
    "REFUSAL_GAPS",
    "Severity",
    "Shipment",
    "ShipmentAssessment",
    "UNFIXABLE_GAPS",
    "assess",
    "gap_counts",
    "render_book",
    "render_report",
    "render_shipment",
    "render_shipments",
    "total_at_stake",
    "total_awaiting_work",
    "total_blocked",
    "total_recoverable",
    "worst_severity",
]
