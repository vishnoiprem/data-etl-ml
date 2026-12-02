"""Bill of lading discrepancy checking.

The documents of a shipment have to agree with each other. When they
do not, the cargo does not clear and the bank does not pay. This tool
reads the documents and says which differences are discrepancies, what
each one does, and who has to fix it.
"""

from bld.engine import (
    assess,
    assess_discrepancy,
    amount_at_stake,
    blocking_payment,
    differences_that_are_not_discrepancies,
    find_discrepancies,
    holding_discrepancies,
    real_discrepancies,
    total_at_stake,
    total_to_amend,
    worst_severity,
)
from bld.model import (
    Discrepancy,
    DiscrepancyAssessment,
    DocumentKind,
    Effect,
    FieldKind,
    Policy,
    Resolution,
    Rules,
    Severity,
    Shipment,
    Value,
)
from bld.report import render_report

__all__ = [
    "Discrepancy",
    "DiscrepancyAssessment",
    "DocumentKind",
    "Effect",
    "FieldKind",
    "Policy",
    "Resolution",
    "Rules",
    "Severity",
    "Shipment",
    "Value",
    "assess",
    "assess_discrepancy",
    "amount_at_stake",
    "blocking_payment",
    "differences_that_are_not_discrepancies",
    "find_discrepancies",
    "holding_discrepancies",
    "real_discrepancies",
    "render_report",
    "total_at_stake",
    "total_to_amend",
    "worst_severity",
]
