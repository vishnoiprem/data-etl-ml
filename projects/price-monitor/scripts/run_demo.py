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


def main() -> int:
    changes, position, plan = run(
        LAST_MONTH,
        THIS_MONTH,
        OUR_PLANS,
        snapshot_date=SNAPSHOT_DATE,
        monthly_revenue=185_000,
        win_rate=0.28,
        our_share_of_market=0.18,
    )
    print(render_report(changes, position, plan, SNAPSHOT_DATE, OUR_PLANS))
    print(render_summary(position, plan))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
