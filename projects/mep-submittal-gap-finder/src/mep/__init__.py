"""MEP submittal gap finder.

A medical practice charges for work done in the clinic and then sends
claims to the insurers. Between the charge and the claim, money goes
missing: work performed and coded but never submitted, claims
submitted without the paperwork the payer demands, claims submitted
after the payer's timely filing limit, and charges booked against the
wrong payer.

An insurer only tells you about a claim it has seen. A charge that
was never turned into a claim is money the practice will never know it
is owed, and a charge filed after the limit is money the practice
will never see at all.

This package works out which charges will never be paid, what they are
worth, and what to do about each one.
"""

from mep.engine import (
    assess,
    assess_charge,
    broken_count,
    clean_count,
    gap_counts,
    patient_charge_count,
    patient_totals,
    total_at_stake,
    total_recoverable,
    total_recovery_cost,
    total_unrecoverable,
    worst_severity,
)
from mep.model import (
    Action,
    Book,
    Charge,
    ChargeAssessment,
    Claim,
    ClaimLine,
    DocumentKind,
    Gap,
    GapKind,
    Patient,
    Payer,
    Policy,
    Recoverability,
    Severity,
)
from mep.report import (
    render_book,
    render_charge,
    render_charges,
    render_patients,
    render_report,
)

__all__ = [
    "Action",
    "Book",
    "Charge",
    "ChargeAssessment",
    "Claim",
    "ClaimLine",
    "DocumentKind",
    "Gap",
    "GapKind",
    "Patient",
    "Payer",
    "Policy",
    "Recoverability",
    "Severity",
    "assess",
    "assess_charge",
    "broken_count",
    "clean_count",
    "gap_counts",
    "patient_charge_count",
    "patient_totals",
    "render_book",
    "render_charge",
    "render_charges",
    "render_patients",
    "render_report",
    "total_at_stake",
    "total_recoverable",
    "total_recovery_cost",
    "total_unrecoverable",
    "worst_severity",
]
