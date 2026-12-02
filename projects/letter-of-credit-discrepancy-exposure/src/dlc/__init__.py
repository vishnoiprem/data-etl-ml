"""Letter of credit discrepancy exposure.

An importer pays for goods by letter of credit. The bank checks the
documents against the terms of the credit before it pays, and if the
documents do not match the credit it says so. When the bank says so,
the importer either gets the discrepancy waived or pays the goods
straight away, and paying straight away is not free.

This package works out what the bank will notice, what can be waved
through, what cannot, and which of the two ways out is the cheaper one.
"""

from dlc.engine import (
    assess,
    assess_presentation,
    discrepancy_counts,
    open_credit_count,
    total_exposure,
    total_waiver_cost,
    worst_severity,
)
from dlc.model import (
    Book,
    Credit,
    CreditAssessment,
    Discrepancy,
    DiscrepancyKind,
    DocumentKind,
    Policy,
    Presentation,
    PresentedDocument,
    Resolution,
    Severity,
    Waivable,
)
from dlc.report import (
    render_book,
    render_credit,
    render_credits,
    render_report,
)

__all__ = [
    "Book",
    "Credit",
    "CreditAssessment",
    "Discrepancy",
    "DiscrepancyKind",
    "DocumentKind",
    "Policy",
    "Presentation",
    "PresentedDocument",
    "Resolution",
    "Severity",
    "Waivable",
    "assess",
    "assess_presentation",
    "discrepancy_counts",
    "open_credit_count",
    "render_book",
    "render_credit",
    "render_credits",
    "render_report",
    "total_exposure",
    "total_waiver_cost",
    "worst_severity",
]
