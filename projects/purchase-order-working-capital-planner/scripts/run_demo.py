"""A worked example on a book of five purchase orders.

The book is chosen to cover every answer the tool can give, so the
demo shows the tool working rather than the tool agreeing with
itself:

- a big monthly buy whose discount is worth taking
- a small monthly buy whose discount costs more to capture than it pays
- a monthly buy the supplier will wait on, so the cash can be held back
- a quarterly buy with a middling discount
- a one-off with nothing to move at all
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from purch import (  # noqa: E402
    Funding,
    PurchaseOrder,
    Recurrence,
    plan,
    render_order,
    render_plan,
)

JAN = __import__("datetime").date(2026, 1, 1)


def main() -> None:
    """Run the worked example."""
    # The business turns over about 1.05 million a year on these buys
    # and keeps 250,000 in hand, which covers the working capital it
    # ties up. Its cash earns 8% and it can borrow at 12%.
    funding = Funding(
        available_cash=250_000.00,
        cash_yield=0.08,
        borrowing_rate=0.12,
        standard_net_days=30,
    )

    orders = [
        PurchaseOrder(
            order_id="PO-1001",
            supplier_name="Gower Toolworks",
            amount=48_000.00,
            order_date=JAN,
            invoice_date=JAN,
            net_days=30,
            discount_rate=0.02,
            discount_days=10,
            recurrence=Recurrence(12),
            interval_days=30,
        ),
        PurchaseOrder(
            order_id="PO-1002",
            supplier_name="Cardew Software",
            amount=15_000.00,
            order_date=JAN,
            invoice_date=JAN,
            net_days=30,
            discount_rate=0.005,
            discount_days=7,
            recurrence=Recurrence(12),
            interval_days=30,
        ),
        PurchaseOrder(
            order_id="PO-1003",
            supplier_name="Fenner Freight",
            amount=21_000.00,
            order_date=JAN,
            invoice_date=JAN,
            net_days=60,
            max_delay_days=30,
            recurrence=Recurrence(12),
            interval_days=30,
        ),
        PurchaseOrder(
            order_id="PO-1004",
            supplier_name="Halloway Print",
            amount=9_000.00,
            order_date=JAN,
            invoice_date=JAN,
            net_days=45,
            discount_rate=0.015,
            discount_days=20,
            recurrence=Recurrence(4),
            interval_days=91,
        ),
        PurchaseOrder(
            order_id="PO-1005",
            supplier_name="Ardley Kitchen Supply",
            amount=32_500.00,
            order_date=JAN,
            invoice_date=JAN,
            net_days=15,
            recurrence=Recurrence(1),
        ),
    ]

    result = plan(orders, funding)

    print(render_plan(result))
    print()
    print(render_order(result.worth_moving[0]))


if __name__ == "__main__":
    main()
