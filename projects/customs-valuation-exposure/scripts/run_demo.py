#!/usr/bin/env python3
"""Run the tool over a worked book and print the report.

The book has one shipment of each kind of exposure, so the report
shows every branch of the judgement.

    python3 scripts/run_demo.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from cvl import Adjustments, Policy, Valuation, assess  # noqa: E402
from cvl.report import render_report  # noqa: E402

POLICY = Policy(
    revaluation_threshold=1.05,
    credibility_threshold=1.25,
    cover_threshold=0.50,
    related_party_scrutiny=True,
)


def main() -> None:
    """Build the book and print it."""
    valuations = (
        # An unrelated seller, an unrelated buyer, and the price is
        # accepted. Nothing to do.
        Valuation(
            valuation_id="V-1001",
            description="frozen concentrated orange juice",
            origin_country="Brazil",
            tariff_code="2009.12",
            related_party=False,
            declared_unit_price=1_800.0,
            quantity=2_000.0,
            duty_rate=0.06,
            duty_paid=216_000.0,
            note="our orange juice programme",
        ),
        # The seller is related and the declared price is well below
        # what an unrelated buyer would pay. The authority will
        # revalue the goods and the duty goes up.
        Valuation(
            valuation_id="V-1002",
            description="aluminium sheet coils",
            origin_country="India",
            tariff_code="7606.11",
            related_party=True,
            declared_unit_price=1_000.0,
            quantity=500.0,
            duty_rate=0.08,
            fair_unit_value=1_200.0,
            duty_paid=40_000.0,
            note="our roofing line, bought from our own plant",
        ),
        # The seller is related and the price has not been supported.
        # There is nothing to value the shipment from either, so the
        # price cannot be used at all.
        Valuation(
            valuation_id="V-1003",
            description="stainless steel butt weld fittings",
            origin_country="China",
            tariff_code="7307.29",
            related_party=True,
            declared_unit_price=6.0,
            quantity=4_000.0,
            duty_rate=0.10,
            duty_paid=2_400.0,
            note="the fittings we build frames with",
        ),
        # There was no sale to value, so the value has to be rebuilt
        # from the resale price and the margin.
        Valuation(
            valuation_id="V-1004",
            description="precision moulded plastic housings",
            origin_country="Malaysia",
            tariff_code="3926.90",
            related_party=False,
            declared_unit_price=0.0,
            quantity=10_000.0,
            duty_rate=0.05,
            resale_unit_price=25.0,
            resale_margin=0.30,
            duty_paid=0.0,
            note="supplied free to the works that assemble them",
        ),
        # An unrelated seller, an unrelated buyer, and the price is
        # accepted -- but the duty on it has not been paid. The
        # valuation is not the problem; the bill is.
        Valuation(
            valuation_id="V-1006",
            description="woven polyester filtration cloth",
            origin_country="Turkey",
            tariff_code="5602.11",
            related_party=False,
            declared_unit_price=12.0,
            quantity=25_000.0,
            duty_rate=0.08,
            duty_paid=0.0,
            note="the duty has not been settled yet",
        ),
        # The adjustments the authority adds to the price: a royalty
        # the buyer has to pay to use the goods, and the seller's
        # costs of packing them.
        Valuation(
            valuation_id="V-1005",
            description="branded pharmaceutical formulations",
            origin_country="Switzerland",
            tariff_code="3004.90",
            related_party=False,
            declared_unit_price=500.0,
            quantity=1_000.0,
            duty_rate=0.04,
            adjustments=Adjustments(
                royalties=50.0,
                packing=8.0,
            ),
            duty_paid=22_320.0,
            note="the licence fee and the packing go on top of the price",
        ),
    )

    book = assess(valuations, POLICY)
    print(render_report(book))


if __name__ == "__main__":
    main()
