"""
price_monitor -- watch what competitors charge, and say what to do.

The pipeline:

    two snapshots -> detected changes -> market position -> response plan

The response plan is the point. A monitor that says "they cut their
price" is a notification service. This one says what to do about it,
how much it is worth doing, and how sure it is.
"""

from .detect import NOISE_THRESHOLD, NOTABLE_PCT, detect_changes, is_notable
from .model import (
    ChangeType,
    MonitorResult,
    OurPlan,
    Plan,
    PriceChange,
    PricePoint,
    Segment,
    Severity,
)
from .pipeline import run
from .position import (
    MarketPosition,
    SegmentPosition,
    analyse,
    revenue_at_risk,
    segment_revenue_at_risk,
)
from .report import render_report, render_summary
from .respond import (
    ACTION_ADD_FEATURE,
    ACTION_HOLD,
    ACTION_IGNORE,
    ACTION_MATCH,
    ACTION_OPPORTUNITY,
    ACTION_REVIEW_PRICING,
    Recommendation,
    ResponsePlan,
    recommend,
)

__version__ = "0.1.0"

__all__ = [
    "ACTION_ADD_FEATURE",
    "ACTION_HOLD",
    "ACTION_IGNORE",
    "ACTION_MATCH",
    "ACTION_OPPORTUNITY",
    "ACTION_REVIEW_PRICING",
    "NOISE_THRESHOLD",
    "NOTABLE_PCT",
    "ChangeType",
    "MarketPosition",
    "MonitorResult",
    "OurPlan",
    "Plan",
    "PriceChange",
    "PricePoint",
    "Recommendation",
    "ResponsePlan",
    "Segment",
    "SegmentPosition",
    "Severity",
    "analyse",
    "detect_changes",
    "is_notable",
    "recommend",
    "render_report",
    "render_summary",
    "revenue_at_risk",
    "run",
    "segment_revenue_at_risk",
]
