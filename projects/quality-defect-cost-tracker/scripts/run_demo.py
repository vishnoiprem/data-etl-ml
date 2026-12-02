"""A worked example of the quality-defect cost tracker.

Run it with: python3 scripts/run_demo.py
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from qdef import (  # noqa: E402
    Cause,
    Defect,
    Disposition,
    Policy,
    Shipment,
    Supplier,
    plan,
    render_plan,
    render_quality,
)

DAY = date(2026, 3, 1)


def _defect(
    defect_id: str,
    supplier: str,
    quantity: int,
    value: float,
    disposition: Disposition,
    cause: Cause = Cause.SUPPLIER,
    found_at: str = "incoming",
    found_date: date = DAY,
) -> Defect:
    return Defect(
        defect_id=defect_id,
        supplier_name=supplier,
        quantity=quantity,
        defective_value=value,
        disposition=disposition,
        cause=cause,
        found_at=found_at,
        found_date=found_date,
    )


def _supplier_book() -> list[Supplier]:
    """Four suppliers, four different stories.

    - **Ardley** ships a lot of cheap parts and a lot of them are
      wrong. The rate is bad but the money is manageable.
    - **Bracknell** ships expensive widgets and a few of them reach
      the customer. That is the one to talk to.
    - **Cranleigh** is the business's own fault: the specification was
      wrong, and the supplier is being blamed for it.
    - **Dunmore** is almost perfect, and the business inspects all of
      its goods anyway, which is a standing cost for nothing.
    """
    ardley = Supplier(
        supplier_name="Ardley Components",
        shipments=(
            Shipment(
                shipment_id="S-1001",
                supplier_name="Ardley Components",
                units_received=4000,
                goods_value=40_000.0,
                defects=(
                    _defect("D-1", "Ardley Components", 60, 600.0, Disposition.SCRAP),
                    _defect("D-2", "Ardley Components", 25, 250.0, Disposition.REWORK),
                    _defect("D-3", "Ardley Components", 40, 400.0, Disposition.RETURN),
                ),
                received_date=date(2026, 2, 1),
            ),
            Shipment(
                shipment_id="S-1002",
                supplier_name="Ardley Components",
                units_received=3000,
                goods_value=30_000.0,
                defects=(
                    _defect("D-4", "Ardley Components", 30, 300.0, Disposition.SCRAP),
                    _defect("D-5", "Ardley Components", 15, 150.0, Disposition.REWORK),
                ),
                received_date=date(2026, 2, 15),
            ),
        ),
        inspection_rate=0.10,
        inspection_cost=0.40,
    )

    bracknell = Supplier(
        supplier_name="Bracknell Widgets",
        shipments=(
            Shipment(
                shipment_id="S-2001",
                supplier_name="Bracknell Widgets",
                units_received=400,
                goods_value=40_000.0,
                defects=(
                    _defect("D-6", "Bracknell Widgets", 4, 400.0, Disposition.REWORK),
                    _defect(
                        "D-7",
                        "Bracknell Widgets",
                        3,
                        300.0,
                        Disposition.CLAIM,
                        found_at="customer",
                        found_date=date(2026, 3, 20),
                    ),
                    _defect(
                        "D-8",
                        "Bracknell Widgets",
                        2,
                        200.0,
                        Disposition.CLAIM,
                        found_at="customer",
                        found_date=date(2026, 3, 25),
                    ),
                ),
                received_date=date(2026, 2, 5),
            ),
        ),
        inspection_rate=0.50,
        inspection_cost=2.50,
    )

    cranleigh = Supplier(
        supplier_name="Cranleigh Castings",
        shipments=(
            Shipment(
                shipment_id="S-3001",
                supplier_name="Cranleigh Castings",
                units_received=1200,
                goods_value=36_000.0,
                defects=(
                    _defect(
                        "D-9",
                        "Cranleigh Castings",
                        120,
                        3600.0,
                        Disposition.REWORK,
                        cause=Cause.SPECIFICATION,
                    ),
                    _defect(
                        "D-10",
                        "Cranleigh Castings",
                        80,
                        2400.0,
                        Disposition.SCRAP,
                        cause=Cause.SPECIFICATION,
                    ),
                ),
                received_date=date(2026, 2, 10),
            ),
        ),
        inspection_rate=0.0,
        inspection_cost=0.0,
    )

    dunmore = Supplier(
        supplier_name="Dunmore Fasteners",
        shipments=(
            Shipment(
                shipment_id="S-4001",
                supplier_name="Dunmore Fasteners",
                units_received=20_000,
                goods_value=10_000.0,
                defects=(
                    _defect("D-11", "Dunmore Fasteners", 6, 3.0, Disposition.REWORK),
                ),
                received_date=date(2026, 2, 12),
            ),
        ),
        inspection_rate=1.0,
        inspection_cost=0.05,
    )

    return [ardley, bracknell, cranleigh, dunmore]


POLICY = Policy(
    rework_cost=18.0,
    return_freight=6.0,
    callout_cost=140.0,
    margin=0.30,
    cost_of_money=0.08,
    return_days=45,
)


def main() -> None:
    suppliers = _supplier_book()
    book = plan(suppliers, POLICY)

    print()
    print("THE BOOK")
    print("-" * 72)
    print(
        f"  {len(suppliers)} suppliers, "
        f"{book.goods_received:,.2f} of goods bought, "
        f"{book.unsellable_value:,.2f} of it unsellable"
    )
    print()
    print("  what the business told the tool it costs:")
    print(f"    reworking a unit            {POLICY.rework_cost:,.2f}")
    print(f"    sending one back             {POLICY.return_freight:,.2f} in freight")
    print(f"    a call-out to a customer     {POLICY.callout_cost:,.2f}")
    print(f"    the margin on the goods      {POLICY.margin:.0%}")
    print(f"    the cost of money            {POLICY.cost_of_money:.0%}")
    print(f"    money out on a return        {POLICY.return_days} days")

    for quality in book.qualities:
        print()
        print("=" * 72)
        print(render_quality(quality))

    print()
    print(render_plan(book))


if __name__ == "__main__":
    main()
