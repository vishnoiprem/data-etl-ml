"""Work out which rung of the dunning ladder to climb, and whether to
climb at all.

A dunning ladder is the sequence of steps a business takes to get an
overdue invoice paid: a reminder, then a call, then a formal letter,
then a collector, then court. Each step costs money and each step
makes the next one more likely to work.

There are two questions here, and the second one matters more than the
first. *Which rung* has an answer for every invoice. *Whether to
climb at all* does not, and the answer is often no.

The model holds what the business knows. The engine decides what to
do with it, and the reports say so in words.
"""

from __future__ import annotations

from .engine import (
    expected_recovery,
    plan_for,
    plan_portfolio,
    portfolio_summary,
    should_refer,
)
from .model import (
    EscalationPlan,
    Invoice,
    LadderStep,
    Outcome,
    Policy,
    StepKind,
    StepOutcome,
)
from .report import (
    render_ladder,
    render_plan,
    render_portfolio,
    render_summary,
)

__all__ = [
    "EscalationPlan",
    "Invoice",
    "LadderStep",
    "Outcome",
    "Policy",
    "StepKind",
    "StepOutcome",
    "expected_recovery",
    "plan_for",
    "plan_portfolio",
    "portfolio_summary",
    "render_ladder",
    "render_plan",
    "render_portfolio",
    "render_summary",
    "should_refer",
]
