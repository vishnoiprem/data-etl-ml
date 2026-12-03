#!/usr/bin/env python3
"""The worked example.

Eight categories of spending, and what bringing each of them under
management would be worth.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sug import (  # noqa: E402
    Benchmark,
    Category,
    Gap,
    Policy,
    plan,
    render_report,
)

POLICY = Policy(
    material_amount=5_000.0,
    horizon_months=12,
    capture_rate=0.50,
    max_suppliers=3,
)

#: Print. Bought ad-hoc from four suppliers, no contract, no quote.
#: The classic maverick spend, and the biggest gap in the book.
PRINT = Category(
    name="print",
    annual_spend=240_000.0,
    actual_price=120.0,
    benchmark=Benchmark(price=96.00, quality="same_product", alternatives=4),
    gap=Gap.NO_CONTRACT,
    supplier_count=4,
    off_contract_share=0.85,
    remediation_cost=8_000.0,
)

#: Temporary labour. The agency marks it up, and the business has
#: never asked what the work costs without them.
TEMP_LABOUR = Category(
    name="temporary labour",
    annual_spend=520_000.0,
    actual_price=42.0,
    benchmark=Benchmark(price=31.00, quality="same_category", alternatives=3),
    gap=Gap.NO_QUOTE,
    supplier_count=2,
    off_contract_share=0.90,
    remediation_cost=25_000.0,
)

#: IT hardware. Contracted, but the contract runs out next quarter and
#: the business has not priced the renewal.
IT_HARDWARE = Category(
    name="it hardware",
    annual_spend=310_000.0,
    actual_price=1_450.0,
    benchmark=Benchmark(price=1_310.00, quality="same_product", alternatives=5),
    gap=Gap.ABOVE_BENCHMARK,
    supplier_count=2,
    off_contract_share=0.30,
    remediation_cost=6_000.0,
)

#: Cleaning. Spread across nine suppliers because each of them does a
#: different building.
CLEANING = Category(
    name="cleaning",
    annual_spend=96_000.0,
    actual_price=26.0,
    benchmark=Benchmark(price=22.00, quality="same_product", alternatives=2),
    gap=Gap.TOO_MANY_SUPPLIERS,
    supplier_count=9,
    off_contract_share=1.00,
    remediation_cost=12_000.0,
)

#: Marketing. The biggest single line, a lump sum with no unit price.
#: Nobody can say what a percentage of it is, which is exactly the
#: problem: the business believes a fifth of it is addressable, and
#: has never done anything about it.
MARKETING = Category(
    name="marketing",
    annual_spend=1_400_000.0,
    actual_price=0.0,
    benchmark=Benchmark(
        quality="same_category",
        alternatives=2,
        addressable_share=0.20,
    ),
    gap=Gap.NOT_CATEGORISED,
    supplier_count=14,
    off_contract_share=1.00,
    remediation_cost=60_000.0,
    lump_sum=True,
)

#: Electricity. A regulated price with one supplier: there is nowhere
#: for the price to go, so the difference is not a saving.
ELECTRICITY = Category(
    name="electricity",
    annual_spend=88_000.0,
    actual_price=0.22,
    benchmark=Benchmark(price=0.17, quality="same_product", alternatives=0),
    gap=Gap.ABOVE_BENCHMARK,
    supplier_count=1,
    off_contract_share=1.00,
    remediation_cost=0.0,
)

#: Software licences. Already under an agreement, so the price has
#: been negotiated and there is no gap to report.
SOFTWARE = Category(
    name="software licences",
    annual_spend=180_000.0,
    actual_price=1.00,
    benchmark=Benchmark(price=0.85, quality="same_product", alternatives=3),
    gap=Gap.NO_CONTRACT,
    supplier_count=6,
    off_contract_share=0.00,
    remediation_cost=0.0,
)

#: Freight. The business pays more per kilo than a benchmark that is
#: for a different kind of shipment, so the difference is not a saving
#: it can take.
FREIGHT = Category(
    name="freight",
    annual_spend=420_000.0,
    actual_price=2.40,
    benchmark=Benchmark(price=1.90, quality="different_service", alternatives=3),
    gap=Gap.ABOVE_BENCHMARK,
    supplier_count=4,
    off_contract_share=0.40,
    remediation_cost=5_000.0,
)

BOOK = plan(
    (
        PRINT,
        TEMP_LABOUR,
        IT_HARDWARE,
        CLEANING,
        MARKETING,
        ELECTRICITY,
        SOFTWARE,
        FREIGHT,
    ),
    POLICY,
)


def main() -> int:
    print(render_report(BOOK))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
