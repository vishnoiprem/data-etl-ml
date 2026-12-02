"""
proposal_generator -- scope a project into a price you can defend.

Public API:
    Proposal, Milestone, Task, RateCard -- the data model.
    estimate, Estimate, Finding -- the analysis.
    render_proposal, render_scope, render_internal -- the documents.
"""

from .estimate import Estimate, Finding, estimate
from .model import (
    Milestone,
    PricingModel,
    Proposal,
    RateCard,
    Task,
    TaskStatus,
)
from .render import render_internal, render_proposal, render_scope

__all__ = [
    "Estimate",
    "Finding",
    "Milestone",
    "PricingModel",
    "Proposal",
    "RateCard",
    "Task",
    "TaskStatus",
    "estimate",
    "render_internal",
    "render_proposal",
    "render_scope",
]
