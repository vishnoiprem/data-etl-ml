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
        "the lost sales are left out of the average demand",
        "src/reorder_planner/engine.py",
        "    totals = [d.total for d in demand]",
        "    totals = [d.sold for d in demand]",
    ),
    (
        "the demand the plan uses is the sales rather than the demand",
        "src/reorder_planner/engine.py",
        "    expected_demand = stats.average_demand",
        "    expected_demand = stats.average_sold",
    ),
    (
        "the variation is measured on the sales rather than the demand",
        "src/reorder_planner/engine.py",
        "        variance = sum((Decimal(t) - average_demand) ** 2 for t in totals)"
        " / Decimal(periods - 1)",
        "        variance = sum((Decimal(s) - average_sold) ** 2 for s in sold)"
        " / Decimal(periods - 1)",
    ),
    (
        "the lumpy products are planned on the average rather than the peak",
        "src/reorder_planner/engine.py",
        "    planning_demand = Decimal(stats.peak_demand) if is_bursty else expected_demand",
        "    planning_demand = expected_demand",
    ),
    (
        "the lumpy products are not recognised as lumpy",
        "src/reorder_planner/engine.py",
        "    is_bursty = stats.peak_demand >= expected_demand * Decimal(\"2\")",
        "    is_bursty = False",
    ),
    (
        "the stock on the way is not counted as stock",
        "src/reorder_planner/engine.py",
        "    quantity = order_up_to - product.available",
        "    quantity = order_up_to - product.on_hand",
    ),
    (
        "the order is not a whole number of packs",
        "src/reorder_planner/engine.py",
        "    if pack_size > 1:\n"
        "        packs = math.ceil(quantity / pack_size)\n"
        "        quantity = packs * pack_size",
        "    if False:\n"
        "        packs = math.ceil(quantity / pack_size)\n"
        "        quantity = packs * pack_size",
    ),
    (
        "the order is not raised to the minimum",
        "src/reorder_planner/engine.py",
        "    if quantity < minimum:",
        "    if False:",
    ),
    (
        "the safety stock is not scaled by the service level",
        "src/reorder_planner/engine.py",
        "    multiplier = SAFETY_MULTIPLIERS[plan.service_level]",
        "    multiplier = Decimal(\"1\")",
    ),
    (
        "the safety stock does not cover the lead time",
        "src/reorder_planner/engine.py",
        "        (multiplier * stats.standard_deviation * lead_periods.sqrt()).to_integral_value(",
        "        (multiplier * stats.standard_deviation).to_integral_value(",
    ),
    (
        "the stock value limit does not cut the target back",
        "src/reorder_planner/engine.py",
        "        if order_up_to > max_units:\n            order_up_to = max_units",
        "        if False:\n            order_up_to = max_units",
    ),
    (
        "the plan does not say when it was cut back",
        "src/reorder_planner/engine.py",
        "            reasons.append(\n"
        "                f\"the order-up-to level was cut to {max_units} units to stay \"\n"
        "                f\"under the {plan.max_stock_value:.2f} stock value limit\"\n"
        "            )",
        "            pass",
    ),
    (
        "the plan does not say when it cannot cover the peak",
        "src/reorder_planner/engine.py",
        "    if not covers_peak:\n"
        "        reasons.append(\n"
        "            f\"the target of {order_up_to} units does not cover the biggest period \"\n"
        "            f\"of {stats.peak_demand} units\"\n"
        "        )",
        "    if False:\n"
        "        reasons.append(\n"
        "            f\"the target of {order_up_to} units does not cover the biggest period \"\n"
        "            f\"of {stats.peak_demand} units\"\n"
        "        )",
    ),
    (
        "the product with the most stock is listed first",
        "src/reorder_planner/engine.py",
        "        short = decision.order_up_to - decision.available\n"
        "        # A product that needs an order comes before one that does not.\n"
        "        needs_order = 0 if decision.should_order else 1\n"
        "        return (-short, needs_order, decision.name)",
        "        short = decision.order_up_to - decision.available\n"
        "        # A product that needs an order comes before one that does not.\n"
        "        needs_order = 0 if decision.should_order else 1\n"
        "        return (short, needs_order, decision.name)",
    ),
    (
        "a product that needs no order is listed first",
        "src/reorder_planner/engine.py",
        "        short = decision.order_up_to - decision.available\n"
        "        # A product that needs an order comes before one that does not.\n"
        "        needs_order = 0 if decision.should_order else 1\n"
        "        return (-short, needs_order, decision.name)",
        "        short = decision.order_up_to - decision.available\n"
        "        # A product that needs an order comes before one that does not.\n"
        "        needs_order = 0 if decision.should_order else 1\n"
        "        return (short, needs_order, decision.name)",
    ),
    (
        "the stockout is charged the sale price rather than the margin",
        "src/reorder_planner/engine.py",
        "    margin_per_unit = product.unit_price - product.unit_cost",
        "    margin_per_unit = product.unit_price",
    ),
    (
        "the stockout risk is only charged for products that have run out before",
        "src/reorder_planner/engine.py",
        "    target = SERVICE_TARGETS[plan.service_level]\n"
        "    shortfall = planning_demand * lead_periods * (Decimal(\"1\") - target)\n"
        "    expected_stockout_cost = shortfall * margin_per_unit",
        "    expected_stockout_cost = Decimal(\"0\")\n"
        "    if stats.had_stockouts:\n"
        "        target = SERVICE_TARGETS[plan.service_level]\n"
        "        shortfall = planning_demand * lead_periods * (Decimal(\"1\") - target)\n"
        "        expected_stockout_cost = shortfall * margin_per_unit",
    ),
    (
        "the purchase cost is counted as a cost of the decision",
        "src/reorder_planner/engine.py",
        "    total_cost = (\n"
        "        holding_cost + ordering_cost + expected_stockout_cost + expected_write_off_cost\n"
        "    )",
        "    total_cost = (\n"
        "        holding_cost\n"
        "        + ordering_cost\n"
        "        + expected_stockout_cost\n"
        "        + expected_write_off_cost\n"
        "        + purchase_cost\n"
        "    )",
    ),
    (
        "the order cost is charged even when nothing is ordered",
        "src/reorder_planner/engine.py",
        "    ordering_cost = product.order_cost if should_order else Decimal(\"0\")",
        "    ordering_cost = product.order_cost",
    ),
    (
        "the on hand column shows the post order level",
        "src/reorder_planner/report.py",
        "            f\"{_cell(decision.available, 9)} \"",
        "            f\"{_cell(decision.order_up_to - decision.order_quantity, 9)} \"",
    ),
    (
        "the busiest period is not shown in the decision",
        "src/reorder_planner/report.py",
        "        f\"  biggest period   {decision.peak_demand} units\",",
        "        f\"  periods          {len(product.demand)}\",",
    ),
    (
        "the plan that cannot cover its peak is not warned about",
        "src/reorder_planner/report.py",
        "    short = [d for d in decisions if not d.covers_peak]\n"
        "    if short:",
        "    short = []\n    if short:",
    ),
    (
        "the two averages are not both shown",
        "src/reorder_planner/report.py",
        "        f\"  average sold     {decision.average_sold:.2f} per period\",",
        "        f\"  average sold     {decision.average_demand:.2f} per period\",",
    ),
    # --- The holding cost limit only complains ----------------------
    (
        "the holding cost limit does not cut the target back",
        "src/reorder_planner/engine.py",
        "    if plan.max_holding_cost > 0 and product.holding_cost_per_unit > 0:\n"
        "        allowed = _cap_to_holding_limit(product, plan, order_up_to)\n"
        "        if order_up_to > allowed:\n"
        "            order_up_to = allowed\n"
        "            constrained = True",
        "    if False:\n"
        "        allowed = _cap_to_holding_limit(product, plan, order_up_to)\n"
        "        if order_up_to > allowed:\n"
        "            order_up_to = allowed\n"
        "            constrained = True",
    ),
    (
        "the plan does not say the holding limit cut it",
        "src/reorder_planner/engine.py",
        "            reasons.append(\n"
        "                f\"the order-up-to level was cut to {allowed} units to stay under the \"\n"
        "                f\"{plan.max_holding_cost:.2f} holding cost limit\"\n"
        "            )",
        "            pass",
    ),
    (
        "the holding limit is measured on the wrong side of the average",
        "src/reorder_planner/engine.py",
        "    allowed = (\n"
        "        Decimal(\"2\") * plan.max_holding_cost / product.holding_cost_per_unit\n"
        "        - Decimal(product.available)\n"
        "    )",
        "    allowed = (\n"
        "        Decimal(\"2\") * plan.max_holding_cost / product.holding_cost_per_unit\n"
        "    )",
    ),
    # --- The write-off is not counted -------------------------------
    (
        "the write-off is not counted as a cost",
        "src/reorder_planner/engine.py",
        "    total_cost = (\n"
        "        holding_cost + ordering_cost + expected_stockout_cost + expected_write_off_cost\n"
        "    )",
        "    total_cost = holding_cost + ordering_cost + expected_stockout_cost",
    ),
    (
        "the write-off is measured against the wrong thing",
        "src/reorder_planner/engine.py",
        "    excess = Decimal(product.on_hand) - Decimal(order_up_to)\n"
        "    if excess <= 0:\n"
        "        return 0\n"
        "\n"
        "    # Of the excess, the part that does not sell in time is written",
        "    excess = Decimal(product.on_hand)\n"
        "    if excess <= 0:\n"
        "        return 0\n"
        "\n"
        "    # Of the excess, the part that does not sell in time is written",
    ),
    (
        "the working stock is written off as well",
        "src/reorder_planner/engine.py",
        "    excess = Decimal(product.on_hand) - Decimal(order_up_to)\n"
        "    if excess <= 0:\n"
        "        return 0\n"
        "\n"
        "    # Of the excess, the part that does not sell in time is written\n"
        "    # off. The part that does sell is simply slow-moving stock that\n"
        "    # will find a home before it goes bad.",
        "    excess = Decimal(product.on_hand)\n"
        "    if excess <= 0:\n"
        "        return 0\n"
        "\n"
        "    # Of the excess, the part that does not sell in time is written\n"
        "    # off. The part that does sell is simply slow-moving stock that\n"
        "    # will find a home before it goes bad.",
    ),
    (
        "the write-off uses the policy's age limit and not the shelf life",
        "src/reorder_planner/engine.py",
        "    return product.shelf_life_days",
        "    return plan.max_age_days",
    ),
    (
        "the plan does not say the stock will be written off",
        "src/reorder_planner/engine.py",
        "            f\"{units_to_write_off} units on hand will not sell within \"\n"
        "            f\"{shelf_life_days} days and will be written off, costing \"\n"
        "            f\"{expected_write_off_cost:.2f}; clear them or stop ordering them\"",
        "            f\"{units_to_write_off} units on hand are not moving\"",
    ),
    (
        "the policy's age limit is measured as a write-off",
        "src/reorder_planner/engine.py",
        "    if units_to_clear > 0 and units_to_clear != units_to_write_off:\n"
        "        reasons.append(\n"
        "            f\"{units_to_clear} units on hand will still be there in \"\n"
        "            f\"{plan.max_age_days} days and have to be cleared before then\"\n"
        "        )",
        "    pass",
    ),
    (
        "the write-off is not shown in the summary",
        "src/reorder_planner/report.py",
        "        f\"  expected write off    {_money(write_off)}\",",
        "        f\"  expected write off    {_money(Decimal('0'))}\",",
    ),
    (
        "the stock that has to be cleared is not warned about",
        "src/reorder_planner/report.py",
        "    to_clear = [d for d in decisions if d.units_to_clear > 0]\n"
        "    if to_clear:",
        "    to_clear = []\n    if to_clear:",
    ),
    (
        "the write-off is not shown in the decision",
        "src/reorder_planner/report.py",
        "        f\"  expected write off {_money(decision.expected_write_off_cost)}\",",
        "        f\"  expected write off {_money(Decimal('0'))}\",",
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
        base = Path(tmp) / "reorder"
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
