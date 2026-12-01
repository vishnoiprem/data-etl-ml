#!/usr/bin/env python3
"""Break the code on purpose, and check the tests notice.

Every defect that was found while building this project is listed
below. Each one is a real mistake that was made, found by running the
thing and reading the output, and fixed. The fix is in the source
code; the test is the guard.

This script puts each defect back, runs the suite, and checks that
the suite fails. A defect that the suite still passes is not guarded by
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
        "the value is the revenue rather than the margin",
        "src/lifetime_value/engine.py",
        "    revenue = sum((p.revenue for p in own), Decimal(\"0\"))\n"
        "    cost_to_serve = sum((p.cost_to_serve for p in own), Decimal(\"0\"))\n"
        "    margin = revenue - cost_to_serve",
        "    revenue = sum((p.revenue for p in own), Decimal(\"0\"))\n"
        "    cost_to_serve = sum((p.cost_to_serve for p in own), Decimal(\"0\"))\n"
        "    margin = revenue",
    ),
    (
        "the discount is not counted against the customer",
        "src/lifetime_value/engine.py",
        "    discount_cost = sum(\n"
        "        (d.amount for d in discounts if d.customer_id == customer.customer_id),\n"
        "        Decimal(\"0\"),\n"
        "    )",
        "    discount_cost = Decimal(\"0\")",
    ),
    (
        "a churned customer keeps earning after they left",
        "src/lifetime_value/engine.py",
        "        churn_month = last_month.strftime(\"%Y-%m\")\n"
        "        own = [p for p in own if p.month <= churn_month]",
        "        churn_month = last_month.strftime(\"%Y-%m\")",
    ),
    (
        "a customer who churned in their first month has no lifetime at all",
        "src/lifetime_value/engine.py",
        "        lifetime_months = max(lifetime_months, 1)",
        "        lifetime_months = lifetime_months",
    ),
    (
        "the payback is always reported, even when the money never came back",
        "src/lifetime_value/engine.py",
        "    if running >= acquisition_cost:\n            return index\n    return None",
        "    if running >= acquisition_cost:\n            return index\n"
        "    return Decimal(len(by_month))",
    ),
    (
        "the payback counts calendar months instead of payment months",
        "src/lifetime_value/engine.py",
        "    for index, month in enumerate(sorted(by_month), start=1):\n"
        "        running += by_month[month]\n"
        "        if running >= acquisition_cost:\n"
        "            return index",
        "    for index, month in enumerate(sorted(by_month), start=1):\n"
        "        running += by_month[month]\n"
        "        if running >= acquisition_cost:\n"
        "            return index + 2",
    ),
    (
        "the cohort's monthly figure is the lifetime figure",
        "src/lifetime_value/engine.py",
        "        value.monthly_margin_per_customer = (revenue_total - cost_total) / Decimal(paying_months)",
        "        value.monthly_margin_per_customer = value.ltv",
    ),
    (
        "the monthly figure divides by the window rather than by the months paid for",
        "src/lifetime_value/engine.py",
        "    paying_months = sum(v.lifetime_months for v in values)",
        "    paying_months = len(values) * 12",
    ),
    (
        "the churn rate is not counted",
        "src/lifetime_value/engine.py",
        "        churned=sum(1 for v in values if v.status is Status.CHURNED),",
        "        churned=0,",
    ),
    (
        "an immature cohort is judged anyway",
        "src/lifetime_value/engine.py",
        "    if not cohort.mature:\n"
        "        return AcquisitionVerdict(\n"
        "            cohort=cohort.name,\n"
        "            ltv=ltv,\n"
        "            cac=cac,\n"
        "            ltv_to_cac=ratio,\n"
        "            payback_months=payback,\n"
        "            verdict=\"not judged yet\",",
        "    if False:\n"
        "        return AcquisitionVerdict(\n"
        "            cohort=cohort.name,\n"
        "            ltv=ltv,\n"
        "            cac=cac,\n"
        "            ltv_to_cac=ratio,\n"
        "            payback_months=payback,\n"
        "            verdict=\"not judged yet\",",
    ),
    (
        "the verdict is the average of the tests rather than the weakest",
        "src/lifetime_value/engine.py",
        "    if net_ltv < plan.min_ltv:\n"
        "        verdict = \"not worth it\"",
        "    if net_ltv < plan.min_ltv and cac > plan.max_cac:\n"
        "        verdict = \"not worth it\"",
    ),
    (
        "a cohort that never pays back is not worth it only if it also misses the floor",
        "src/lifetime_value/engine.py",
        "    if payback is None and cac > 0:\n        verdict = \"not worth it\"",
        "    if payback is None and cac > 0 and net_ltv < plan.min_ltv:\n"
        "        verdict = \"not worth it\"",
    ),
    (
        "a cohort that returns less than its acquisition cost is still worth it",
        "src/lifetime_value/engine.py",
        "    if net_ratio is not None and net_ratio < 1:\n        verdict = \"not worth it\"",
        "    if net_ratio is not None and net_ratio < Decimal(\"0\"):\n"
        "        verdict = \"not worth it\"",
    ),
    (
        "a plan that no cohort can meet is not reported as a plan problem",
        "src/lifetime_value/engine.py",
        "        if others and all(c.net_ltv < plan.min_ltv for c in others):\n"
        "            unreachable = True",
        "        if False:\n            unreachable = True",
    ),
    (
        "the floor is judged on the gross figure, so a cohort that lost money passes it",
        "src/lifetime_value/engine.py",
        "    if net_ltv < plan.min_ltv:\n"
        "        verdict = \"not worth it\"",
        "    if ltv < plan.min_ltv:\n"
        "        verdict = \"not worth it\"",
    ),
    (
        "the return multiple is judged on the gross figure, so the discount is not counted",
        "src/lifetime_value/engine.py",
        "    if net_ratio is not None and net_ratio < 1:\n        verdict = \"not worth it\"",
        "    if ratio is not None and ratio < 1:\n        verdict = \"not worth it\"",
    ),
    (
        "the net ratio is measured against the gross ltv",
        "src/lifetime_value/engine.py",
        "        return self.net_ltv / self.cac",
        "        return self.ltv / self.cac",
    ),
    (
        "the net ltv is the gross ltv with nothing taken off it",
        "src/lifetime_value/engine.py",
        "        total = sum((c.net for c in self.customers), Decimal(\"0\"))\n"
        "        return total / Decimal(self.size)",
        "        total = sum((c.margin for c in self.customers), Decimal(\"0\"))\n"
        "        return total / Decimal(self.size)",
    ),
    (
        "the net ltv column is missing from the cohort table",
        "src/lifetime_value/report.py",
        "            f\"{_cell('cac', 11)} {_cell('ltv', 12)} {_cell('net ltv', 12)} \"\n"
        "            f\"{_cell('ltv/cac', 9)} {_cell('payback', 9)}\"",
        "            f\"{_cell('cac', 11)} {_cell('ltv', 12)} \"\n"
        "            f\"{_cell('ltv/cac', 9)} {_cell('payback', 9)}\"",
    ),
    (
        "the net ltv is not shown on the verdict page",
        "src/lifetime_value/report.py",
        "        f\"  net ltv      {_money(verdict.net_ltv)} per customer\",\n",
        "",
    ),
    (
        "the net ratio is not shown on the verdict page",
        "src/lifetime_value/report.py",
        "        f\"  net/cac      {_ratio(verdict.net_ltv_to_cac)}\",\n",
        "",
    ),
    (
        "the cohorts are compared in the wrong order",
        "src/lifetime_value/engine.py",
        "    ordered = sorted(mature, key=lambda c: c.name)\n"
        "    first = ordered[0]\n"
        "    last = ordered[-1]",
        "    ordered = sorted(mature, key=lambda c: c.age_months)\n"
        "    first = ordered[0]\n"
        "    last = ordered[-1]",
    ),
    (
        "an immature cohort is compared against a mature one",
        "src/lifetime_value/engine.py",
        "    mature = [c for c in cohorts if c.mature and c.size > 0]\n"
        "    if len(mature) < 2:\n"
        "        return []",
        "    mature = [c for c in cohorts if c.size > 0]\n"
        "    if len(mature) < 2:\n"
        "        return []",
    ),
    (
        "the ratio is reported as a number when it has no denominator",
        "src/lifetime_value/report.py",
        "    if value is None:\n        return \"-\"\n    return f\"{value:.2f}x\"",
        "    if value is None:\n        return \"0.00x\"\n    return f\"{value:.2f}x\"",
    ),
    (
        "a customer who never pays back is reported as a number of months",
        "src/lifetime_value/report.py",
        "    if value is None:\n        return \"never\"\n    return f\"{value:.1f}mo\"",
        "    if value is None:\n        return \"0.0mo\"\n    return f\"{value:.1f}mo\"",
    ),
    (
        "a negative amount puts the sign after the dollar sign",
        "src/lifetime_value/report.py",
        "    sign = \"-\" if amount < 0 else \"\"\n"
        "    return f\"{sign}${abs(amount):,.2f}\"",
        "    sign = \"-\" if amount < 0 else \"\"\n"
        "    return f\"${sign}{abs(amount):,.2f}\"",
    ),
    (
        "the monthly and lifetime columns are not labelled apart",
        "src/lifetime_value/report.py",
        "    lines.append(\"mrr, cost/mo and margin/mo are per customer per month\")\n"
        "    lines.append(\"ltv is per customer, lifetime; payback is in months\")",
        "    lines.append(\"\")",
    ),
    (
        "the net ltv is not explained on the cohort table",
        "src/lifetime_value/report.py",
        "    lines.append(\"net ltv is ltv less the acquisition cost and the discount\")",
        "    lines.append(\"\")",
    ),
    (
        "an immature cohort is not told not to act on it",
        "src/lifetime_value/report.py",
        "    if verdict.immature:\n"
        "        lines.append(\"\")\n"
        "        lines.append(\n"
        "            \"  This cohort has not been running long enough to judge fairly.\"\n"
        "        )",
        "    if False:\n"
        "        lines.append(\"\")\n"
        "        lines.append(\n"
        "            \"  This cohort has not been running long enough to judge fairly.\"\n"
        "        )",
    ),
    (
        "an unreachable plan is not called out",
        "src/lifetime_value/report.py",
        "    if verdict.plan_is_unreachable:\n        lines.append(\"\")",
        "    if False:\n        lines.append(\"\")",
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
        base = Path(tmp) / "lifetime_value"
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
