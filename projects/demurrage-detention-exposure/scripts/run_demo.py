#!/usr/bin/env python3
"""A book of demurrage and detention charges to read."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from dmt.engine import assess  # noqa: E402
from dmt.model import (  # noqa: E402
    Charge,
    ChargeKind,
    Container,
    ContainerType,
    Party,
    Policy,
    Tariff,
    TariffBand,
    TariffTable,
)
from dmt.report import render_report  # noqa: E402

AS_AT = date(2026, 3, 31)

POLICY = Policy(
    as_at=AS_AT,
    charge_back_days=30,
    contest_threshold=500.0,
    critical_value=5_000.0,
    high_value=2_000.0,
    medium_value=500.0,
    contest_cost=150.0,
)

#: The tariffs. Free days first, then the escalating steps.
TARIFFS = TariffTable(
    tariffs={
        (ChargeKind.DEMURRAGE, ContainerType.DRY_40): Tariff(
            kind=ChargeKind.DEMURRAGE,
            container_type=ContainerType.DRY_40,
            free_days=5,
            bands=(
                TariffBand(from_day=1, per_day=75.0),
                TariffBand(from_day=6, per_day=150.0),
                TariffBand(from_day=11, per_day=225.0),
            ),
        ),
        (ChargeKind.DETENTION, ContainerType.DRY_40): Tariff(
            kind=ChargeKind.DETENTION,
            container_type=ContainerType.DRY_40,
            free_days=7,
            bands=(
                TariffBand(from_day=1, per_day=50.0),
                TariffBand(from_day=6, per_day=100.0),
                TariffBand(from_day=11, per_day=175.0),
            ),
        ),
        (ChargeKind.DEMURRAGE, ContainerType.REEFER_40): Tariff(
            kind=ChargeKind.DEMURRAGE,
            container_type=ContainerType.REEFER_40,
            free_days=4,
            bands=(
                TariffBand(from_day=1, per_day=120.0),
                TariffBand(from_day=5, per_day=240.0),
            ),
        ),
        (ChargeKind.DETENTION, ContainerType.REEFER_40): Tariff(
            kind=ChargeKind.DETENTION,
            container_type=ContainerType.REEFER_40,
            free_days=3,
            bands=(
                TariffBand(from_day=1, per_day=95.0),
                TariffBand(from_day=5, per_day=190.0),
            ),
            cap=8_000.0,
        ),
    }
)

CONTAINERS = {
    "DMTU-4471820": Container(
        reference="DMTU-4471820",
        container_type=ContainerType.DRY_40,
        released_on=date(2026, 3, 12),
        picked_up_on=date(2026, 3, 19),
        returned_on=date(2026, 3, 27),
        liable_party=Party.CONSIGNEE,
        note="the customer could not unload until the rail siding was free",
    ),
    "DMTU-6610904": Container(
        reference="DMTU-6610904",
        container_type=ContainerType.DRY_40,
        released_on=date(2026, 3, 25),
        picked_up_on=date(2026, 4, 2),
        returned_on=None,
        liable_party=Party.SHIPPER,
        note="still sitting with the customer, nobody has turned up for it",
    ),
    "DMTU-3388217": Container(
        reference="DMTU-3388217",
        container_type=ContainerType.REEFER_40,
        released_on=date(2026, 2, 20),
        picked_up_on=date(2026, 2, 26),
        returned_on=date(2026, 3, 30),
        liable_party=Party.CONSIGNEE,
        note="a reefer that sat in the terminal until the plug was available",
    ),
    "DMTU-2205419": Container(
        reference="DMTU-2205419",
        container_type=ContainerType.DRY_40,
        released_on=date(2026, 3, 10),
        picked_up_on=date(2026, 3, 24),
        returned_on=date(2026, 3, 24),
        liable_party=Party.SHIPPER,
        note="picked up and dropped straight back, the paperwork was wrong",
    ),
    "DMTU-7781053": Container(
        reference="DMTU-7781053",
        container_type=ContainerType.DRY_40,
        released_on=date(2026, 1, 5),
        picked_up_on=date(2026, 1, 30),
        returned_on=date(2026, 2, 25),
        liable_party=Party.CONSIGNEE,
        note="an old one, and the bill is a long way past the notice",
    ),
}

CHARGES = (
    Charge(
        container=CONTAINERS["DMTU-4471820"],
        kind=ChargeKind.DEMURRAGE,
        from_day=date(2026, 3, 14),
        to_day=date(2026, 3, 19),
        billed_days=6,
        billed_amount=900.0,
        note="demurrage for the days it waited for a slot",
    ),
    Charge(
        container=CONTAINERS["DMTU-4471820"],
        kind=ChargeKind.DETENTION,
        from_day=date(2026, 3, 12),
        to_day=date(2026, 3, 27),
        billed_days=16,
        billed_amount=1_400.0,
        note="detention for the time it was out with the customer",
    ),
    Charge(
        container=CONTAINERS["DMTU-6610904"],
        kind=ChargeKind.DETENTION,
        from_day=date(2026, 3, 25),
        to_day=date(2026, 3, 31),
        billed_days=7,
        billed_amount=700.0,
        note="detention so far, and it is still running",
    ),
    Charge(
        container=CONTAINERS["DMTU-3388217"],
        kind=ChargeKind.DEMURRAGE,
        from_day=date(2026, 2, 24),
        to_day=date(2026, 2, 26),
        billed_days=3,
        billed_amount=720.0,
        note="demurrage while the plug was being sorted out",
    ),
    Charge(
        container=CONTAINERS["DMTU-2205419"],
        kind=ChargeKind.DEMURRAGE,
        from_day=date(2026, 3, 10),
        to_day=date(2026, 3, 24),
        billed_days=15,
        billed_amount=1_125.0,
        note="demurrage for the whole time it was in the terminal",
    ),
    Charge(
        container=CONTAINERS["DMTU-7781053"],
        kind=ChargeKind.DETENTION,
        from_day=date(2026, 1, 5),
        to_day=date(2026, 2, 25),
        billed_days=52,
        billed_amount=8_100.0,
        note="detention on a container that took a long time to come back",
    ),
)


def main() -> None:
    """Print the book."""
    assessments = assess(CHARGES, TARIFFS, POLICY)
    print(render_report(assessments, POLICY, TARIFFS))


if __name__ == "__main__":
    main()
