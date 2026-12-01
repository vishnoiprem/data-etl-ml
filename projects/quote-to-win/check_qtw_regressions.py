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
        "the overhead is charged on the total cost instead of the direct cost",
        "src/quote_to_win/engine.py",
        "    overhead = direct_cost * basis.overhead_multiplier",
        "    overhead = (direct_cost + item.cost) * basis.overhead_multiplier",
    ),
    (
        "the contingency is not charged at all",
        "src/quote_to_win/engine.py",
        "    contingency = direct_cost * basis.contingency_rate",
        "    contingency = Decimal(\"0\")",
    ),
    (
        "the materials are left out of the direct cost",
        "src/quote_to_win/engine.py",
        "    direct_cost = item.cost + labour",
        "    direct_cost = labour",
    ),
    # -- the risk allowances ---------------------------------------------------
    (
        "the risk is not deducted before the margin is measured",
        "src/quote_to_win/engine.py",
        "    risk_adjusted_cost = cost.total_cost - base_risk + risk_weight * base_risk",
        "    risk_adjusted_cost = cost.total_cost",
    ),
    (
        "the change allowance is charged on every quote",
        "src/quote_to_win/engine.py",
        "    change_factor = _change_risk_factor(lines)",
        "    change_factor = Decimal(\"1\")",
    ),
    (
        "the change allowance is not scaled by the policy allowance",
        "src/quote_to_win/engine.py",
        "        quote.quoted_price * policy.change_request_allowance * change_factor",
        "        quote.quoted_price * change_factor",
    ),
    (
        "the change allowance is a flat percentage of the price",
        "src/quote_to_win/engine.py",
        "    change_factor = _change_risk_factor(lines)",
        "    change_factor = Decimal(\"0.5\")",
    ),
    (
        "an overrun is charged on a time-and-materials line",
        "src/quote_to_win/engine.py",
        "    if item.fixed_price:\n"
        "        overrun_allowance = direct_cost * item.overrun_risk",
        "    if True:\n"
        "        overrun_allowance = direct_cost * item.overrun_risk",
    ),
    (
        "the risk is charged twice, once in the cost and once on top",
        "src/quote_to_win/engine.py",
        "    risk_adjusted_cost = cost.total_cost - base_risk + risk_weight * base_risk",
        "    risk_adjusted_cost = cost.total_cost + risk_weight * base_risk",
    ),
    (
        "the segment weight is ignored and every client carries the same risk",
        "src/quote_to_win/engine.py",
        "    risk_adjusted_cost = cost.total_cost - base_risk + risk_weight * base_risk",
        "    risk_adjusted_cost = cost.total_cost - base_risk + base_risk",
    ),
    # -- the win probability ---------------------------------------------------
    (
        "a lower price does not raise the chance of closing",
        "src/quote_to_win/engine.py",
        "    probability = base * (Decimal(\"1\") + sensitivity * relative_discount)",
        "    probability = base * (Decimal(\"1\") - sensitivity * relative_discount)",
    ),
    (
        "the segment does not change how much the price moves the chance",
        "src/quote_to_win/engine.py",
        "    sensitivity = SEGMENT_PRICE_SENSITIVITY[quote.segment]",
        "    sensitivity = Decimal(\"1\")",
    ),
    (
        "the expected value is not weighted by the chance of closing",
        "src/quote_to_win/engine.py",
        "    return (price - cost) * probability",
        "    return price - cost",
    ),
    # -- the discount ----------------------------------------------------------
    (
        "the discount is measured against a price the client never saw",
        "src/quote_to_win/engine.py",
        "    if quote.previous_quote_price is None:\n"
        "        return Decimal(\"0\")",
        "    if quote.previous_quote_price is None:\n"
        "        return Decimal(\"0.20\")",
    ),
    (
        "a discount past the maximum is not refused",
        "src/quote_to_win/engine.py",
        "    if discount > policy.max_discount:",
        "    if False:",
    ),
    # -- the sunk cost ---------------------------------------------------------
    (
        "the sunk cost is added to the cost of the work",
        "src/quote_to_win/engine.py",
        "    unrecoverable = (Decimal(\"1\") - policy.sunk_cost_share) * quote.sunk_cost",
        "    unrecoverable = quote.sunk_cost",
    ),
    (
        "the sunk cost is added into the total cost",
        "src/quote_to_win/engine.py",
        "    total_cost = direct_cost + overhead + contingency + overrun_allowance + change_allowance",
        "    total_cost = direct_cost + overhead + contingency + overrun_allowance + change_allowance + quote.sunk_cost",
    ),
    (
        "the sunk cost does not save a quote that beats walking away",
        "src/quote_to_win/engine.py",
        "    elif below_floor and quote.sunk_cost > 0 and better_than_walking > 0:",
        "    elif False:",
    ),
    # -- the counter -----------------------------------------------------------
    (
        "the counter is allowed above the client's budget",
        "src/quote_to_win/engine.py",
        "        counter = floor_price + policy.counter_aggression * (budget - floor_price)",
        "        counter = floor_price + policy.counter_aggression * (budget - floor_price) * 3",
    ),
    (
        "a client whose budget is below the floor is negotiated with anyway",
        "src/quote_to_win/engine.py",
        "    elif budget_below_floor:\n"
        "        decision = \"walk away\"",
        "    elif False:\n"
        "        decision = \"walk away\"",
    ),
    (
        "the counter does not claim any of the room above the floor",
        "src/quote_to_win/engine.py",
        "        counter = floor_price + policy.counter_aggression * (budget - floor_price)",
        "        counter = floor_price",
    ),
    # -- the quote has to be executable ---------------------------------------
    (
        "the line items are not checked against the quoted price",
        "src/quote_to_win/engine.py",
        "    if quote.has_breakdown:",
        "    if False:",
    ),
    (
        "a price under the cost is treated as a thin deal and not a loss",
        "src/quote_to_win/engine.py",
        "    if quote.quoted_price < risk_adjusted_cost:",
        "    if False:",
    ),
    (
        "a chance of closing under the minimum is not refused",
        "src/quote_to_win/engine.py",
        "    if quote.win_probability < policy.minimum_win_probability:",
        "    if False:",
    ),
    # -- the report ------------------------------------------------------------
    (
        "the margin column shows the margin before the risk",
        "src/quote_to_win/report.py",
        "            f\"{_cell(_percent(verdict.margin_rate), 9)} \"",
        "            f\"{_cell(_percent(verdict.cost.margin_at_quoted_price), 9)} \"",
    ),
    (
        "the money shows the sign outside the dollar",
        "src/quote_to_win/report.py",
        "    sign = \"-\" if amount < 0 else \"\"\n"
        "    return f\"{sign}${abs(amount):,.2f}\"",
        "    sign = \"-\" if amount < 0 else \"\"\n"
        "    return f\"${sign}{abs(amount):,.2f}\"",
    ),
    (
        "the counter price is not shown",
        "src/quote_to_win/report.py",
        "    if verdict.decision == \"counter\":\n"
        "        lines.append(f\"  counter at        {_money(verdict.counter_price)}\")",
        "    if False:\n"
        "        lines.append(f\"  counter at        {_money(verdict.counter_price)}\")",
    ),
    (
        "the walk-away warning is not printed",
        "src/quote_to_win/report.py",
        "    if walks:",
        "    if False:",
    ),
    (
        "the warning does not say why the quote was refused",
        "src/quote_to_win/report.py",
        "                f\"    - {verdict.quote.client}: {verdict.refusal_reason} \"",
        "                f\"    - {verdict.quote.client}: refused \"",
    ),
    (
        "the decision list is not sorted worst-first",
        "src/quote_to_win/engine.py",
        "        order = {\"walk away\": 0, \"counter\": 1, \"accept\": 2}",
        "        order = {\"walk away\": 2, \"counter\": 1, \"accept\": 0}",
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
        base = Path(tmp) / "qtw"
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
