"""
pipeline.py -- run the whole qualification job.
"""

from __future__ import annotations

from .action import build_actions, summarise
from .model import FitProfile, Lead, QualificationResult, ScoringWeights
from .score import score_all


def run(
    leads: list[Lead],
    profile: FitProfile,
    weights: ScoringWeights | None = None,
) -> QualificationResult:
    """Qualify every lead and decide what to do about each one."""
    scores = score_all(leads, profile, weights)
    actions = build_actions(leads, profile, weights)
    total, weighted, disqualified = summarise(leads, actions, scores)

    return QualificationResult(
        scores=scores,
        actions=actions,
        total_pipeline=total,
        weighted_pipeline=weighted,
        disqualified=disqualified,
    )
