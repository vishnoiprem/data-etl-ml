"""A worked example: a book of six suppliers.

Run it with: python3 scripts/run_demo.py
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from deliv import Delivery, Funding, Supplier, plan  # noqa: E402
from deliv.report import render_plan, render_service  # noqa: E402

DAY = date(2026, 1, 1)


def order_day(index: int) -> date:
    """The day the nth order was placed."""
    return DAY + timedelta(days=index * 12)


def delivery(
    delivery_id: str,
    supplier: str,
    amount: float,
    index: int,
    promised_days: int,
    actual_days: int | None,
    net_days: int = 30,
    stockout: bool = False,
) -> Delivery:
    """One delivery in the book."""
    placed = order_day(index)
    return Delivery(
        delivery_id=delivery_id,
        supplier_name=supplier,
        amount=amount,
        order_date=placed,
        promised_date=placed + timedelta(days=promised_days),
        delivered_date=(
            None if actual_days is None else placed + timedelta(days=actual_days)
        ),
        net_days=net_days,
        caused_stockout=stockout,
    )


def main() -> None:
    """Run the example and print the book and the worst supplier."""
    gower = Supplier(
        supplier_name="Gower Toolworks",
        daily_demand=5_000.0,
        required_lead_days=20,
        deliveries=(
            delivery("D-01", "Gower Toolworks", 50_000, 0, 20, 20),
            delivery("D-02", "Gower Toolworks", 48_000, 1, 20, 35),
            delivery("D-03", "Gower Toolworks", 52_000, 2, 20, 41),
            delivery("D-04", "Gower Toolworks", 49_000, 3, 20, 38),
            delivery("D-05", "Gower Toolworks", 51_000, 4, 20, 22),
            delivery("D-06", "Gower Toolworks", 47_000, 5, 20, 39),
            delivery("D-07", "Gower Toolworks", 30_000, 6, 20, None),
        ),
    )

    fenner = Supplier(
        supplier_name="Fenner Freight",
        daily_demand=1_200.0,
        required_lead_days=10,
        deliveries=(
            delivery("D-10", "Fenner Freight", 12_000, 0, 10, 10),
            delivery("D-11", "Fenner Freight", 11_500, 1, 10, 11),
            delivery("D-12", "Fenner Freight", 13_000, 2, 10, 9),
            delivery("D-13", "Fenner Freight", 12_400, 3, 10, 10),
            delivery("D-14", "Fenner Freight", 11_800, 4, 10, 12),
            delivery("D-15", "Fenner Freight", 12_200, 5, 10, 10),
        ),
    )

    halloway = Supplier(
        supplier_name="Halloway Print",
        daily_demand=800.0,
        required_lead_days=15,
        deliveries=(
            delivery("D-20", "Halloway Print", 8_000, 0, 15, 15),
            delivery("D-21", "Halloway Print", 7_600, 1, 15, 16),
            delivery("D-22", "Halloway Print", 8_200, 2, 15, 15),
            delivery("D-23", "Halloway Print", 7_900, 3, 15, 14),
            delivery("D-24", "Halloway Print", 8_100, 4, 15, 15),
        ),
    )

    ardlеy = Supplier(
        supplier_name="Ardley Kitchen Supply",
        daily_demand=400.0,
        required_lead_days=7,
        deliveries=(
            delivery("D-30", "Ardley Kitchen Supply", 4_000, 0, 7, 9, stockout=True),
            delivery("D-31", "Ardley Kitchen Supply", 3_800, 1, 7, 12),
            delivery("D-32", "Ardley Kitchen Supply", 4_200, 2, 7, 8, stockout=True),
            delivery("D-33", "Ardley Kitchen Supply", 3_900, 3, 7, 11),
            delivery("D-34", "Ardley Kitchen Supply", 4_100, 4, 7, 9),
        ),
    )

    bracken = Supplier(
        supplier_name="Bracken Steel",
        daily_demand=2_000.0,
        required_lead_days=25,
        deliveries=(
            delivery("D-40", "Bracken Steel", 20_000, 0, 25, 25),
            delivery("D-41", "Bracken Steel", 19_500, 1, 25, 26),
            delivery("D-42", "Bracken Steel", 21_000, 2, 25, 24),
            delivery("D-43", "Bracken Steel", 20_400, 3, 25, 25),
        ),
    )

    caldon = Supplier(
        supplier_name="Caldon Packaging",
        daily_demand=600.0,
        required_lead_days=12,
        deliveries=(
            delivery("D-50", "Caldon Packaging", 6_000, 0, 12, 12),
            delivery("D-51", "Caldon Packaging", 5_900, 1, 12, 13),
        ),
    )

    funding = Funding(
        available_cash=250_000.00,
        cash_yield=0.08,
        borrowing_rate=0.12,
        carrying_cost=0.20,
        stoppage_cost=18_000.00,
    )

    suppliers = [gower, fenner, halloway, ardlеy, bracken, caldon]
    result = plan(suppliers, funding)

    print(render_plan(result))
    print()

    worst = max(result.services, key=lambda s: s.annual_cost)
    print(render_service(worst))


if __name__ == "__main__":
    main()
