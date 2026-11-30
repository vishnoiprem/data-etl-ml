"""Chargeback defence: decide which disputes to fight, and with what.

A cardholder disputes a transaction and the merchant gets a window to
answer. This package works out whether the dispute is worth defending,
what evidence the reason code demands, whether the pack is ready to file,
and how much time is left.
"""

from __future__ import annotations

from .engine import (
    REQUIRED_EVIDENCE,
    assess_dispute,
    assess_portfolio,
    file_evidence,
    required_evidence,
)
from .model import (
    Assessment,
    DefencePolicy,
    Dispute,
    DisputeReason,
    DisputeStatus,
    Evidence,
    EvidenceQuality,
    EvidenceType,
    Outcome,
    ReasonCode,
    business_days_between,
    today,
)
from .report import render_assessment, render_queue

__all__ = [
    "REQUIRED_EVIDENCE",
    "Assessment",
    "DefencePolicy",
    "Dispute",
    "DisputeReason",
    "DisputeStatus",
    "Evidence",
    "EvidenceQuality",
    "EvidenceType",
    "Outcome",
    "ReasonCode",
    "assess_dispute",
    "assess_portfolio",
    "business_days_between",
    "file_evidence",
    "render_assessment",
    "render_queue",
    "required_evidence",
    "today",
]
