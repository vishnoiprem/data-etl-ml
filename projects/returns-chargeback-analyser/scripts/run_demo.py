#!/usr/bin/env python3
"""The worked example.

Six categories of returns and disputes, and what each one really costs.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rrc import (  # noqa: E402
    Case,
    Category,
    Policy,
    Reason,
    Reason_,
    plan,
    render_report,
)

POLICY = Policy(
    material_amount=500.0,
    horizon_months=12,
    fights_chargebacks=True,
)

#: A clothing line. The returns come back, most of them can be sold
#: again, and the wrong size is the big one.
CLOTHING = Category(
    name="clothing",
    case=Case.RETURN,
    margin_per_sale=18.0,
    appeal_win_rate=0.0,
    reasons=(
        Reason_(
            reason=Reason.WRONG_ITEM,
            count=140,
            refund_amount=42.0,
            goods_cost=16.0,
            handling_cost=2.50,
            postage_cost=4.50,
            second_sale_share=0.70,
            recoverable=0.0,
            fix_cost=4_000.0,
            fix_effectiveness=0.80,
        ),
        Reason_(
            reason=Reason.CHANGED_MIND,
            count=95,
            refund_amount=42.0,
            goods_cost=16.0,
            handling_cost=2.50,
            postage_cost=4.50,
            second_sale_share=0.70,
            recoverable=0.0,
        ),
        Reason_(
            reason=Reason.NOT_AS_DESCRIBED,
            count=38,
            refund_amount=42.0,
            goods_cost=16.0,
            handling_cost=2.50,
            postage_cost=4.50,
            second_sale_share=0.50,
            recoverable=0.0,
            # Rewriting the descriptions costs 2,000 and stops 90% of
            # them. It is worth doing, but it is not the best use of
            # the money -- the wrong item is a bigger number.
            fix_cost=2_000.0,
            fix_effectiveness=0.90,
        ),
    ),
)

#: A furniture line. Big goods, big refunds, and the wrong size is
#: mostly the business's own fault.
FURNITURE = Category(
    name="furniture",
    case=Case.RETURN,
    margin_per_sale=145.0,
    reasons=(
        Reason_(
            reason=Reason.WRONG_ITEM,
            count=28,
            refund_amount=420.0,
            goods_cost=180.0,
            handling_cost=22.0,
            postage_cost=35.0,
            resaleable=False,
            second_sale_share=0.0,
            recoverable=0.0,
            fix_cost=9_000.0,
            fix_effectiveness=0.75,
        ),
        Reason_(
            reason=Reason.DAMAGED_IN_TRANSIT,
            count=9,
            refund_amount=420.0,
            goods_cost=180.0,
            handling_cost=22.0,
            postage_cost=35.0,
            resaleable=False,
            second_sale_share=0.0,
            # The carrier replaces the damaged goods, so the business
            # gets the cost of the goods back -- not the refund, which
            # went to the customer and is gone.
            recoverable=180.0,
            fix_cost=1_500.0,
            fix_effectiveness=0.40,
        ),
        Reason_(
            reason=Reason.NOT_AS_DESCRIBED,
            count=11,
            refund_amount=420.0,
            goods_cost=180.0,
            handling_cost=22.0,
            postage_cost=35.0,
            resaleable=False,
            second_sale_share=0.0,
            recoverable=0.0,
            # Photographing and rewriting every description would cost
            # 120,000 and stop 95% of these. It would save 82,387.80
            # over a year, so it does not pay for itself, and the
            # business asked, so it is shown and turned down rather than
            # dropped in silence.
            fix_cost=120_000.0,
            fix_effectiveness=0.95,
        ),
    ),
)

#: Electronics sold on a card. The goods never come back.
ELECTRONICS = Category(
    name="electronics",
    case=Case.CHARGEBACK,
    margin_per_sale=62.0,
    appeal_win_rate=0.45,
    reasons=(
        Reason_(
            reason=Reason.FRAUD,
            count=34,
            refund_amount=310.0,
            goods_cost=140.0,
            handling_cost=0.0,
            postage_cost=0.0,
            resaleable=False,
            second_sale_share=0.0,
            recoverable=0.0,
            fix_cost=12_000.0,
            fix_effectiveness=0.25,
        ),
        Reason_(
            reason=Reason.NOT_RECEIVED,
            count=21,
            refund_amount=310.0,
            goods_cost=140.0,
            handling_cost=0.0,
            postage_cost=0.0,
            resaleable=False,
            second_sale_share=0.0,
            recoverable=0.0,
            fix_cost=3_000.0,
            fix_effectiveness=0.50,
        ),
    ),
)

#: Grocery. Nothing comes back and nothing can be sold again.
GROCERY = Category(
    name="grocery",
    case=Case.RETURN,
    margin_per_sale=4.20,
    reasons=(
        Reason_(
            reason=Reason.CHANGED_MIND,
            count=210,
            refund_amount=28.0,
            goods_cost=19.0,
            handling_cost=1.80,
            postage_cost=3.20,
            resaleable=False,
            second_sale_share=0.0,
            recoverable=0.0,
        ),
    ),
)

#: A subscription box. Late deliveries are the business's fault.
SUBSCRIPTION = Category(
    name="subscription boxes",
    case=Case.RETURN,
    margin_per_sale=11.0,
    reasons=(
        Reason_(
            reason=Reason.ARRIVED_LATE,
            count=64,
            refund_amount=34.0,
            goods_cost=15.0,
            handling_cost=2.00,
            postage_cost=5.00,
            second_sale_share=0.80,
            recoverable=0.0,
            fix_cost=6_000.0,
            fix_effectiveness=0.65,
        ),
        Reason_(
            reason=Reason.NO_REASON_GIVEN,
            count=41,
            refund_amount=34.0,
            goods_cost=15.0,
            handling_cost=2.00,
            postage_cost=5.00,
            second_sale_share=0.80,
            recoverable=0.0,
        ),
    ),
)

#: A cosmetics line sold to a business account. Hygiene goods never go
#: back on the shelf.
COSMETICS = Category(
    name="cosmetics trade",
    case=Case.RETURN,
    margin_per_sale=9.50,
    reasons=(
        Reason_(
            reason=Reason.DUPLICATE,
            count=52,
            refund_amount=22.0,
            goods_cost=8.0,
            handling_cost=1.20,
            postage_cost=2.80,
            resaleable=False,
            second_sale_share=0.0,
            recoverable=0.0,
            fix_cost=2_200.0,
            fix_effectiveness=0.55,
        ),
    ),
)

BOOK = plan(
    (CLOTHING, FURNITURE, ELECTRONICS, GROCERY, SUBSCRIPTION, COSMETICS),
    POLICY,
)


def main() -> int:
    print(render_report(BOOK))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
