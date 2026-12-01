"""
churn_risk_scorer -- find the accounts about to leave, and say what to do.

Public API:
    Account, Signal, Segment, ChurnScore -- the data model.
    score_account, score_all, band_for -- the scoring.
    recommend_actions, build_portfolio, ChurnPortfolio -- the decisions.
    render_summary, render_scores, render_actions, render_reasons -- output.
"""

from .intervene import (
    CHEAPEST_TOUCH,
    INTERVENTION_EFFORT_HOURS,
    INTERVENTION_MIN_REVENUE,
    INTERVENTION_SUCCESS_RATE,
    ChurnPortfolio,
    RecommendedAction,
    build_portfolio,
    recommend_actions,
)
from .model import (
    EXPLICIT_INTENT_SIGNALS,
    SIGNAL_WEIGHTS,
    Account,
    ChurnScore,
    Segment,
    Signal,
)
from .report import (
    render_actions,
    render_full,
    render_reasons,
    render_scores,
    render_summary,
)
from .score import BANDS, BASE_RISK_SCORE, band_for, score_account, score_all

__all__ = [
    "Account",
    "BANDS",
    "BASE_RISK_SCORE",
    "CHEAPEST_TOUCH",
    "ChurnPortfolio",
    "ChurnScore",
    "EXPLICIT_INTENT_SIGNALS",
    "INTERVENTION_EFFORT_HOURS",
    "INTERVENTION_MIN_REVENUE",
    "INTERVENTION_SUCCESS_RATE",
    "RecommendedAction",
    "SIGNAL_WEIGHTS",
    "Segment",
    "Signal",
    "band_for",
    "build_portfolio",
    "render_actions",
    "render_full",
    "render_reasons",
    "render_scores",
    "render_summary",
    "recommend_actions",
    "score_account",
    "score_all",
]
