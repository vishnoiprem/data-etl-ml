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
        "the recovery rate is measured against the whole book instead of the chased money",
        "src/collect/model.py",
        "        return self.total_expected_recovery / self.chased_outstanding",
        "        return self.total_expected_recovery / self.total_outstanding",
    ),
    (
        "the chased money is the whole book",
        "src/collect/model.py",
        "        return sum(e.debt.amount for e in self.estimates)",
        "        return sum(e.debt.amount for e in self.estimates) + sum(\n"
        "            d.amount for d, _ in self.skipped\n"
        "        )",
    ),
    (
        "the verdict quotes the rate on the whole book",
        "src/collect/report.py",
        "f\"which is {_percent(result.recovery_rate_on_chased)} of the \"",
        "f\"which is {_percent(result.recovery_rate_on_book)} of the \"",
    ),
    (
        "the verdict does not say which money the rate is measured against",
        "src/collect/report.py",
        "        f\"{_money(result.chased_outstanding)} owed by the customers being \"\n"
        "        f\"chased, for {_money(result.total_cost)} of effort. That is \"",
        "        f\"what is owed, for \"\n"
        "        f\"{_money(result.total_cost)} of effort. That is \"",
    ),
    (
        "the verdict does not say how much of the whole book it is",
        "src/collect/report.py",
        "        f\"{_percent(result.recovery_rate_on_book)} of the whole book.\"",
        "        f\"of the whole book.\"",
    ),
    (
        "the money being chased is not in the numbers",
        "src/collect/report.py",
        "    lines.append(f\"  {'Owed by customers being chased':<28}{_money(result.chased_outstanding):>22}\")",
        "    lines.append(\"\")",
    ),
    (
        "the merchant's standard cost of a call is never read",
        "src/collect/model.py",
        "        if self.cost_to_chase is not None:\n"
        "            return self.cost_to_chase\n"
        "        return policy.cost_per_chase",
        "        return 5.0",
    ),
    (
        "a customer's own cost of a call is ignored",
        "src/collect/model.py",
        "        if self.cost_to_chase is not None:\n"
        "            return self.cost_to_chase\n"
        "        return policy.cost_per_chase",
        "        return policy.cost_per_chase",
    ),
    (
        "the cost of a chase is spread across the invoices",
        "src/collect/engine.py",
        "        cost = items[0].debt.customer.chase_cost(policy)\n"
        "        for item in items:\n"
        "            item.cost = cost / len(items)",
        "        cost = items[0].debt.customer.chase_cost(policy)\n"
        "        for item in items:\n"
        "            item.cost = cost",
    ),
    (
        "the cost is charged once per invoice rather than once per customer",
        "src/collect/engine.py",
        "    plan = CollectionPlan(as_of=as_of, policy=policy)",
        "    plan = CollectionPlan(as_of=as_of)",
    ),
    (
        "the cost of the plan counts the invoices that are not being chased",
        "src/collect/model.py",
        "        return sum(c.cost for c in self.calls)",
        "        return sum(c.cost for c in self.calls) + sum(\n"
        "            e.cost for e in self.estimates\n"
        "        )",
    ),
    (
        "the decision is made about the invoice rather than the customer",
        "src/collect/engine.py",
        "        worth_it = expected > customer.chase_cost(policy)",
        "        worth_it = expected > items[0].cost",
    ),
    (
        "a worthless invoice is dropped rather than raised on a call being made",
        "src/collect/engine.py",
        "            if worth_it:\n"
        "                chased.append(item)\n"
        "            else:\n"
        "                plan.skipped.append((item.debt, \"not worth the call\"))",
        "            if item.net_value > 0:\n"
        "                chased.append(item)\n"
        "            else:\n"
        "                plan.skipped.append((item.debt, \"not worth the call\"))",
    ),
    (
        "a debt that is not yet due to chase is chased anyway",
        "src/collect/engine.py",
        "    if age < policy.days_before_first_chase:\n"
        "        return \"not yet due to chase\"",
        "    if False:\n"
        "        return \"not yet due to chase\"",
    ),
    (
        "a debt that is too old to chase is chased anyway",
        "src/collect/engine.py",
        "    if age > policy.write_off_days:\n"
        "        return \"too old to chase\"",
        "    if False:\n"
        "        return \"too old to chase\"",
    ),
    (
        "a debt that is too small to chase is chased anyway",
        "src/collect/engine.py",
        "    if debt.amount < policy.minimum_amount:\n"
        "        return \"too small to chase\"",
        "    if False:\n"
        "        return \"too small to chase\"",
    ),
    (
        "a debt chased three times is chased again",
        "src/collect/engine.py",
        "    if debt.chases_sent and debt.chases_sent >= 3:\n"
        "        return \"chased three times\"",
        "    if False:\n"
        "        return \"chased three times\"",
    ),
    (
        "a disputed debt is chased anyway",
        "src/collect/engine.py",
        "    if dispute is DisputeStatus.DISPUTED:\n"
        "        return \"disputed\"",
        "    if False:\n"
        "        return \"disputed\"",
    ),
    (
        "a query is treated as a dispute",
        "src/collect/model.py",
        "        return self is DisputeStatus.DISPUTED",
        "        return self is not DisputeStatus.NONE",
    ),
    (
        "the odds of recovery ignore the customer's history",
        "src/collect/model.py",
        "        if debt.customer.is_defaulter:\n"
        "            rate = self.recovery_rate_defaulter\n"
        "        else:\n"
        "            rate = self.recovery_rate_normal",
        "        rate = self.recovery_rate_normal",
    ),
    (
        "the odds of recovery ignore the chases already sent",
        "src/collect/model.py",
        "        rate -= self.decay_per_chase * debt.chases_sent",
        "        rate -= 0.0",
    ),
    (
        "the odds of recovery have no floor",
        "src/collect/model.py",
        "        return max(rate, self.minimum_recovery_rate)",
        "        return rate",
    ),
    (
        "the order is on the net value rather than the money expected",
        "src/collect/engine.py",
        "        key=lambda c: (\n"
        "            -c.expected_recovery,",
        "        key=lambda c: (\n"
        "            -c.net_value,",
    ),
    (
        "the order does not put the oldest money first",
        "src/collect/engine.py",
        "            -c.oldest_days_overdue(as_of),",
        "            0,",
    ),
    (
        "the invoices are not in the plan's order",
        "src/collect/engine.py",
        "        key=lambda e: (\n"
        "            order.get(e.debt.customer.name, len(order)),\n"
        "            e.debt.invoice_number,\n"
        "        )",
        "        key=lambda e: (\n"
        "            e.debt.invoice_number,\n"
        "        )",
    ),
    (
        "a debt that is not chased is dropped rather than reported",
        "src/collect/engine.py",
        "        if reason is not None:\n"
        "            plan.skipped.append((debt, reason))\n"
        "            continue",
        "        if reason is not None:\n"
        "            continue",
    ),
    (
        "the outstanding is only what is being chased",
        "src/collect/model.py",
        "        return sum(e.debt.amount for e in self.estimates) + sum(\n"
        "            d.amount for d, _ in self.skipped\n"
        "        )",
        "        return sum(e.debt.amount for e in self.estimates)",
    ),
    (
        "the expected recovery counts the money that is not being chased",
        "src/collect/model.py",
        "        return sum(c.expected_recovery for c in self.calls)",
        "        return sum(c.expected_recovery for c in self.calls) + sum(\n"
        "            d.amount * 0.80 for d, _ in self.skipped\n"
        "        )",
    ),
    (
        "the net value of the plan is not the expected money less the cost",
        "src/collect/model.py",
        "        return self.total_expected_recovery - self.total_cost",
        "        return self.total_expected_recovery",
    ),
    (
        "the number of calls is the number of invoices",
        "src/collect/model.py",
        "        return len(self.calls)",
        "        return len(self.estimates)",
    ),
    (
        "the recovery rate divides by zero when there is nothing chased",
        "src/collect/model.py",
        "        if self.chased_outstanding <= 0:\n"
        "            return 0.0\n"
        "        return self.total_expected_recovery / self.chased_outstanding",
        "        return self.total_expected_recovery / self.chased_outstanding",
    ),
    (
        "the report shows the cost of one call rather than the whole effort",
        "src/collect/report.py",
        "    lines.append(f\"  {'COST OF CHASING':<44}{_money(result.total_cost):>12}\")",
        "    lines.append(f\"  {'COST OF CHASING':<44}{_money(result.calls[0].cost if result.calls else 0.0):>12}\")",
    ),
    (
        "the report does not say how many invoices are worth chasing",
        "src/collect/report.py",
        "    lines.append(f\"  {'Invoices worth chasing':<28}{len(result.worth_chasing):>22}\")",
        "    lines.append(\"\")",
    ),
    (
        "the report does not say how many calls it needs",
        "src/collect/report.py",
        "    lines.append(f\"  {'Customers to ring':<28}{result.calls_needed:>22}\")",
        "    lines.append(\"\")",
    ),
    (
        "a long reason is cut short",
        "src/collect/report.py",
        "        lines.append(\"      \" + reason)",
        "        lines.append(\"      \" + reason[:15] + \"…\")",
    ),
    (
        "the invoice number is cut short",
        "src/collect/report.py",
        "            \"  \" + f\"{_cell(debt.invoice_number, 14)}\"",
        "            \"  \" + f\"{_cell(debt.invoice_number, 8)}\"",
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
        base = Path(tmp) / "receivables_collector"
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
