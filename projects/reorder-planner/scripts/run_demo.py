"""
run_demo.py -- show the reorder planner working on five products.

The five are chosen because each one is a trap:

- **USB-C Cable** is the plain case. Demand is steady, there is stock,
  and the plan does the obvious thing.
- **Mechanical Keyboard** is the stockout spiral. It ran out of stock
  three times, the lost sales are real, and a plan that ignores them
  orders less each time.
- **Espresso Machine** is the burst. Demand is zero most weeks and
  huge in one. Averaging it hides the burst completely.
- **Thermal Printer** is the pack-size trap. The plan wants 37 units
  and the supplier only ships in packs of 20.
- **Paper Ream** has too much stock already, and it has a shelf life.
  The plan says so, and says what the write-off costs.

Run it:

    python scripts/run_demo.py
"""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from reorder_planner import (  # noqa: E402
    Demand,
    Plan,
    Product,
    ServiceLevel,
    plan_all,
    plan_product,
    total_cost,
    total_purchase,
)
from reorder_planner.report import (  # noqa: E402
    render_decision,
    render_reorder_list,
    render_summary,
)

#: The plan the products are measured against.
PLAN = Plan(
    service_level=ServiceLevel.STANDARD,
    max_stock_value=Decimal("5000"),
    max_holding_cost=Decimal("200"),
    max_age_days=180,
)


def usb_c_cable() -> Product:
    """The plain case.

    Steady demand of 12 a month, healthy stock, a two-week lead time.
    """
    return Product(
        sku="CBL-USB-C-2M",
        name="USB-C Cable 2m",
        unit_cost=Decimal("4.50"),
        unit_price=Decimal("12.99"),
        on_hand=140,
        on_order=0,
        lead_time_days=14,
        holding_cost_per_unit=Decimal("0.08"),
        order_cost=Decimal("25"),
        minimum_order=20,
        pack_size=20,
        peak_daily_demand=3,
        demand=[
            Demand(period=f"2025-{m:02d}", sold=12 + (m % 3))
            for m in range(1, 7)
        ],
    )


def mechanical_keyboard() -> Product:
    """The stockout spiral.

    It sold 18, 22, 19 a month and ran out each time, losing sales it
    would otherwise have made. A plan built on the sales alone would
    order 20 a month and the product would keep running out.
    """
    return Product(
        sku="KB-MECH-87",
        name="Mechanical Keyboard 87",
        unit_cost=Decimal("38.00"),
        unit_price=Decimal("89.99"),
        on_hand=25,
        on_order=0,
        lead_time_days=21,
        holding_cost_per_unit=Decimal("0.90"),
        order_cost=Decimal("40"),
        minimum_order=10,
        pack_size=10,
        peak_daily_demand=4,
        demand=[
            Demand(period="2025-01", sold=18, lost=0),
            Demand(period="2025-02", sold=22, lost=0),
            Demand(period="2025-03", sold=19, lost=6),
            Demand(period="2025-04", sold=15, lost=9),
            Demand(period="2025-05", sold=17, lost=7),
            Demand(period="2025-06", sold=11, lost=12),
        ],
    )


def espresso_machine() -> Product:
    """The burst.

    Almost nothing sells all year, then it sells 30 in December.
    Averaging over six months says 5 a month, which is nowhere near
    the truth in the month it matters.
    """
    return Product(
        sku="ESP-PRO-01",
        name="Espresso Machine Pro",
        unit_cost=Decimal("310.00"),
        unit_price=Decimal("749.00"),
        on_hand=4,
        on_order=0,
        lead_time_days=45,
        holding_cost_per_unit=Decimal("7.50"),
        order_cost=Decimal("60"),
        minimum_order=1,
        pack_size=1,
        peak_daily_demand=6,
        demand=[
            Demand(period="2025-01", sold=1),
            Demand(period="2025-02", sold=0),
            Demand(period="2025-03", sold=2),
            Demand(period="2025-04", sold=1),
            Demand(period="2025-05", sold=1),
            Demand(period="2025-06", sold=0),
            Demand(period="2025-12", sold=28),
        ],
    )


def thermal_printer() -> Product:
    """The pack-size trap.

    The plan wants a number that is not a whole number of packs. The
    order has to be executable: 20, 40, 60, never 37.
    """
    return Product(
        sku="PRN-THERM-80",
        name="Thermal Printer 80mm",
        unit_cost=Decimal("96.00"),
        unit_price=Decimal("219.00"),
        on_hand=9,
        on_order=0,
        lead_time_days=30,
        holding_cost_per_unit=Decimal("2.20"),
        order_cost=Decimal("35"),
        minimum_order=20,
        pack_size=20,
        peak_daily_demand=2,
        demand=[
            Demand(period=f"2025-{m:02d}", sold=8 + (m % 2))
            for m in range(1, 7)
        ],
    )


def paper_ream() -> Product:
    """Too much stock, and it goes bad.

    400 units on the shelf against a target of 60, and paper has a
    90-day shelf life. The plan says hold, and says what holding it
    costs, because 216 of those units will not sell in time and will
    be written off.
    """
    return Product(
        sku="PPR-A4-REAM",
        name="A4 Paper Ream",
        unit_cost=Decimal("3.20"),
        unit_price=Decimal("7.99"),
        on_hand=400,
        on_order=0,
        lead_time_days=5,
        holding_cost_per_unit=Decimal("0.05"),
        order_cost=Decimal("15"),
        minimum_order=10,
        pack_size=10,
        peak_daily_demand=6,
        shelf_life_days=90,
        demand=[
            Demand(period=f"2025-{m:02d}", sold=35 + (m % 4))
            for m in range(1, 7)
        ],
    )


def main() -> int:
    products = [
        usb_c_cable(),
        mechanical_keyboard(),
        espresso_machine(),
        thermal_printer(),
        paper_ream(),
    ]

    decisions = plan_all(products, PLAN)

    print(render_reorder_list(decisions))
    print()

    keyboard = next(d for d in decisions if d.sku == "KB-MECH-87")
    keyboard_product = next(p for p in products if p.sku == "KB-MECH-87")
    print(render_decision(keyboard, keyboard_product))
    print()

    print(
        render_summary(
            decisions,
            total_cost(decisions),
            total_purchase(decisions),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
