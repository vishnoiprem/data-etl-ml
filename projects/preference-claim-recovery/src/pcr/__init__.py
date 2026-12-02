"""Preference claim recovery.

A business with a trade agreement in force is entitled to a lower duty
rate on goods that qualify. It does not get that rate automatically: the
preference has to be claimed, and it has to be qualified.

This package finds the money that was overpaid because a preference that
was available was never claimed, and says whether it can be recovered.
"""

from __future__ import annotations

from pcr.engine import (
    assess,
    total_in_flight,
    total_over_declared,
    total_recoverable,
    total_under_declared,
    worst_severity,
)
from pcr.model import (
    SEVERITY_ORDER,
    Agreement,
    ClaimKind,
    Policy,
    Qualification,
    Recovery,
    Severity,
    Shipment,
    Status,
)
from pcr.report import (
    render_book,
    render_exposures,
    render_recovery,
    render_report,
)

__all__ = [
    "SEVERITY_ORDER",
    "Agreement",
    "ClaimKind",
    "Policy",
    "Qualification",
    "Recovery",
    "Severity",
    "Shipment",
    "Status",
    "assess",
    "render_book",
    "render_exposures",
    "render_recovery",
    "render_report",
    "total_in_flight",
    "total_over_declared",
    "total_recoverable",
    "total_under_declared",
    "worst_severity",
]
