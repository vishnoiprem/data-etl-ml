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
    revenue_by_segment: dict | None = None,
    win_rate: float = 0.0,
    our_share_of_market: float = 1.0,
    noise_threshold: float = NOISE_THRESHOLD,
) -> tuple[list, MarketPosition, ResponsePlan]:
    """Compare two snapshots and say what to do.

    Returns the changes, where we stand, and what to do about it.

    ``revenue_by_segment`` is what we earn in each segment. It is
    per segment and not a total for the book, because the book cannot
    be split without guessing, and the guess is wrong by up to 279%.
    """
    changes = detect_changes(
        previous,
        current,
        observed_on=snapshot_date,
        noise_threshold=noise_threshold,
    )
    position = analyse(our_plans, current)
    plan = recommend(
        changes,
        position,
        {p.segment: p for p in our_plans},
        revenue_by_segment=revenue_by_segment,
        win_rate=win_rate,
        our_share_of_market=our_share_of_market,
    )
    return changes, position, plan
