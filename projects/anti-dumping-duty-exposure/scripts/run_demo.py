#!/usr/bin/env python3
"""Run the tool over a worked book and print the report.

The book has one shipment of each kind of exposure, so the report
shows every branch of the judgement.

    python3 scripts/run_demo.py
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from add import Order, Policy, Shipment, assess  # noqa: E402
from add.report import render_report  # noqa: E402

AS_OF = date(2026, 6, 30)

POLICY = Policy(
    repricing_threshold=1.10,
    cover_threshold=0.80,
    credibility_threshold=1.50,
    de_minimis_value=1_000.0,
)


def order(
    order_id: str,
    description: str,
    deposit_rate: float,
    final_rate: float,
    authority_unit_value: float = 0.0,
    cap_quantity: float = 0.0,
    under_cap_rate: float = 0.0,
    origin: str = "",
    tariff_code: str = "",
) -> Order:
    """One anti-dumping order."""
    return Order(
        order_id=order_id,
        description=description,
        origin_country=origin,
        tariff_code=tariff_code,
        cash_deposit_rate=deposit_rate,
        final_rate=final_rate,
        under_cap_rate=under_cap_rate,
        authority_unit_value=authority_unit_value,
        cap_quantity=cap_quantity,
        period_start=date(2026, 1, 1),
        period_end=date(2026, 12, 31),
    )


def shipment(
    order_obj: Order,
    quantity: float,
    declared_unit_value: float,
    deposit_paid: float = 0.0,
    cap_used_before: float = 0.0,
    note: str = "",
) -> Shipment:
    """One shipment against an order."""
    return Shipment(
        order=order_obj,
        quantity=quantity,
        declared_unit_value=declared_unit_value,
        deposit_paid=deposit_paid,
        cap_used_before=cap_used_before,
        shipped_on=AS_OF,
        note=note,
    )


def main() -> None:
    """Build the book and print it."""
    shipments = (
        # The deposit is nowhere near enough, and the authority's value
        # is well above the declaration. The business is exposed on
        # both counts.
        shipment(
            order(
                "AD-1001",
                "stainless steel butt weld fittings",
                deposit_rate=0.10,
                final_rate=0.42,
                authority_unit_value=8.50,
                origin="China",
                tariff_code="7307.29",
            ),
            quantity=4_000.0,
            declared_unit_value=6.00,
            deposit_paid=0.0,
            note="the fittings we build frames with",
        ),
        # The deposit covers the duty, but the base is wrong: the
        # authority has valued the goods 20% above the declaration,
        # so the duty will be assessed on the larger number.
        shipment(
            order(
                "AD-1002",
                "aluminium sheet coils",
                deposit_rate=0.08,
                final_rate=0.20,
                authority_unit_value=1_200.0,
                origin="India",
                tariff_code="7606.11",
            ),
            quantity=500.0,
            declared_unit_value=1_000.0,
            deposit_paid=60_000.0,
            note="our roofing line",
        ),
        # A volume cap. The shipment crosses it, so part of it is
        # charged at the low rate and part at the full rate.
        shipment(
            order(
                "AD-1003",
                "Thai Hom Mali rice",
                deposit_rate=0.05,
                final_rate=0.15,
                under_cap_rate=0.05,
                authority_unit_value=520.0,
                cap_quantity=10_000.0,
                origin="Thailand",
                tariff_code="1006.30",
            ),
            quantity=6_000.0,
            declared_unit_value=500.0,
            deposit_paid=15_000.0,
            cap_used_before=8_000.0,
            note="our Thai rice line",
        ),
        # The authority's value is 60% above the declaration. That is
        # too far for the declaration to be used, so this is not a
        # duty calculation -- it is a decision about the paperwork.
        shipment(
            order(
                "AD-1005",
                "cold rolled steel plate",
                deposit_rate=0.15,
                final_rate=0.45,
                authority_unit_value=1_600.0,
                origin="Korea",
                tariff_code="7209.16",
            ),
            quantity=200.0,
            declared_unit_value=1_000.0,
            deposit_paid=0.0,
            note="the plate for our frames",
        ),
        # Nothing to do. The deposit covers the duty and the base is
        # right.
        shipment(
            order(
                "AD-1004",
                "frozen concentrated orange juice",
                deposit_rate=0.06,
                final_rate=0.06,
                authority_unit_value=1_800.0,
                origin="Brazil",
                tariff_code="2009.12",
            ),
            quantity=2_000.0,
            declared_unit_value=1_800.0,
            deposit_paid=0.0,
            note="our orange juice programme",
        ),
    )

    book = assess(shipments, POLICY)
    print(render_report(book))


if __name__ == "__main__":
    main()
