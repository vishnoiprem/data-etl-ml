"""The worked example.

Five suppliers, five notices, five different situations. Read the output
critically: it is the only way to find out whether the tool is any good.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from pxinc import Line, Notice, Policy, plan, render_report  # noqa: E402

TODAY = date(2026, 11, 1)

POLICY = Policy(
    decision_lead_days=30,
    contract_min_notice_days=90,
    material_amount=500.0,
)

NOTICES = [
    Notice(
        supplier_name="Harlington Cloud",
        lines=(
            Line(
                line_name="hosting",
                current_price=87_000.0,
                requested_increase_pct=9.0,
                contract_cap_pct=3.0,
                benchmark_increase_pct=3.5,
            ),
            Line(
                line_name="licence",
                current_price=1_000.0,
                requested_increase_pct=12.0,
                contract_cap_pct=3.0,
                benchmark_increase_pct=3.5,
            ),
        ),
        effective_date=date(2026, 12, 15),
        notice_days=60,
        received_date=date(2026, 10, 16),
        budgeted_spend=88_000.0,
    ),
    Notice(
        supplier_name="Marchmont Facilities",
        lines=(
            Line(
                line_name="cleaning contract",
                current_price=42_000.0,
                requested_increase_pct=6.0,
                contract_cap_pct=4.0,
                benchmark_increase_pct=2.5,
            ),
        ),
        effective_date=date(2027, 1, 31),
        notice_days=120,
        received_date=date(2026, 10, 1),
        budgeted_spend=41_000.0,
    ),
    Notice(
        supplier_name="Oakhurst Advisory",
        lines=(
            Line(
                line_name="retainer",
                current_price=180_000.0,
                requested_increase_pct=8.0,
            ),
        ),
        effective_date=date(2026, 12, 20),
        notice_days=90,
        received_date=date(2026, 9, 21),
        budgeted_spend=180_000.0,
    ),
    Notice(
        supplier_name="Fenwick Logistics",
        lines=(
            Line(
                line_name="pallet handling",
                current_price=64_000.0,
                requested_increase_pct=7.5,
                contract_cap_pct=5.0,
                benchmark_increase_pct=6.0,
            ),
            Line(
                line_name="fuel surcharge",
                current_price=12_000.0,
                requested_increase_pct=40.0,
                contract_cap_pct=5.0,
                benchmark_increase_pct=6.0,
            ),
        ),
        effective_date=date(2026, 11, 5),
        notice_days=30,
        received_date=date(2026, 10, 6),
        budgeted_spend=74_000.0,
    ),
    Notice(
        supplier_name="Calder & Sons",
        lines=(
            Line(
                line_name="components",
                current_price=15_000.0,
                requested_increase_pct=2.0,
                contract_cap_pct=3.0,
                benchmark_increase_pct=2.5,
            ),
        ),
        effective_date=date(2027, 1, 1),
        notice_days=90,
        received_date=date(2026, 10, 3),
        budgeted_spend=15_000.0,
    ),
]


def main() -> None:
    book = plan(NOTICES, POLICY, as_of=TODAY)
    print(render_report(book))


if __name__ == "__main__":
    main()
