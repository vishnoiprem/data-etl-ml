"""Contract exit calculator.

Whether a business should get out of a contract it does not want, what
leaving costs, what staying costs, and whether there is even a way out.
"""

from .engine import (
    days_to_expiry,
    earliest_exit_date,
    months_remaining,
    notice_for,
    options_for,
    penalty_for,
    plan,
    sunk_cost_for,
    stay_cost_for,
    verdict_for,
)
from .model import (
    Alternative,
    Contract,
    ExitOption,
    ExitVerdict,
    Outcome,
    Plan,
    Policy,
    Replacement,
)
from .report import render_option, render_plan, render_report, render_verdict

__all__ = [
    "Alternative",
    "Contract",
    "ExitOption",
    "ExitVerdict",
    "Outcome",
    "Plan",
    "Policy",
    "Replacement",
    "days_to_expiry",
    "earliest_exit_date",
    "months_remaining",
    "notice_for",
    "options_for",
    "penalty_for",
    "plan",
    "render_option",
    "render_plan",
    "render_report",
    "render_verdict",
    "sunk_cost_for",
    "stay_cost_for",
    "verdict_for",
]
