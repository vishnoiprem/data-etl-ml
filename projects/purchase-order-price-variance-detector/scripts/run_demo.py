#!/usr/bin/env python3
"""The worked example.

Eight purchase orders, and what each one cost against what the
business had agreed.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pov import (  # noqa: E402
    ContractLine,
    Policy,
    PurchaseOrder,
    book,
    render_report,
)

POLICY = Policy(
    material_amount=250.0,
    recovery_rate=0.85,
    unpriced_tolerance=0.10,
)

#: The contract. Steel bolts at 1,200 units for 2.40 a unit, with a
#: break at 5,000 units for 2.10.
BOLTS_CONTRACT = ContractLine(
    part="M12 bolt",
    quantity=1_200.0,
    unit_price=2.40,
    supplier="fastenworks",
    note="annual agreement",
)

BOLTS_BREAK = ContractLine(
    part="M12 bolt",
    quantity=5_000.0,
    unit_price=2.10,
    supplier="fastenworks",
    note="volume break",
)

#: Bearing housings, a single agreed price.
HOUSING_CONTRACT = ContractLine(
    part="bearing housing",
    quantity=500.0,
    unit_price=48.00,
    supplier="castworks",
)

#: Copper pipe, with a break.
PIPE_CONTRACT = ContractLine(
    part="copper pipe",
    quantity=1_000.0,
    unit_price=6.50,
    supplier="metalsco",
)

PIPE_BREAK = ContractLine(
    part="copper pipe",
    quantity=4_000.0,
    unit_price=5.80,
    supplier="metalsco",
)

BOOK = book(
    (
        # A big overpay: 2,000 bolts at 2.75 when the contract said
        # 2.40. This is the money the tool exists to find.
        PurchaseOrder(
            reference="PO-4417",
            part="M12 bolt",
            supplier="fastenworks",
            quantity=2_000.0,
            charged_unit_price=2.75,
            contract=BOLTS_CONTRACT,
        ),
        # A quantity break reached: the order is 5,000 units, so the
        # break price of 2.10 applies, not the contract price of 2.40.
        # The business was charged 2.10, which is right.
        PurchaseOrder(
            reference="PO-4402",
            part="M12 bolt",
            supplier="fastenworks",
            quantity=5_000.0,
            charged_unit_price=2.10,
            contract=BOLTS_CONTRACT,
        ),
        # A price that agrees. Nothing to do.
        PurchaseOrder(
            reference="PO-4388",
            part="bearing housing",
            supplier="castworks",
            quantity=500.0,
            charged_unit_price=48.00,
            contract=HOUSING_CONTRACT,
        ),
        # A quantity break reached, and the supplier did not apply it.
        # 6,000 units of pipe should be 5.80; they charged 6.50.
        PurchaseOrder(
            reference="PO-4395",
            part="copper pipe",
            supplier="metalsco",
            quantity=6_000.0,
            charged_unit_price=6.50,
            contract=PIPE_CONTRACT,
        ),
        # Undercharged. The supplier billed 2.30 against a contract at
        # 2.40. The invoice is wrong, and that is the finding.
        PurchaseOrder(
            reference="PO-4377",
            part="M12 bolt",
            supplier="fastenworks",
            quantity=1_000.0,
            charged_unit_price=2.30,
            contract=BOLTS_CONTRACT,
        ),
        # No agreed price at all. There is nothing to compare against,
        # and that is why it is worth saying.
        PurchaseOrder(
            reference="PO-4421",
            part="cable gland",
            supplier="electroworks",
            quantity=800.0,
            charged_unit_price=3.10,
            contract=None,
        ),
        # A short delivery, billed short. The variance is on the units
        # that were delivered, not the units that were ordered.
        PurchaseOrder(
            reference="PO-4360",
            part="bearing housing",
            supplier="castworks",
            quantity=1_000.0,
            charged_unit_price=48.00,
            contract=HOUSING_CONTRACT,
            delivered_quantity=950.0,
        ),
        # A small overpay: 300 units at 2.50 against 2.40 is 30.00
        # over, which is not worth an email on its own.
        PurchaseOrder(
            reference="PO-4390",
            part="M12 bolt",
            supplier="fastenworks",
            quantity=300.0,
            charged_unit_price=2.50,
            contract=BOLTS_CONTRACT,
        ),
    ),
    POLICY,
    breaks=(
        BOLTS_BREAK,
        PIPE_BREAK,
    ),
)


def main() -> int:
    print(render_report(BOOK))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
