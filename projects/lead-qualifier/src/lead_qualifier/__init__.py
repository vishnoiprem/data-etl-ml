"""
lead_qualifier -- decide which leads are worth a salesperson's time.

The pipeline:

    leads -> score (fit + intent) -> action -> pipeline value

Fit and intent are scored separately and both must clear a threshold
before a lead is contacted. The score orders the queue; the action
decides who gets called.
"""

from .action import (
    ACTION_CONTACT_NOW,
    ACTION_CONTACT_SOON,
    ACTION_DROP,
    ACTION_LEAVE_ALONE,
    ACTION_NURTURE,
    LeadAdvisor,
    build_actions,
    summarise,
)
from .model import (
    Action,
    CompanySize,
    Disqualifier,
    FitProfile,
    FitSignal,
    IntentSignal,
    Lead,
    QualificationResult,
    ScoreBreakdown,
    ScoringWeights,
)
from .pipeline import run
from .report import render_detail, render_report
from .score import band, default_weights, score_all, score_lead

__version__ = "0.1.0"

__all__ = [
    "ACTION_CONTACT_NOW",
    "ACTION_CONTACT_SOON",
    "ACTION_DROP",
    "ACTION_LEAVE_ALONE",
    "ACTION_NURTURE",
    "Action",
    "CompanySize",
    "Disqualifier",
    "FitProfile",
    "FitSignal",
    "IntentSignal",
    "Lead",
    "LeadAdvisor",
    "QualificationResult",
    "ScoreBreakdown",
    "ScoringWeights",
    "band",
    "build_actions",
    "default_weights",
    "render_detail",
    "render_report",
    "run",
    "score_all",
    "score_lead",
    "summarise",
]
