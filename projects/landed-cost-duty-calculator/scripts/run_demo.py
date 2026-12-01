#!/usr/bin/env python3
"""Run the landed-cost calculator over a set of shipments.

The shipments below are chosen to exercise the rules that are easy to
get wrong: a shipment under the de minimis, a shipment bought in another
currency, a quote that adds up, a quote that is far out, a quote that
is *below* the parts, and a shipment whose freight rate nobody else in
the book is paying.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from lcc import Policy, Shipment, Tariff, book  # noqa: E402
from lcc.report import render_report  # noqa: E402

POLICY = Policy(
    material_amount=250.0,
    recovery_rate=0.70,
)

SHIPMENTS = (
    Shipment(
        reference="LC-2401",
        description="steel brackets, 40kg",
        quantity=100,
        goods_value=4_000.0,
        freight=350.0,
        insurance=40.0,
        handling=90.0,
        quoted_landed_cost=4_800.0,
        tariff=Tariff(origin="CN", classification="steel brackets", rate=0.05),
    ),
    Shipment(
        reference="LC-2402",
        description="cotton shirts, 12kg",
        quantity=200,
        goods_value=1_600.0,
        freight=180.0,
        quoted_landed_cost=1_780.0,
        tariff=Tariff(origin="IN", classification="cotton shirts", rate=0.12),
    ),
    Shipment(
        reference="LC-2403",
        description="laptops, 30kg",
        quantity=25,
        goods_value=18_000.0,
        freight=520.0,
        insurance=95.0,
        quoted_landed_cost=19_750.0,
        tariff=Tariff(origin="SG", classification="laptops", rate=0.0),
    ),
    Shipment(
        reference="LC-2404",
        description="porcelain mugs, 8kg",
        quantity=150,
        goods_value=600.0,
        freight=140.0,
        quoted_landed_cost=740.0,
        tariff=Tariff(origin="CN", classification="porcelain", rate=0.10),
    ),
    Shipment(
        reference="LC-2405",
        description="wine, 60kg",
        quantity=40,
        goods_value=9_000.0,
        freight=610.0,
        insurance=120.0,
        handling=200.0,
        quoted_landed_cost=10_800.0,
        tariff=Tariff(origin="FR", classification="wine", rate=0.18),
    ),
    Shipment(
        reference="LC-2406",
        description="optical lenses, 3kg",
        quantity=60,
        goods_value=2_400.0,
        freight=95.0,
        quoted_landed_cost=2_495.0,
        tariff=Tariff(origin="DE", classification="optical lenses", rate=0.03),
    ),
    Shipment(
        reference="LC-2407",
        description="oak flooring, 400kg",
        quantity=20,
        goods_value=7_500.0,
        freight=1_250.0,
        insurance=160.0,
        handling=310.0,
        quoted_landed_cost=9_220.0,
        tariff=Tariff(origin="PL", classification="oak flooring", rate=0.06),
    ),
    Shipment(
        reference="LC-2408",
        description="consulting hours, no freight",
        quantity=1,
        goods_value=5_000.0,
        quoted_landed_cost=None,
        tariff=None,
    ),
    Shipment(
        reference="LC-2409",
        description="hand tools, 25kg, bought in euros",
        quantity=300,
        goods_value=2_100.0,
        freight=260.0,
        quoted_landed_cost=2_510.0,
        tariff=Tariff(origin="DE", classification="hand tools", rate=0.04),
        exchange_rate=1.08,
    ),
    Shipment(
        reference="LC-2410",
        description="sample watches, under the de minimis",
        quantity=4,
        goods_value=380.0,
        freight=45.0,
        quoted_landed_cost=425.0,
        tariff=Tariff(
            origin="HK",
            classification="watches",
            rate=0.08,
            de_minimis=400.0,
        ),
    ),
    Shipment(
        reference="LC-2411",
        description="industrial valves, 90kg",
        quantity=120,
        goods_value=11_000.0,
        freight=880.0,
        insurance=140.0,
        handling=260.0,
        quoted_landed_cost=10_900.0,
        tariff=Tariff(origin="IT", classification="industrial valves", rate=0.05),
    ),
    Shipment(
        reference="LC-2412",
        description="canned tomatoes, 500kg",
        quantity=400,
        goods_value=2_800.0,
        freight=1_900.0,
        insurance=95.0,
        handling=180.0,
        quoted_landed_cost=4_975.0,
        tariff=Tariff(origin="ES", classification="canned tomatoes", rate=0.12),
    ),
)


def main() -> int:
    """Print the whole book."""
    the_book = book(SHIPMENTS, POLICY)
    print(render_report(the_book))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
