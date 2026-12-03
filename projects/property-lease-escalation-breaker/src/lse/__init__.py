"""Property lease escalation breaker.

A business leases office or warehouse space. The lease says the rent
goes up on a schedule -- a fixed percentage, a fixed step amount, an
inflation index, or a "greater of" review. The landlord raises the
rent and the business pays what is invoiced.

Over a multi-year lease the two drift apart, and they drift apart in
more than one direction. This package works out what the rent should
be, what was invoiced, where the two disagree, and which way the
disagreement runs: an over-charge is money back, an under-charge is
money owed, and a schedule that is built wrongly is neither.
"""

from lse.engine import (
    assess,
    assess_lease,
    difference_counts,
    overcharged_count,
    total_overcharged,
    total_undercharged,
    undercharged_count,
    worst_severity,
)
from lse.model import (
    Book,
    ChargeKind,
    DifferenceKind,
    EscalationType,
    Finding,
    IndexPeriod,
    IndexReading,
    Invoice,
    Lease,
    LeaseAssessment,
    Policy,
    Severity,
    Verdict,
)
from lse.report import (
    render_book,
    render_lease,
    render_leases,
    render_report,
)

__all__ = [
    "Book",
    "ChargeKind",
    "DifferenceKind",
    "EscalationType",
    "Finding",
    "IndexPeriod",
    "IndexReading",
    "Invoice",
    "Lease",
    "LeaseAssessment",
    "Policy",
    "Severity",
    "Verdict",
    "assess",
    "assess_lease",
    "difference_counts",
    "overcharged_count",
    "render_book",
    "render_lease",
    "render_leases",
    "render_report",
    "total_overcharged",
    "total_undercharged",
    "undercharged_count",
    "worst_severity",
]
