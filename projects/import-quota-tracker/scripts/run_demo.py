#!/usr/bin/env python3
"""Run the quota tracker over a set of quotas and a book of trade.

The lines below are chosen to exercise the rules that are easy to get
wrong:

- a quota that is mostly used by **other people**, so the headroom
  for this business is small even though the quota looks half empty;
- a quota that has **already been breached**;
- a **tariff-rate quota**, where goods over the cap can still be
  imported at the ordinary rate, so it costs money rather than
  stopping trade;
- a quota measured in **value** rather than in units;
- a quota whose period has **ended**; and
- a quota with plenty of room, so the report has to say when there is
  nothing to do.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from qta import (  # noqa: E402
    Consumption,
    Forecast,
    Measure,
    Policy,
    Quota,
    QuotaKind,
    QuotaLine,
    assess,
)
from qta.report import render_report  # noqa: E402

AS_OF = date(2026, 6, 30)
PERIOD_START = date(2026, 1, 1)
PERIOD_END = date(2026, 12, 31)

POLICY = Policy(
    watch_threshold=0.80,
    tight_threshold=0.95,
    notice_days=30,
)


def quota(
    quota_id: str,
    description: str,
    limit: float,
    used_by_all: float,
    tariff_code: str = "",
    origin_country: str = "",
    kind: QuotaKind = QuotaKind.ABSOLUTE,
    measure: Measure = Measure.UNITS,
    period_start: date = PERIOD_START,
    period_end: date = PERIOD_END,
) -> Quota:
    """A quota."""
    return Quota(
        quota_id=quota_id,
        description=description,
        tariff_code=tariff_code,
        origin_country=origin_country,
        kind=kind,
        measure=measure,
        limit=limit,
        used_by_all=used_by_all,
        period_start=period_start,
        period_end=period_end,
    )


def line(
    quota: Quota,
    consumed: float,
    forecast_quantity: float = 0.0,
    forecast_value: float = 0.0,
    consumptions: tuple[Consumption, ...] = (),
    note: str = "",
) -> QuotaLine:
    """What the business has done against a quota."""
    forecast = None
    if forecast_quantity or forecast_value:
        forecast = Forecast(
            quota_id=quota.quota_id,
            quantity=forecast_quantity,
            value=forecast_value,
        )
    return QuotaLine(
        quota=quota,
        consumed=consumed,
        consumptions=consumptions,
        forecast=forecast,
        as_of=AS_OF,
        note=note,
    )


QUOTAS = (
    # Most of this quota has been taken by other importers. The quota
    # itself looks half empty, but only a small part of what is left
    # is available to this business.
    line(
        quota=quota(
            "Q-1001",
            "frozen concentrated orange juice",
            limit=10_000.0,
            used_by_all=6_400.0,
            tariff_code="2009.11",
            origin_country="Brazil",
        ),
        consumed=2_200.0,
        forecast_quantity=2_600.0,
        consumptions=(
            Consumption("Q-1001", 400.0, date(2026, 2, 14)),
            Consumption("Q-1001", 600.0, date(2026, 3, 30)),
            Consumption("Q-1001", 700.0, date(2026, 5, 8)),
            Consumption("Q-1001", 500.0, date(2026, 6, 22)),
        ),
        note="our orange juice programme",
    ),
    # The business has already gone over the cap on this one.
    line(
        quota=quota(
            "Q-1002",
            "certain steel butt weld fittings",
            limit=1_200.0,
            used_by_all=900.0,
            tariff_code="7307.29",
            origin_country="Korea",
        ),
        consumed=1_350.0,
        forecast_quantity=400.0,
        consumptions=(
            Consumption("Q-1002", 500.0, date(2026, 4, 2)),
            Consumption("Q-1002", 600.0, date(2026, 5, 19)),
            Consumption("Q-1002", 250.0, date(2026, 6, 11)),
        ),
        note="the fittings we build frames with",
    ),
    # A tariff-rate quota. The goods over the cap can still be
    # imported, at the ordinary rate.
    line(
        quota=quota(
            "Q-1003",
            "Thai Hom Mali rice at the preferential rate",
            limit=5_000.0,
            used_by_all=4_200.0,
            tariff_code="1006.30",
            origin_country="Thailand",
            kind=QuotaKind.TARIFF_RATE,
        ),
        consumed=900.0,
        forecast_quantity=1_200.0,
        consumptions=(
            Consumption("Q-1003", 300.0, date(2026, 3, 5)),
            Consumption("Q-1003", 350.0, date(2026, 5, 21)),
            Consumption("Q-1003", 250.0, date(2026, 6, 25)),
        ),
        note="our Thai rice line",
    ),
    # This one is measured in money, not in units.
    line(
        quota=quota(
            "Q-1004",
            "textile garments under the GSP quota",
            limit=2_000_000.0,
            used_by_all=1_500_000.0,
            tariff_code="6109.10",
            origin_country="Vietnam",
            measure=Measure.VALUE,
        ),
        consumed=400_000.0,
        forecast_quantity=0.0,
        forecast_value=450_000.0,
        consumptions=(
            Consumption("Q-1004", 0.0, date(2026, 4, 18), value=200_000.0),
            Consumption("Q-1004", 0.0, date(2026, 6, 3), value=200_000.0),
        ),
        note="t-shirts from Hanoi",
    ),
    # The period ended last month, so nothing more can be drawn on it
    # however much is forecast.
    line(
        quota=quota(
            "Q-1005",
            "out-of-quota beef, first quarter",
            limit=800.0,
            used_by_all=800.0,
            tariff_code="0201.30",
            origin_country="Australia",
            period_start=date(2026, 1, 1),
            period_end=date(2026, 5, 31),
        ),
        consumed=610.0,
        forecast_quantity=200.0,
        consumptions=(
            Consumption("Q-1005", 300.0, date(2026, 2, 9)),
            Consumption("Q-1005", 310.0, date(2026, 4, 27)),
        ),
        note="first-quarter beef programme",
    ),
    # Plenty of room. The report has to say so.
    line(
        quota=quota(
            "Q-1006",
            "New Zealand apples",
            limit=20_000.0,
            used_by_all=3_000.0,
            tariff_code="0808.10",
            origin_country="New Zealand",
        ),
        consumed=1_200.0,
        forecast_quantity=2_000.0,
        consumptions=(
            Consumption("Q-1006", 500.0, date(2026, 3, 14)),
            Consumption("Q-1006", 400.0, date(2026, 5, 30)),
            Consumption("Q-1006", 300.0, date(2026, 6, 20)),
        ),
        note="the apple juice base",
    ),
)


def main() -> int:
    """Print the whole book."""
    the_book = assess(QUOTAS, POLICY, AS_OF)
    print(render_report(the_book))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
