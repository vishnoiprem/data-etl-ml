#!/usr/bin/env python3
"""
run_demo.py -- compare two price snapshots and say what to do.

Run it:

    python scripts/run_demo.py
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from price_monitor import (  # noqa: E402
    OurPlan,
    PricePoint,
    Segment,
    render_report,
    render_summary,
    run,
)

SNAPSHOT_DATE = dt.date(2026, 11, 30)

OUR_PLANS = [
    OurPlan(
        plan_name="Growth",
        segment=Segment.MID_MARKET,
        price=249,
        annual_price=2_490,
        seats_included=25,
        features=frozenset({"sso", "audit_log", "api_access", "support_24_7"}),
    ),
    OurPlan(
        plan_name="Starter",
        segment=Segment.SMB,
        price=49,
        annual_price=490,
        seats_included=5,
        features=frozenset({"api_access", "email_support"}),
    ),
]

LAST_MONTH = [
    PricePoint(
        competitor="Dataflow",
        plan_name="Team",
        segment=Segment.MID_MARKET,
        price=199,
        seats_included=20,
        features=frozenset({"sso", "api_access", "email_support"}),
        observed_on=dt.date(2026, 10, 31),
    ),
    PricePoint(
        competitor="Dataflow",
        plan_name="Lite",
        segment=Segment.SMB,
        price=39,
        seats_included=5,
        features=frozenset({"api_access"}),
        observed_on=dt.date(2026, 10, 31),
    ),
    PricePoint(
        competitor="Metrik",
        plan_name="Business",
        segment=Segment.MID_MARKET,
        price=299,
        seats_included=40,
        features=frozenset({"sso", "audit_log", "api_access", "support_24_7", "dedicated"}),
        observed_on=dt.date(2026, 10, 31),
    ),
    PricePoint(
        competitor="Metrik",
        plan_name="Starter",
        segment=Segment.SMB,
        price=59,
        seats_included=5,
        features=frozenset({"api_access", "email_support"}),
        observed_on=dt.date(2026, 10, 31),
    ),
    PricePoint(
        competitor="Loopware",
        plan_name="Pro",
        segment=Segment.ENTERPRISE,
        price=899,
        seats_included=100,
        features=frozenset({"sso", "audit_log", "api_access", "support_24_7", "dedicated"}),
        observed_on=dt.date(2026, 10, 31),
    ),
]

THIS_MONTH = [
    PricePoint(
        competitor="Dataflow",
        plan_name="Team",
        segment=Segment.MID_MARKET,
        price=149,
        seats_included=20,
        features=frozenset({"sso", "api_access", "email_support"}),
        observed_on=SNAPSHOT_DATE,
    ),
    PricePoint(
        competitor="Dataflow",
        plan_name="Lite",
        segment=Segment.SMB,
        price=39,
        seats_included=5,
        features=frozenset({"api_access"}),
        observed_on=SNAPSHOT_DATE,
    ),
    PricePoint(
        competitor="Metrik",
        plan_name="Business",
        segment=Segment.MID_MARKET,
        price=299,
        seats_included=40,
        features=frozenset({"sso", "audit_log", "api_access", "support_24_7", "dedicated"}),
        observed_on=SNAPSHOT_DATE,
    ),
    PricePoint(
        competitor="Metrik",
        plan_name="Starter",
        segment=Segment.SMB,
        price=89,
        seats_included=10,
        features=frozenset({"api_access", "email_support"}),
        observed_on=SNAPSHOT_DATE,
    ),
    PricePoint(
        competitor="Loopware",
        plan_name="Pro",
        segment=Segment.ENTERPRISE,
        price=899,
        seats_included=100,
        features=frozenset({"sso", "audit_log", "api_access", "support_24_7", "dedicated"}),
        observed_on=SNAPSHOT_DATE,
    ),
    PricePoint(
        competitor="Loopware",
        plan_name="Pro (new)",
        segment=Segment.MID_MARKET,
        price=179,
        seats_included=15,
        features=frozenset({"sso", "api_access"}),
        observed_on=SNAPSHOT_DATE,
    ),
    PricePoint(
        competitor="Metrik",
        plan_name="Enterprise",
        segment=Segment.ENTERPRISE,
        price=1_199,
        seats_included=200,
        features=frozenset({"sso", "audit_log", "api_access", "support_24_7", "dedicated"}),
        observed_on=SNAPSHOT_DATE,
    ),
]

# What we earn in each segment, per month.
#
# This is a fact about the business, and the tool cannot work it out
# from the price list. It used to divide the book's revenue evenly
# between the segments, which assumes every segment is worth the same
# -- and that is off by 279% in the case where the segment carrying the
# book has a small price gap and the segment with the large gap carries
# almost none.
#
# SMB is the bulk of the book at a $49 price, mid-market is a third of
# it at $249, and enterprise is a slice we are not in yet.
REVENUE_BY_SEGMENT = {
    Segment.SMB: 96_000.0,
    Segment.MID_MARKET: 72_000.0,
    Segment.ENTERPRISE: 17_000.0,
}


def main() -> int:
    changes, position, plan = run(
        LAST_MONTH,
        THIS_MONTH,
        OUR_PLANS,
        snapshot_date=SNAPSHOT_DATE,
        revenue_by_segment=REVENUE_BY_SEGMENT,
        win_rate=0.28,
        our_share_of_market=0.18,
    )
    print(render_report(changes, position, plan, SNAPSHOT_DATE, OUR_PLANS))
    print(render_summary(position, plan))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
