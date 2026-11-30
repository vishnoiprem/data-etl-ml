"""The demo: three quotes for the same thing, and which to take.

A building supplies merchant wants 200 boxes of plasterboard. It asks
three suppliers to quote, and the three quotes do not say the same
thing:

- **Redfern Hardware** quote 8,100.00 for the lot, ex-works, tax
  included, payment in 30 days. The lowest price on the page, and
  not the lowest purchase: the transport has to be arranged and paid
  for, and it comes to more than the difference.
- **Marchmont Contracts** quote 8,400.00 for the lot, delivered, tax
  included, payment in 30 days, and they have never missed a
  delivery. The supplier in use.
- **Whitlock Fixings** quote 8,100.00 for the lot, delivered, tax
  included, but payment in 90 days and a 28 day lead time, so the
  goods arrive after the date they are needed.

And a fourth, **Bexley Foundry**, who quote 6,750.00 without tax and
without mentioning delivery. With the tax on, that is 8,100.00, and
the delivery is still to be found out.

The scenario has every case that matters:

- a quote with tax left out
- a quote that is ex-works rather than delivered
- a quote with payment terms that cost money
- a quote with a lead time that misses the date the goods are needed
- the incumbent supplier
"""

from __future__ import annotations

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from bid import (  # noqa: E402
    PurchasePolicy,
    Quote,
    Requirement,
    compare,
)
from bid.report import (  # noqa: E402
    render_comparison,
    render_recommendation,
    render_scorecard,
)

AS_OF = date(2026, 11, 30)

REQUIREMENT = Requirement(
    name="plasterboard",
    quantity=200,
    unit="boxes",
    needed_by=date(2026, 12, 20),
)

POLICY = PurchasePolicy(
    price_weight=50.0,
    lead_time_weight=20.0,
    payment_terms_weight=10.0,
    quality_weight=10.0,
    reliability_weight=10.0,
    sustainability_weight=0.0,
    cost_of_cash=0.10,
    target_lead_time_days=14,
    target_payment_days=30,
)


def build_quotes() -> list[Quote]:
    """What the four suppliers said."""
    return [
        Quote(
            supplier="Marchmont Contracts",
            unit_price=Decimal("42.00"),
            quantity=Decimal("200"),
            tax_included=True,
            delivery_cost=Decimal("0"),
            payment_days=30,
            lead_time_days=10,
            is_incumbent=True,
            quality_score=92.0,
            reliability_score=95.0,
            notes="the supplier in use",
        ),
        Quote(
            supplier="Redfern Hardware",
            unit_price=Decimal("40.50"),
            quantity=Decimal("200"),
            tax_included=True,
            delivery_cost=Decimal("620.00"),
            payment_days=30,
            lead_time_days=12,
            quality_score=90.0,
            reliability_score=88.0,
            notes="ex-works, the buyer has to arrange the transport",
        ),
        Quote(
            supplier="Whitlock Fixings",
            unit_price=Decimal("40.50"),
            quantity=Decimal("200"),
            tax_included=True,
            delivery_cost=Decimal("0"),
            payment_days=90,
            lead_time_days=28,
            quality_score=88.0,
            reliability_score=90.0,
            notes="cheapest delivered, but arrives late and wants 90 days to pay",
        ),
        Quote(
            supplier="Bexley Foundry",
            unit_price=Decimal("33.75"),
            quantity=Decimal("200"),
            tax_included=False,
            delivery_cost=Decimal("0"),
            payment_days=30,
            lead_time_days=12,
            quality_score=80.0,
            reliability_score=82.0,
            notes="quoted without tax",
        ),
    ]


def main() -> None:
    comparison = compare(REQUIREMENT, build_quotes(), policy=POLICY, as_of=AS_OF)

    print(render_recommendation(comparison))
    print(render_comparison(comparison))
    print(render_scorecard(comparison))


if __name__ == "__main__":
    main()
