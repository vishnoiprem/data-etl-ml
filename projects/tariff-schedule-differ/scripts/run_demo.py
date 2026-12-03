#!/usr/bin/env python3
"""Run the tariff schedule differ over two schedules and a book of
trade.

The lines below are chosen to exercise the rules that are easy to get
wrong: a rate that came down while an additional measure went on top
of it, a line that has been removed entirely, a line that has been
restricted, a line that is new to the schedule, a line the business
does not import at all, and a preferential rate that changed on trade
that qualifies for it.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from tsd import (  # noqa: E402
    Policy,
    Schedule,
    ScheduleLine,
    TradeLine,
    diff,
)
from tsd.report import render_report  # noqa: E402

POLICY = Policy(material_amount=100.0)

# --------------------------------------------------------------- lines


def line(
    code: str,
    description: str,
    rate: float,
    preferential_rate: float | None = None,
    additional_measure: float = 0.0,
    restricted: bool = False,
) -> ScheduleLine:
    """A line in a schedule."""
    return ScheduleLine(
        code=code,
        description=description,
        rate=rate,
        preferential_rate=preferential_rate,
        additional_measure=additional_measure,
        restricted=restricted,
    )


OLD_SCHEDULE = Schedule(
    effective_from="2026-01-01",
    lines=(
        line("6109.10", "cotton t-shirts, knitted", 0.12, preferential_rate=0.00),
        line("8517.13", "smartphones", 0.00, preferential_rate=0.00),
        line("7208.39", "flat rolled iron or steel", 0.06, preferential_rate=0.00),
        line("2204.21", "wine in bottles", 0.05, preferential_rate=0.00),
        line("8471.30", "portable computers", 0.00, preferential_rate=0.00),
        line("9306.30", "cartridge ammunition", 0.00),
        line("4202.92", "travel bags", 0.20, preferential_rate=0.00),
        line("3304.99", "skin care preparations", 0.00, preferential_rate=0.00),
        line("0901.21", "roasted coffee, not decaffeinated", 0.05, preferential_rate=0.00),
    ),
)

NEW_SCHEDULE = Schedule(
    effective_from="2026-07-01",
    lines=(
        # The rate came down by two points, but an anti-dumping
        # measure of eight points went on top of it.
        line(
            "6109.10",
            "cotton t-shirts, knitted",
            0.10,
            preferential_rate=0.00,
            additional_measure=0.08,
        ),
        line("8517.13", "smartphones", 0.00, preferential_rate=0.00),
        line("7208.39", "flat rolled iron or steel", 0.06, preferential_rate=0.00),
        line("2204.21", "wine in bottles", 0.05, preferential_rate=0.00),
        line("8471.30", "portable computers", 0.00, preferential_rate=0.00),
        # Now on the restricted list.
        line("9306.30", "cartridge ammunition", 0.00, restricted=True),
        # The preferential rate went up on the bags.
        line("4202.92", "travel bags", 0.20, preferential_rate=0.05),
        line("3304.99", "skin care preparations", 0.00, preferential_rate=0.00),
        # Brand new to the schedule.
        line("8517.62", "telephones for cellular networks", 0.00),
        # The coffee line has gone, and something else is now in the
        # schedule in its place.
        line("0901.11", "coffee, not roasted, not decaffeinated", 0.00),
    ),
)

TRADE = (
    TradeLine(
        code="6109.10",
        description="cotton t-shirts",
        value=500_000.0,
        shipments=180,
    ),
    TradeLine(
        code="8517.13",
        description="smartphones",
        value=2_400_000.0,
        shipments=60,
    ),
    TradeLine(
        code="7208.39",
        description="flat rolled steel",
        value=800_000.0,
        shipments=12,
    ),
    TradeLine(
        code="2204.21",
        description="wine",
        value=180_000.0,
        shipments=40,
    ),
    TradeLine(
        code="8471.30",
        description="portable computers",
        value=320_000.0,
        shipments=25,
    ),
    TradeLine(
        code="9306.30",
        description="cartridge ammunition",
        value=45_000.0,
        shipments=3,
    ),
    TradeLine(
        code="4202.92",
        description="travel bags",
        value=260_000.0,
        shipments=50,
        qualifies=True,
    ),
    TradeLine(
        code="0901.21",
        description="roasted coffee",
        value=140_000.0,
        shipments=22,
    ),
    # A line the business imports nothing under. It is not in either
    # schedule, so it cannot change.
    TradeLine(
        code="1234.56",
        description="a line nobody uses",
        value=0.0,
        shipments=0,
    ),
)


def main() -> int:
    """Print the whole book."""
    the_book = diff(OLD_SCHEDULE, NEW_SCHEDULE, TRADE, POLICY)
    print(render_report(the_book))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
