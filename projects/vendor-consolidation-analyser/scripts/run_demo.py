"""The worked example.

Six categories of spending, and what happens if the business buys each
of them the cheapest way it can.

Run it with: python3 scripts/run_demo.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from vca import (  # noqa: E402
    Category,
    Policy,
    Supplier,
    Tier,
    TierBasis,
    plan,
    render_report,
)

POLICY = Policy(
    material_amount=500.0,
    horizon_months=12,
    max_single_supplier_share=0.80,
    move_lead_days=30,
)

CATEGORIES = [
    # Copper fittings: Northgate's volume band is within reach, and it
    # is the cheapest way to buy the lot. Pellworth is the one to
    # argue with: it would give a better price for more volume.
    Category(
        name="copper fittings",
        monthly_units=150.0,
        suppliers=(
            (
                Supplier(
                    name="Northgate",
                    unit_price=10.00,
                    tiers=(Tier(threshold=100.0, unit_price=8.00),),
                    service_score=72.0,
                    notice_days=60,
                ),
                100.0,
            ),
            (
                Supplier(
                    name="Pellworth",
                    unit_price=9.50,
                    service_score=91.0,
                    notice_days=60,
                ),
                50.0,
            ),
        ),
    ),
    # Packaging: Kirkby's volume band starts at 1,000 units and the
    # business buys 4,000, so the band is reached. Ashby is dearer but
    # has no band, so moving the rest of the volume to Kirkby is
    # cheaper -- but the concentration rule stops it going all the way.
    Category(
        name="packaging film",
        monthly_units=4_000.0,
        suppliers=(
            (
                Supplier(
                    name="Kirkby",
                    unit_price=2.40,
                    tiers=(Tier(threshold=1_000.0, unit_price=1.90),),
                    switching_cost=800.0,
                    notice_days=45,
                ),
                2_500.0,
            ),
            (Supplier(name="Ashby", unit_price=2.30, notice_days=45), 1_500.0),
        ),
    ),
    # Bearings: the band is measured in spend, not units.
    Category(
        name="sealed bearings",
        monthly_units=60.0,
        suppliers=(
            (
                Supplier(
                    name="Haverford",
                    unit_price=48.00,
                    tiers=(Tier(threshold=4_000.0, unit_price=41.00),),
                    tier_basis=TierBasis.SPEND,
                    notice_days=90,
                ),
                60.0,
            ),
            (
                Supplier(
                    name="Brackley",
                    unit_price=50.00,
                    notice_days=90,
                    switching_cost=1_200.0,
                ),
                0.0,
            ),
        ),
    ),
    # Cleaning: the cheapest supplier has a minimum spend the business
    # cannot meet, so it cannot be used at all.
    Category(
        name="contract cleaning",
        monthly_units=20.0,
        suppliers=(
            (
                Supplier(
                    name="Marchmont",
                    unit_price=140.00,
                    minimum_spend=4_000.00,
                    notice_days=60,
                ),
                20.0,
            ),
            (Supplier(name="Fenwick", unit_price=155.00, notice_days=60), 0.0),
        ),
    ),
    # Pallets: Fenwick has been paid for, so it has to keep them.
    Category(
        name="pallets",
        monthly_units=500.0,
        suppliers=(
            (
                Supplier(
                    name="Fenwick",
                    unit_price=6.00,
                    committed_volume=200.0,
                    notice_days=30,
                ),
                500.0,
            ),
            (Supplier(name="Calder", unit_price=6.40, notice_days=30), 0.0),
        ),
    ),
    # Print: consolidating saves a little a period but costs a great
    # deal to make, so it does not pay back inside the year.
    Category(
        name="catalogue printing",
        monthly_units=40.0,
        suppliers=(
            (
                Supplier(
                    name="Marchwood",
                    unit_price=450.00,
                    switching_cost=40_000.00,
                    notice_days=90,
                    minimum_order_units=10.0,
                ),
                40.0,
            ),
            (
                Supplier(
                    name="Elmtree",
                    unit_price=487.50,
                    notice_days=90,
                    minimum_order_units=10.0,
                ),
                0.0,
            ),
        ),
    ),
]


def main() -> None:
    book = plan(tuple(CATEGORIES), POLICY)
    print(render_report(book))


if __name__ == "__main__":
    main()
