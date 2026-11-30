"""
pipeline.py -- run the whole monitoring job.
"""

from __future__ import annotations

import datetime as dt

from .detect import NOISE_THRESHOLD, detect_changes, is_notable
from .model import OurPlan, PricePoint
from .position import MarketPosition, analyse
from .respond import ResponsePlan, recommend


def run(
    previous: list[PricePoint],
    current: list[PricePoint],
    our_plans: list[OurPlan],
    snapshot_date: dt.date | None = None,
    monthly_revenue: float = 0.0,
    win_rate: float = 0.0,
    our_share_of_market: float = 1.0,
    noise_threshold: float = NOISE_THRESHOLD,
) -> tuple[list, MarketPosition, ResponsePlan]:
    """Compare two snapshots and say what to do.

    Returns the changes, where we stand, and what to do about it.
    """
    changes = detect_changes(previous, current, observed_on=snapshot_date, noise_threshold=noise_threshold)
    position = analyse(our_plans, current)
    plan = recommend(
        changes,
        position,
        {p.segment: p for p in our_plans},
        monthly_revenue=monthly_revenue,
        win_rate=win_rate,
        our_share_of_market=our_share_of_market,
    )
    return changes, position, plan
