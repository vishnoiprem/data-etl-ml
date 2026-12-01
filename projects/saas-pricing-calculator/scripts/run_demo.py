#!/usr/bin/env python3
"""
run_demo.py -- the end-to-end walkthrough.

Runs a realistic SaaS business through the model and prints the advice.
Add --report-only to write the same output to reports/.
"""

from __future__ import annotations

import argparse
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from saas_pricing_calculator import (  # noqa: E402
    BusinessInputs,
    Tier,
    render_full,
)


def sample_business(new_customers_per_month: int = 25) -> BusinessInputs:
    """A mid-size SaaS business with three tiers."""
    return BusinessInputs(
        tiers=(
            Tier(
                name="Starter",
                monthly_price=19.0,
                included_units=1,
                cost_per_unit=1.20,
                target_segment="Solo users and side projects",
            ),
            Tier(
                name="Team",
                monthly_price=49.0,
                included_units=5,
                per_unit_price=8.0,
                max_units=25,
                cost_per_unit=1.60,
                target_segment="Small teams shipping to production",
            ),
            Tier(
                name="Business",
                monthly_price=199.0,
                included_units=15,
                per_unit_price=6.0,
                max_units=200,
                cost_per_unit=2.40,
                target_segment="Companies with compliance needs",
            ),
        ),
        customers_per_tier={"Starter": 820, "Team": 240, "Business": 46},
        units_per_customer={"Starter": 1, "Team": 7, "Business": 24},
        monthly_churn_rate=0.035,
        acquisition_cost=185.0,
        fixed_monthly_costs=62_000.0,
        sales_tax_rate=0.0,
        months=12,
        new_customers_per_month=new_customers_per_month,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report-only", action="store_true", help="write to reports/")
    parser.add_argument("--new-customers", type=int, default=25)
    args = parser.parse_args()

    inputs = sample_business(new_customers_per_month=args.new_customers)
    output = render_full(inputs)

    if args.report_only:
        reports = HERE.parent / "reports"
        reports.mkdir(exist_ok=True)
        path = reports / "pricing_report.txt"
        path.write_text(output)
        print(f"wrote {path}")
    else:
        print(output)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
