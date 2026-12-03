#!/usr/bin/env python3
"""Break the code on purpose, and check the tests notice.

Every defect that was found while building this project is listed
below. Each one is a real mistake that was made, found by running the
thing and reading the output, and fixed. The fix is in the source
code; the test is the guard.

This script puts each defect back, runs the suite, and checks that the
suite fails. A defect that the suite still passes is not guarded by
anything, and the guard has to be written before the project is
finished.

The rule that keeps this honest: a revert that changes no behaviour
passes the suite, and a test that asserts a figure appears *somewhere*
passes whatever the total says. Both are failures here, not passes.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# (label, file relative to the project root, old text, new text)
REVERTS: list[tuple[str, str, str, str]] = [
    (
        "the tier figures are gross billings while the headline is net of sales tax",
        "src/saas_pricing_calculator/model.py",
        "        gross_per_customer = tier.bill(avg_units)\n"
        "        revenue_per_customer = gross_per_customer * (1.0 - tax_rate)",
        "        gross_per_customer = tier.bill(avg_units)\n"
        "        revenue_per_customer = gross_per_customer",
    ),
    (
        "the headline mrr charges the sales tax a second time",
        "src/saas_pricing_calculator/model.py",
        "    net_revenue = sum(e.monthly_revenue for e in economics)",
        "    net_revenue = sum(e.monthly_revenue for e in economics)\n"
        "    net_revenue -= net_revenue * inputs.sales_tax_rate",
    ),
    (
        "the tier margin is measured on the gross revenue",
        "src/saas_pricing_calculator/model.py",
        "            margin = (revenue_per_customer - cost_per_customer) / revenue_per_customer",
        "            margin = (gross_per_customer - cost_per_customer) / gross_per_customer",
    ),
    (
        "the tier gross margin method ignores the sales tax",
        "src/saas_pricing_calculator/model.py",
        "        revenue = self.bill(units_used) * (1.0 - sales_tax_rate)",
        "        revenue = self.bill(units_used)",
    ),
    (
        "the time to break even divides by the whole customer base",
        "src/saas_pricing_calculator/recommend.py",
        "                    \"months_to_breakeven\": (\n"
        "                        int(breakeven_months) if breakeven_months is not None else None\n"
        "                    ),",
        "                    \"months_to_breakeven\": (\n"
        "                        round(snap.breakeven_customers / max(1, snap.total_customers) * 12, 1)\n"  # noqa: E501
        "                        if snap.total_customers > 0\n"
        "                        else None\n"
        "                    ),",
    ),
    (
        "the time to break even ignores the churn rate",
        "src/saas_pricing_calculator/model.py",
        "        for name in customers:\n            customers[name] *= 1.0 - inputs.monthly_churn_rate",  # noqa: E501
        "        for name in customers:\n            customers[name] *= 1.0",
    ),
    (
        "the time to break even ignores the growth plan",
        "src/saas_pricing_calculator/model.py",
        "        if new_customers_per_month:\n"
        "            total_current = sum(customers.values())",
        "        if False:\n"
        "            total_current = sum(customers.values())",
    ),
    (
        "a business that is already profitable is reported as breaking even in month one",
        "src/saas_pricing_calculator/model.py",
        "    if gross_profit_now(inputs) - inputs.fixed_monthly_costs >= 0:\n        return None",
        "    if False:\n        return None",
    ),
    (
        "the growth plan is dropped when prices are scaled",
        "src/saas_pricing_calculator/model.py",
        "        new_customers_per_month=inputs.new_customers_per_month,\n    )",
        "        new_customers_per_month=0,\n    )",
    ),
    (
        "the churn rate is dropped when prices are scaled",
        "src/saas_pricing_calculator/model.py",
        "        monthly_churn_rate=inputs.monthly_churn_rate,",
        "        monthly_churn_rate=0.0,",
    ),
    (
        "the forecast ignores the growth plan on the business",
        "src/saas_pricing_calculator/report.py",
        "    if new_customers_per_month is None:\n        new_customers_per_month = inputs.new_customers_per_month",  # noqa: E501
        "    if new_customers_per_month is None:\n        new_customers_per_month = 0",
    ),
    (
        "the advice says nothing about the time to break even",
        "src/saas_pricing_calculator/recommend.py",
        "                detail=reason + \" \" + breakeven_note,",
        "                detail=reason,",
    ),
    (
        "the advice never says that a shrinking business never breaks even",
        "src/saas_pricing_calculator/recommend.py",
        "                    \"With no new customers coming in and \"\n"
        "                    f\"{inputs.monthly_churn_rate:.1%} monthly churn, the \"\n"
        "                    \"customer base only shrinks: the business never reaches \"\n"
        "                    \"break-even. Growth is the only way out.\"",
        "                    \"With no new customers coming in and \"\n"
        "                    f\"{inputs.monthly_churn_rate:.1%} monthly churn, the \"\n"
        "                    \"customer base only shrinks: the business reaches \"\n"
        "                    \"break-even in month 12. Growth is the only way out.\"",
    ),
    (
        "the tier table does not print a total row",
        "src/saas_pricing_calculator/report.py",
        "        total_tier_mrr = sum(e.monthly_revenue for e in snap.tier_economics)\n"
        "        lines.append(\n"
        "            f\"  {'total':<12}{snap.total_customers:>6}{'':>11}{'':>9}\"\n"
        "            f\"{total_tier_mrr:>13,.2f}\"\n"
        "        )",
        "        total_tier_mrr = sum(e.monthly_revenue for e in snap.tier_economics)",
    ),
    (
        "the gap finding does not say whether the plan closes it",
        "src/saas_pricing_calculator/recommend.py",
        "        if net_new_per_month <= 0:\n"
        "            plan_note = (\n"
        "                f\"The current plan does not get you there: \"",
        "        if False:\n"
        "            plan_note = (\n"
        "                f\"The current plan does not get you there: \"",
    ),
    (
        "the gap finding never says the plan is losing customers",
        "src/saas_pricing_calculator/recommend.py",
        "                f\"{abs(net_new_per_month):.0f} fewer every month. The gap \"\n"
        "                \"only gets wider.\"",
        "                f\"{abs(net_new_per_month):.0f} fewer every month. The gap \"\n"
        "                \"closes eventually.\"",
    ),
    (
        "the growth plan is not carried on the business",
        "src/saas_pricing_calculator/model.py",
        "    months: int = 12\n    new_customers_per_month: int = 0",
        "    months: int = 12",
    ),
]


def run_suite(project: Path) -> tuple[bool, str]:
    """Run the test suite in the project. Returns (passed, output)."""
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        cwd=project,
        capture_output=True,
        text=True,
        timeout=300,
    )
    return completed.returncode == 0, completed.stdout + completed.stderr


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "saas-pricing-calculator"
        shutil.copytree(
            ROOT,
            base,
            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "*.pyc"),
        )

        print("baseline: suite passes")
        ok, output = run_suite(base)
        if not ok:
            print(output)
            print("  BROKEN       the suite does not pass before anything is broken")
            return 1

        caught = 0
        uncaught: list[str] = []

        for label, relpath, old, new in REVERTS:
            target = base / relpath
            original = target.read_text()
            if old not in original:
                uncaught.append(f"{label} (the code to break is not there)")
                print(f"  NOT GUARDED {label} (the code to break is not there)")
                continue

            target.write_text(original.replace(old, new, 1))
            ok, output = run_suite(base)
            target.write_text(original)

            if ok:
                uncaught.append(label)
                print(f"  NOT GUARDED {label} again")
            else:
                caught += 1
                print(f"  caught      {label} again")

        print()
        print(f"{caught} of {len(REVERTS)} defects are guarded by a test")

        if uncaught:
            print()
            print("these defects are not guarded by anything:")
            for label in uncaught:
                print(f"  - {label}")
            return 1

        print("every defect found while building this is guarded by a test")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
