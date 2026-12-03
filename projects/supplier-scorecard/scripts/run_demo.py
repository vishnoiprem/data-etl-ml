"""The demo: the suppliers a building supplies merchant buys from.

Eight suppliers, and every case that matters:

- a supplier who is late on every order and is the most expensive
  problem in the book, so it is the one to deal with first
- a supplier the business depends on, who is bad enough to replace,
  and who therefore cannot be replaced
- a supplier whose worst part is below the critical score, so it is
  escalated rather than reviewed
- a supplier who is a little below the target on one part, so it is
  worth a conversation and nothing more
- a supplier the business depends on, who is only a little below the
  target, so it is managed
- a supplier who scores badly but only on a small spend, so the money
  is not where the trouble is
- a supplier with almost no order history, whose score does not yet
  mean anything
- a supplier who is fine on everything
"""

from __future__ import annotations

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from suppliers import (  # noqa: E402
    DeliveryRecord,
    ScorecardPolicy,
    SupplierRecord,
    book,
    render_detail,
    render_problems,
    render_ranking,
    render_summary,
)

POLICY = ScorecardPolicy(
    target_score=80.0,
    critical_score=60.0,
    late_grace_days=1,
    minimum_spend=Decimal("10000.00"),
    minimum_deliveries=3,
    cost_of_delay=Decimal("0.005"),
    replace_below=50.0,
)


def delivery(
    reference: str,
    description: str,
    value: Decimal,
    promised: date,
    delivered: date,
    correct: bool = True,
    chases: int = 0,
) -> DeliveryRecord:
    return DeliveryRecord(
        reference=reference,
        description=description,
        value=value,
        promised_on=promised,
        delivered_on=delivered,
        correct=correct,
        chases=chases,
    )


def build_suppliers() -> list[SupplierRecord]:
    """The book."""
    return [
        SupplierRecord(
            name="Marchmont Contracts",
            category="delivery and haulage",
            annual_spend=Decimal("192000.00"),
            market_price=Decimal("184000.00"),
            responsiveness_score=88.0,
            critical=True,
            years_supplying=6,
            deliveries=(
                delivery(
                    "DN-4401", "pallet delivery, north yard", Decimal("24000.00"),
                    date(2026, 3, 2), date(2026, 3, 4), chases=1,
                ),
                delivery(
                    "DN-4402", "pallet delivery, south yard", Decimal("32000.00"),
                    date(2026, 4, 8), date(2026, 4, 14), chases=2,
                ),
                delivery(
                    "DN-4403", "pallet delivery, north yard", Decimal("28000.00"),
                    date(2026, 5, 6), date(2026, 5, 12), chases=2,
                ),
                delivery(
                    "DN-4404", "pallet delivery, south yard", Decimal("36000.00"),
                    date(2026, 6, 4), date(2026, 6, 11), chases=1,
                ),
                delivery(
                    "DN-4405", "pallet delivery, north yard", Decimal("40000.00"),
                    date(2026, 7, 2), date(2026, 7, 9), chases=2,
                ),
            ),
            notes="The only haulier who can do the north yard at short notice.",
        ),
        SupplierRecord(
            name="Whitlock Fixings",
            category="site consumables",
            annual_spend=Decimal("86000.00"),
            market_price=Decimal("82000.00"),
            responsiveness_score=95.0,
            years_supplying=4,
            deliveries=(
                delivery(
                    "DN-4406", "fixings, assorted", Decimal("21000.00"),
                    date(2026, 3, 10), date(2026, 3, 10),
                ),
                delivery(
                    "DN-4407", "fixings, assorted", Decimal("22000.00"),
                    date(2026, 4, 14), date(2026, 4, 14),
                ),
                delivery(
                    "DN-4408", "fixings, assorted", Decimal("21000.00"),
                    date(2026, 5, 12), date(2026, 5, 12),
                ),
                delivery(
                    "DN-4409", "fixings, assorted", Decimal("22000.00"),
                    date(2026, 6, 9), date(2026, 6, 10),
                ),
            ),
        ),
        SupplierRecord(
            name="Redfern Hardware",
            category="timber and sheet goods",
            annual_spend=Decimal("384000.00"),
            market_price=Decimal("296000.00"),
            responsiveness_score=74.0,
            years_supplying=2,
            deliveries=(
                delivery(
                    "DN-4410", "timber, six month", Decimal("96000.00"),
                    date(2026, 3, 4), date(2026, 3, 9),
                ),
                delivery(
                    "DN-4411", "sheet goods, six month", Decimal("88000.00"),
                    date(2026, 4, 6), date(2026, 4, 15),
                ),
                delivery(
                    "DN-4412", "timber, six month", Decimal("102000.00"),
                    date(2026, 5, 5), date(2026, 5, 6),
                ),
                delivery(
                    "DN-4413", "sheet goods, six month", Decimal("98000.00"),
                    date(2026, 6, 3), date(2026, 6, 9),
                ),
            ),
        ),
        SupplierRecord(
            name="Harbour Metals",
            category="steel stockholding",
            annual_spend=Decimal("152000.00"),
            market_price=Decimal("150000.00"),
            responsiveness_score=62.0,
            critical=True,
            years_supplying=9,
            deliveries=(
                delivery(
                    "DN-4414", "steel sections", Decimal("38000.00"),
                    date(2026, 3, 6), date(2026, 3, 6),
                ),
                delivery(
                    "DN-4415", "steel sections", Decimal("38000.00"),
                    date(2026, 4, 7), date(2026, 4, 7),
                ),
                delivery(
                    "DN-4416", "steel sections", Decimal("38000.00"),
                    date(2026, 5, 5), date(2026, 5, 5),
                ),
                delivery(
                    "DN-4417", "steel sections", Decimal("38000.00"),
                    date(2026, 6, 4), date(2026, 6, 4),
                ),
            ),
            notes="Nobody else holds this grade in the county.",
        ),
        SupplierRecord(
            name="Kestrel Freight",
            category="out-of-hours pallet delivery",
            annual_spend=Decimal("5800.00"),
            market_price=None,
            responsiveness_score=70.0,
            years_supplying=1,
            deliveries=(
                delivery(
                    "DN-4418", "out of hours, twice weekly", Decimal("2900.00"),
                    date(2026, 5, 4), date(2026, 5, 8),
                ),
                delivery(
                    "DN-4419", "out of hours, twice weekly", Decimal("2900.00"),
                    date(2026, 6, 2), date(2026, 6, 9),
                ),
            ),
        ),
        SupplierRecord(
            name="Brightwater Packaging",
            category="packaging film",
            annual_spend=Decimal("38000.00"),
            market_price=Decimal("36000.00"),
            responsiveness_score=81.0,
            years_supplying=1,
            deliveries=(
                delivery(
                    "DN-4420", "film, annual", Decimal("19000.00"),
                    date(2026, 3, 9), date(2026, 3, 9),
                ),
                delivery(
                    "DN-4421", "film, annual", Decimal("19000.00"),
                    date(2026, 4, 7), date(2026, 4, 8),
                ),
            ),
        ),
        SupplierRecord(
            name="Corrigan Engineering",
            category="plant maintenance",
            annual_spend=Decimal("110000.00"),
            market_price=Decimal("104000.00"),
            responsiveness_score=90.0,
            years_supplying=3,
            deliveries=(
                delivery(
                    "DN-4422", "quarterly service", Decimal("27500.00"),
                    date(2026, 3, 11), date(2026, 3, 11),
                ),
                delivery(
                    "DN-4423", "quarterly service", Decimal("27500.00"),
                    date(2026, 4, 13), date(2026, 4, 13),
                ),
                delivery(
                    "DN-4424", "quarterly service", Decimal("27500.00"),
                    date(2026, 5, 12), date(2026, 5, 12),
                ),
                delivery(
                    "DN-4425", "emergency callout", Decimal("27500.00"),
                    date(2026, 6, 8), date(2026, 6, 8),
                ),
            ),
        ),
        SupplierRecord(
            name="Pelham Textiles",
            category="protective clothing",
            annual_spend=Decimal("14400.00"),
            market_price=Decimal("12000.00"),
            responsiveness_score=92.0,
            years_supplying=5,
            deliveries=(
                delivery(
                    "DN-4426", "workwear, quarterly", Decimal("3600.00"),
                    date(2026, 3, 16), date(2026, 3, 18), correct=False,
                ),
                delivery(
                    "DN-4427", "workwear, quarterly", Decimal("3600.00"),
                    date(2026, 4, 20), date(2026, 4, 21),
                ),
                delivery(
                    "DN-4428", "workwear, quarterly", Decimal("3600.00"),
                    date(2026, 5, 18), date(2026, 5, 20),
                ),
                delivery(
                    "DN-4429", "workwear, quarterly", Decimal("3600.00"),
                    date(2026, 6, 15), date(2026, 6, 17),
                ),
            ),
        ),
    ]


def main() -> None:
    the_book = book(build_suppliers(), policy=POLICY)

    print(render_summary(the_book))
    print(render_ranking(the_book))
    print(render_problems(the_book))

    costliest = the_book.ranked_by_cost[0]
    if costliest.total_cost > 0:
        print(render_detail(costliest))


if __name__ == "__main__":
    main()
