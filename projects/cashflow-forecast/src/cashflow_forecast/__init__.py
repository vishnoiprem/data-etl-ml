"""A thirteen-week cash flow forecast that a treasurer can act on.

The package does four things:

- builds a rolling weekly cash position from expected movements
- projects it under three scenarios, so the downside is explicit
- scores the last forecast against what actually happened
- reports the weeks that break the minimum cash floor

The point of the minimum cash floor is that a business does not run
out of money in a straight line. It runs out of money on a Tuesday,
because three invoices landed on Monday and the payroll did not.
"""

from .engine import (
    ForecastResult,
    MatchResult,
    Scenario,
    Variance,
    WeekForecast,
    build_forecast,
    compute_variances,
    late_flows,
    match_actuals,
    match_result,
)
from .model import (
    ActualFlow,
    Bucket,
    Certainty,
    ExpectedFlow,
    FlowDirection,
    ForecastPolicy,
    OpeningPosition,
    Week,
    build_weeks,
    week_start,
)
from .report import (
    render_buckets,
    render_forecast,
    render_scenarios,
    render_variances,
    render_week,
)

__all__ = [
    "ActualFlow",
    "Bucket",
    "Certainty",
    "ExpectedFlow",
    "FlowDirection",
    "ForecastPolicy",
    "ForecastResult",
    "MatchResult",
    "OpeningPosition",
    "Scenario",
    "Variance",
    "Week",
    "WeekForecast",
    "build_forecast",
    "build_weeks",
    "compute_variances",
    "late_flows",
    "match_actuals",
    "match_result",
    "render_buckets",
    "render_forecast",
    "render_scenarios",
    "render_variances",
    "render_week",
    "week_start",
]
