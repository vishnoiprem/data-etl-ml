"""Assessing a candidate for a top AI role."""

from .engine import (
    Assessment,
    Bar,
    assess,
    evidence_summary,
    first_ninety_days,
)
from .model import (
    Candidate,
    Evidence,
    EvidenceKind,
    JudgementCall,
    RoleProfile,
)
from .report import (
    render_evidence,
    render_gaps,
    render_plan,
    render_reasons,
    render_role,
    render_summary,
)

__all__ = [
    "Assessment",
    "Bar",
    "Candidate",
    "Evidence",
    "EvidenceKind",
    "JudgementCall",
    "RoleProfile",
    "assess",
    "evidence_summary",
    "first_ninety_days",
    "render_evidence",
    "render_gaps",
    "render_plan",
    "render_reasons",
    "render_role",
    "render_summary",
]
