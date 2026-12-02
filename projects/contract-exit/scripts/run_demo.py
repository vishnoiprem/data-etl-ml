"""The worked example.

Six contracts, six situations. Read the output critically: it is the
only way to find out whether the tool is any good.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from cxexit import Alternative, Contract, Policy, Replacement, plan, render_report  # noqa: E402

TODAY = date(2026, 11, 1)

POLICY = Policy(material_amount=1_000.0, exit_lead_days=30)

CONTRACTS = [
    (
        Contract(
            supplier_name="Harlington Cloud",
            contract_name="hosting",
            start_date=date(2025, 1, 1),
            end_date=date(2027, 1, 1),
            monthly_cost=8_700.0,
            months_used=22,
            penalty_months=3.0,
            notice_days=90,
        ),
        Alternative(
            replacement=Replacement.SUPPLIER,
            monthly_cost=7_500.0,
            lead_time_days=45,
            migration_cost=4_000.0,
            reason="the supplier missed three service levels this year",
        ),
    ),
    (
        Contract(
            supplier_name="Marchmont Facilities",
            contract_name="cleaning",
            start_date=date(2026, 3, 1),
            end_date=date(2028, 3, 1),
            monthly_cost=3_500.0,
            months_used=8,
            penalty_months=2.0,
            notice_days=60,
        ),
        Alternative(
            replacement=Replacement.IN_HOUSE,
            monthly_cost=2_900.0,
            lead_time_days=30,
            migration_cost=6_000.0,
            reason="the business has outgrown the contract",
        ),
    ),
    (
        Contract(
            supplier_name="Oakhurst Advisory",
            contract_name="strategy retainer",
            start_date=date(2026, 1, 1),
            end_date=date(2027, 1, 1),
            monthly_cost=15_000.0,
            months_used=10,
            penalty_months=3.0,
            notice_days=90,
        ),
        Alternative(replacement=Replacement.NONE),
    ),
    (
        Contract(
            supplier_name="Fenwick Logistics",
            contract_name="warehouse lease",
            start_date=date(2020, 4, 1),
            end_date=date(2030, 4, 1),
            monthly_cost=22_000.0,
            months_used=79,
            notice_days=None,
            can_terminate=False,
        ),
        Alternative(
            replacement=Replacement.SUPPLIER,
            monthly_cost=24_000.0,
            lead_time_days=180,
        ),
    ),
    (
        Contract(
            supplier_name="Calder & Sons",
            contract_name="components",
            start_date=date(2026, 6, 1),
            end_date=date(2027, 6, 1),
            monthly_cost=1_250.0,
            months_used=5,
            penalty_months=1.0,
            notice_days=30,
        ),
        Alternative(
            replacement=Replacement.SUPPLIER,
            monthly_cost=1_400.0,
            lead_time_days=20,
        ),
    ),
    (
        Contract(
            supplier_name="Marchwood Print",
            contract_name="catalogues",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 1),
            monthly_cost=4_000.0,
            months_used=10,
            penalty_months=1.0,
            notice_days=30,
        ),
        Alternative(
            replacement=Replacement.STOP,
            lead_time_days=0,
        ),
    ),
]


def main() -> None:
    book = plan(CONTRACTS, POLICY, as_of=TODAY)
    print(render_report(book))


if __name__ == "__main__":
    main()
