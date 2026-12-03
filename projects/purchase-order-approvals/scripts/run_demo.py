"""The demo: a queue of purchase orders waiting to be approved.

A building supplies merchant has fourteen orders in the queue. Some of
them have been sitting for a week because nobody could work out who was
supposed to approve them. One is from a supplier nobody has vetted. One
is a split purchase dressed up as three small orders.

The scenario has every case that matters:

- an order within the budget holder's limit
- an order that needs finance as well
- an order that needs the director, and one that needs the board
- an order from a supplier that has been difficult, which needs
  somebody senior however small it is
- an order for a supplier nobody has vetted
- a split purchase, and a single quote over the threshold
- a rush order
- an order that has already been approved all the way through
- an order that has been turned down
"""

from __future__ import annotations

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from approvals import (  # noqa: E402
    ApprovalPolicy,
    PurchaseOrder,
    Supplier,
    queue,
    render_by_role,
    render_detail,
    render_queue,
    render_stuck,
    render_summary,
)

AS_OF = date(2026, 11, 30)

POLICY = ApprovalPolicy(
    department_limit=Decimal("5000.00"),
    finance_limit=Decimal("50000.00"),
    director_limit=Decimal("200000.00"),
    chase_after_days=3,
    chase_value=Decimal("5000.00"),
    quote_threshold=Decimal("10000.00"),
)

SUPPLIERS = [
    Supplier(name="Marchmont Contracts", criticality=2),
    Supplier(name="Whitlock Fixings"),
    Supplier(name="Redfern Hardware", criticality=3),
    Supplier(name="Harbour Metals", risky=True),
    Supplier(name="Kestrel Freight"),
    Supplier(name="Brightwater Packaging", approved=False),
    Supplier(name="Corrigan Engineering", risky=True),
    Supplier(name="Pelham Textiles"),
]


def build_orders() -> list[PurchaseOrder]:
    """The queue."""
    return [
        PurchaseOrder(
            reference="PO-1041",
            description="plasterboard, 200 boxes",
            department="building supplies",
            amount=Decimal("8400.00"),
            raised_by="A. Fenwick",
            raised_on=date(2026, 11, 24),
            supplier="Marchmont Contracts",
        ),
        PurchaseOrder(
            reference="PO-1042",
            description="site consumables, quarterly",
            department="building supplies",
            amount=Decimal("21500.00"),
            raised_by="A. Fenwick",
            raised_on=date(2026, 11, 26),
            supplier="Whitlock Fixings",
        ),
        PurchaseOrder(
            reference="PO-1043",
            description="timber and sheet goods, six month order",
            department="building supplies",
            amount=Decimal("96000.00"),
            raised_by="R. Okonjo",
            raised_on=date(2026, 11, 18),
            supplier="Redfern Hardware",
        ),
        PurchaseOrder(
            reference="PO-1044",
            description="steel stockholding, annual",
            department="building supplies",
            amount=Decimal("240000.00"),
            raised_by="R. Okonjo",
            raised_on=date(2026, 11, 16),
            supplier="Harbour Metals",
        ),
        PurchaseOrder(
            reference="PO-1045",
            description="urgent replacement pump",
            department="plant",
            amount=Decimal("1200.00"),
            raised_by="D. Whitcombe",
            raised_on=date(2026, 11, 29),
            supplier="Harbour Metals",
            policy_breaches=("rush order",),
        ),
        PurchaseOrder(
            reference="PO-1046",
            description="packaging film, annual",
            department="warehouse",
            amount=Decimal("38000.00"),
            raised_by="S. Idris",
            raised_on=date(2026, 11, 20),
            supplier="Brightwater Packaging",
        ),
        PurchaseOrder(
            reference="PO-1047",
            description="plant maintenance, quarterly",
            department="plant",
            amount=Decimal("27500.00"),
            raised_by="D. Whitcombe",
            raised_on=date(2026, 11, 27),
            supplier="Corrigan Engineering",
        ),
        PurchaseOrder(
            reference="PO-1048",
            description="protective clothing, ten sets",
            department="warehouse",
            amount=Decimal("320.00"),
            raised_by="S. Idris",
            raised_on=date(2026, 11, 28),
            supplier="Pelham Textiles",
        ),
        PurchaseOrder(
            reference="PO-1049",
            description="pallet delivery, out of hours",
            department="warehouse",
            amount=Decimal("14200.00"),
            raised_by="S. Idris",
            raised_on=date(2026, 11, 21),
            supplier="Kestrel Freight",
            policy_breaches=("single quote",),
        ),
        PurchaseOrder(
            reference="PO-1050",
            description="fixings, assorted, three orders",
            department="building supplies",
            amount=Decimal("4900.00"),
            raised_by="A. Fenwick",
            raised_on=date(2026, 11, 25),
            supplier="Whitlock Fixings",
            policy_breaches=("split purchase",),
        ),
        PurchaseOrder(
            reference="PO-1051",
            description="glass, curtain wall units",
            department="contracts",
            amount=Decimal("8900.00"),
            raised_by="J. Baladi",
            raised_on=date(2026, 11, 17),
            supplier="Marchmont Contracts",
        ),
        PurchaseOrder(
            reference="PO-1052",
            description="castings, machine beds",
            department="plant",
            amount=Decimal("7400.00"),
            raised_by="D. Whitcombe",
            raised_on=date(2026, 11, 30),
            supplier="Corrigan Engineering",
        ),
        PurchaseOrder(
            reference="PO-1053",
            description="yard resurfacing",
            department="property",
            amount=Decimal("18500.00"),
            raised_by="J. Baladi",
            raised_on=date(2026, 11, 12),
            supplier="Kestrel Freight",
        ),
        PurchaseOrder(
            reference="PO-1054",
            description="office cleaning, annual",
            department="property",
            amount=Decimal("4100.00"),
            raised_by="J. Baladi",
            raised_on=date(2026, 11, 14),
            supplier="Whitlock Fixings",
        ),
    ]


def main() -> None:
    the_queue = queue(
        build_orders(),
        policy=POLICY,
        as_of=AS_OF,
        suppliers=SUPPLIERS,
        approvals_given={
            "PO-1041": 2,
            "PO-1042": 1,
            "PO-1043": 2,
            "PO-1044": 3,
            "PO-1046": 1,
            "PO-1047": 1,
            "PO-1048": 1,
            "PO-1049": 1,
            "PO-1051": 1,
        },
        rejected={"PO-1053"},
    )

    print(render_summary(the_queue))
    print(render_queue(the_queue))
    print(render_stuck(the_queue))
    print(render_by_role(the_queue))

    if the_queue.stuck:
        print(render_detail(the_queue, the_queue.stuck[0]))


if __name__ == "__main__":
    main()
