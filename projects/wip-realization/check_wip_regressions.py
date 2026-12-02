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
    # -- the cost of the work -------------------------------------------------
    (
        "the overhead is added to the cost instead of multiplied onto it",
        "src/wip_realization/engine.py",
        "    direct = hours * card.cost_for(role)\n"
        "    return direct * card.overhead_multiplier",
        "    direct = hours * card.cost_for(role)\n"
        "    return direct + direct * card.overhead_multiplier",
    ),
    (
        "the estimate is costed at the cheapest role on the card",
        "src/wip_realization/engine.py",
        "        total_cost += (\n"
        "            task.estimated_hours * _plan_cost_rate(task, card) * card.overhead_multiplier\n"
        "        )",
        "        total_cost += (\n"
        "            task.estimated_hours * min(card.cost_by_role.values())\n"
        "            * card.overhead_multiplier\n"
        "        )",
    ),
    # -- the billable hours ---------------------------------------------------
    (
        "every hour worked is billed",
        "src/wip_realization/engine.py",
        "    for actual in tasks:\n"
        "        if actual.billable_hours <= 0:\n"
        "            continue\n"
        "\n"
        "        billable_hours = actual.billable_hours",
        "    for actual in tasks:\n"
        "        if actual.actual_hours <= 0:\n"
        "            continue\n"
        "\n"
        "        billable_hours = actual.actual_hours",
    ),
    (
        "the overhead hours count against the estimate",
        "src/wip_realization/engine.py",
        "        return self.billable_hours - self.estimated_hours",
        "        return self.actual_hours - self.estimated_hours",
    ),
    (
        "the overhead hours are worked off the remaining hours",
        "src/wip_realization/engine.py",
        "        worked = _project_hours(actual) if actual else Decimal(\"0\")\n"
        "        left = task.estimated_hours - worked\n"
        "        remaining[task.name] = left if left > 0 else Decimal(\"0\")\n"
        "\n"
        "    # Hours logged against a task the agreement does not name are\n"
        "    # hours that came out of the estimate somewhere. They cannot be\n"
        "    # assigned back to a task, so they are carried as work still to\n"
        "    # come on the project as a whole.\n"
        "    logged = sum(\n"
        "        (_project_hours(actual) for actual in tasks), Decimal(\"0\")\n"
        "    )",
        "        worked = actual.actual_hours if actual else Decimal(\"0\")\n"
        "        left = task.estimated_hours - worked\n"
        "        remaining[task.name] = left if left > 0 else Decimal(\"0\")\n"
        "\n"
        "    # Hours logged against a task the agreement does not name are\n"
        "    # hours that came out of the estimate somewhere. They cannot be\n"
        "    # assigned back to a task, so they are carried as work still to\n"
        "    # come on the project as a whole.\n"
        "    logged = sum(\n"
        "        (actual.actual_hours for actual in tasks), Decimal(\"0\")\n"
        "    )",
    ),
    # -- the fixed-price invoice ----------------------------------------------
    (
        "the hours are billed on a fixed-price project",
        "src/wip_realization/engine.py",
        "    for milestone in agreement.milestones:\n"
        "        if not milestone.complete:\n"
        "            continue",
        "    for milestone in agreement.milestones:\n"
        "        if not milestone.complete and False:\n"
        "            continue",
    ),
    (
        "the overrun on a fixed-price project is billed",
        "src/wip_realization/engine.py",
        "        if total_worked > total_estimated:\n"
        "            unbilled_overrun = _value_of_overrun(tasks, card)",
        "        if total_worked > total_estimated:\n"
        "            unbilled_overrun = Decimal(\"0\")",
    ),
    (
        "the overrun on a fixed-price project is reported as work in progress",
        "src/wip_realization/engine.py",
        "        if total_worked > total_estimated:\n"
        "            unbilled_overrun = _value_of_overrun(tasks, card)",
        "        if total_worked > total_estimated:\n"
        "            unbilled = _value_of_overrun(tasks, card)",
    ),
    # -- the estimate error ---------------------------------------------------
    (
        "the hours past the estimate are all billed",
        "src/wip_realization/engine.py",
        "        if actual.overrun_hours > policy.estimate_error_hours:\n"
        "            # The hours past the threshold were the seller's mistake.\n"
        "            # The client is never going to owe for them, so they are\n"
        "            # not work in progress waiting for an invoice.\n"
        "            error_hours = actual.overrun_hours - policy.estimate_error_hours\n"
        "            billable_hours -= error_hours",
        "        if False:\n"
        "            error_hours = actual.overrun_hours - policy.estimate_error_hours\n"
        "            billable_hours -= error_hours",
    ),
    (
        "the estimate error is reported as work in progress",
        "src/wip_realization/engine.py",
        "        unbilled_overrun = estimate_error",
        "        unbilled += estimate_error\n"
        "        unbilled_overrun = Decimal(\"0\")",
    ),
    (
        "the whole of the overrun is the estimate error",
        "src/wip_realization/engine.py",
        "            error_hours = actual.overrun_hours - policy.estimate_error_hours\n"
        "            billable_hours -= error_hours",
        "            error_hours = actual.overrun_hours\n"
        "            billable_hours -= error_hours",
    ),
    # -- the work in progress -------------------------------------------------
    (
        "the carried work is the share the policy allows rather than the share it holds",
        "src/wip_realization/engine.py",
        "    carried = _money(total * (Decimal(\"1\") - billing.carry_unbilled_share))",
        "    carried = _money(total * billing.carry_unbilled_share)",
    ),
    (
        "the carried share is measured against the contract value",
        "src/wip_realization/engine.py",
        "    if earned_value > 0:\n"
        "        unbilled_share = (unbilled + unbilled_overrun) / earned_value",
        "    if agreement.contract_value > 0:\n"
        "        unbilled_share = (unbilled + unbilled_overrun) / agreement.contract_value",
    ),
    # -- the margins ----------------------------------------------------------
    (
        "the planned margin on a time-and-materials project is measured against the contract value",
        "src/wip_realization/engine.py",
        "    if agreement.pricing_model == PricingModel.FIXED_PRICE:\n"
        "        if agreement.contract_value <= 0:\n"
        "            return Decimal(\"0\")\n"
        "        return (agreement.contract_value - total_cost) / agreement.contract_value",
        "    if True:\n"
        "        if agreement.contract_value <= 0:\n"
        "            return Decimal(\"0\")\n"
        "        return (agreement.contract_value - total_cost) / agreement.contract_value",
    ),
    (
        "the value delivered leaves the unbilled work out",
        "src/wip_realization/engine.py",
        "        earned_value = sum(\n"
        "            (actual.billable_value for actual in tasks), Decimal(\"0\")\n"
        "        )",
        "        earned_value = sum(\n"
        "            (actual.billable_value for actual in tasks), Decimal(\"0\")\n"
        "        )\n"
        "        earned_value = total",
    ),
    (
        "the remaining work is costed at one arbitrary role",
        "src/wip_realization/engine.py",
        "        if actual is not None and actual.actual_hours > 0:\n"
        "            rate = _money(actual.actual_cost / actual.actual_hours)\n"
        "        elif name in plan:\n"
        "            rate = _plan_cost_rate(plan[name], card)\n"
        "        else:\n"
        "            rate = _average_rate(card, \"cost\")\n"
        "        cost += hours * rate",
        "        if actual is not None and actual.actual_hours > 0:\n"
        "            rate = _money(actual.actual_cost / actual.actual_hours)\n"
        "        elif name in plan:\n"
        "            rate = _plan_cost_rate(plan[name], card)\n"
        "        else:\n"
        "            rate = _average_rate(card, \"cost\")\n"
        "        cost += hours * rate\n"
        "        cost = hours * _average_rate(card, \"cost\")",
    ),
    (
        "the remaining hours are taken off the total rather than task by task",
        "src/wip_realization/engine.py",
        "        worked = _project_hours(actual) if actual else Decimal(\"0\")\n"
        "        left = task.estimated_hours - worked\n"
        "        remaining[task.name] = left if left > 0 else Decimal(\"0\")",
        "        worked = _project_hours(actual) if actual else Decimal(\"0\")\n"
        "        left = task.estimated_hours - worked\n"
        "        remaining[task.name] = left if left > 0 else Decimal(\"0\")\n"
        "        remaining = {\n"
        "            \"\": max(\n"
        "                agreement.estimated_hours\n"
        "                - sum((a.actual_hours for a in tasks), Decimal(\"0\")),\n"
        "                Decimal(\"0\"),\n"
        "            )\n"
        "        }",
    ),
    # -- the timesheet check --------------------------------------------------
    (
        "the timesheet is compared against a week rather than the period",
        "src/wip_realization/engine.py",
        "    period_hours = policy.weekly_hours_expected * policy.period_weeks",
        "    period_hours = policy.weekly_hours_expected",
    ),
    # -- the money ------------------------------------------------------------
    (
        "the blended rate is not rounded to the cent",
        "src/wip_realization/engine.py",
        "    return _money(actual.billable_value / actual.billable_hours)\n"
        "\n"
        "\n"
        "def _value_of(",
        "    return actual.billable_value / actual.billable_hours\n"
        "\n"
        "\n"
        "def _value_of(",
    ),
    (
        "the money is rounded to the cent with the wrong rounding",
        "src/wip_realization/engine.py",
        "    return amount.quantize(CENT, rounding=ROUND_HALF_UP)",
        "    return amount.quantize(CENT)",
    ),
    (
        "the reason does not show the money as money",
        "src/wip_realization/engine.py",
        "                f\"{_dollars(unbilled)} of work-in-progress is not on an invoice, and the \"",
        "                f\"{unbilled:.2f} of work-in-progress is not on an invoice, and the \"",
    ),
    # -- the report -----------------------------------------------------------
    (
        "the money shows the sign outside the dollar",
        "src/wip_realization/report.py",
        "    sign = \"-\" if amount < 0 else \"\"\n"
        "    return f\"{sign}${abs(amount):,.2f}\"",
        "    sign = \"-\" if amount < 0 else \"\"\n"
        "    return f\"${sign}{abs(amount):,.2f}\"",
    ),
    (
        "the invoice does not say how much work is not on it",
        "src/wip_realization/report.py",
        "    if position.unbilled_wip > 0:",
        "    if False:",
    ),
    (
        "the invoice does not say that work past the estimate is the seller's own cost",
        "src/wip_realization/report.py",
        "    if position.unbilled_overrun > 0:",
        "    if False:",
    ),
    (
        "the summary does not warn about the projects that need a decision",
        "src/wip_realization/report.py",
        "    if off_track:",
        "    if False:",
    ),
    (
        "the project does not show the reasons",
        "src/wip_realization/report.py",
        "    lines.append(\"\")\n"
        "    lines.append(\"WHY\")\n"
        "    for reason in position.reasons:\n"
        "        lines.append(f\"  - {reason}\")",
        "    lines.append(\"\")\n"
        "    lines.append(\"WHY\")\n"
        "    for reason in []:\n"
        "        lines.append(f\"  - {reason}\")",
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
        base = Path(tmp) / "wip"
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
