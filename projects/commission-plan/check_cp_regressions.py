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
    # -- the draw -------------------------------------------------------------
    (
        "the guarantee is subtracted from the payout instead of topping it up",
        "src/commission_plan/engine.py",
        "    payout = _money(gross - draw_repaid + top_up - clawback)",
        "    payout = _money(gross - draw_repaid - top_up - clawback)",
    ),
    (
        "the salary draw is not repaid out of the commission",
        "src/commission_plan/engine.py",
        "    repaid = min(gross, guarantee.outstanding)\n"
        "    return _money(repaid), _money(guarantee.outstanding - repaid), Decimal(\"0\")",
        "    repaid = Decimal(\"0\")\n"
        "    return _money(repaid), _money(guarantee.outstanding), Decimal(\"0\")",
    ),
    (
        "the part of the draw already repaid comes out again",
        "src/commission_plan/engine.py",
        "    repaid = min(gross, guarantee.outstanding)",
        "    repaid = min(gross, guarantee.amount)",
    ),
    (
        "the capped clawback is not capped",
        "src/commission_plan/model.py",
        "        if self.cap is not None and self.amount > self.cap:\n"
        "            return self.cap\n"
        "        return self.amount",
        "        return self.amount",
    ),
    (
        "the draw is not repaid before the seller is paid",
        "src/commission_plan/engine.py",
        "    payout = _money(gross - draw_repaid + top_up - clawback)",
        "    payout = _money(gross + top_up - clawback)",
    ),
    # -- the clawback ---------------------------------------------------------
    (
        "the clawback is not taken out of the payout",
        "src/commission_plan/engine.py",
        "    clawback = plan.clawback.payable",
        "    clawback = Decimal(\"0\")",
    ),
    (
        "the capped clawback is not capped",
        "src/commission_plan/model.py",
        "        if self.cap is not None and self.amount > self.cap:\n"
        "            return self.cap\n"
        "        return self.amount",
        "        return self.amount",
    ),
    # -- the quota ------------------------------------------------------------
    (
        "the rate is applied to the booked value rather than the basis value",
        "src/commission_plan/engine.py",
        "    basis_value = sum((d.basis_value for d in closed), Decimal(\"0\"))",
        "    basis_value = sum((d.booked_value for d in closed), Decimal(\"0\"))",
    ),
    (
        "the on-target rate applies whether the quota was met or not",
        "src/commission_plan/engine.py",
        "        if plan.quota > 0 and attainment >= 1:\n"
        "            rate = plan.on_target_rate",
        "        rate = plan.on_target_rate",
    ),
    # -- the tiers ------------------------------------------------------------
    (
        "the tier thresholds are scaled by the value sold rather than the quota",
        "src/commission_plan/engine.py",
        "    quota_value = value / attainment if attainment > 0 else Decimal(\"0\")",
        "    quota_value = value if attainment > 0 else Decimal(\"0\")",
    ),
    (
        "a tier that was not reached is paid anyway",
        "src/commission_plan/engine.py",
        "    quota_value = value / attainment if attainment > 0 else Decimal(\"0\")",
        "    quota_value = value",
    ),
    (
        "the tier bands are measured against the whole value rather than the attainment",
        "src/commission_plan/engine.py",
        "    quota_value = value / attainment if attainment > 0 else Decimal(\"0\")",
        "    quota_value = value / attainment * 2 if attainment > 0 else Decimal(\"0\")",
    ),
    (
        "the whole value is paid at the top tier rate",
        "src/commission_plan/engine.py",
        "            upper_value = min(ordered[index + 1].threshold * quota_value, value)",
        "            upper_value = value",
    ),
    (
        "the value below the first tier is paid at the first tier rate",
        "src/commission_plan/engine.py",
        "    base_value = min(ordered[0].threshold * quota_value, value)",
        "    base_value = value",
    ),
    # -- the accelerator ------------------------------------------------------
    (
        "the accelerator pays the base rate on everything",
        "src/commission_plan/engine.py",
        "    band = _band_for(attainment, plan.accelerator_bands)\n"
        "    if band is None:\n"
        "        return _money(basis_value * plan.base_rate), []",
        "    band = None\n"
        "    if band is None:\n"
        "        return _money(basis_value * plan.base_rate), []",
    ),
    # -- the unwound deal -----------------------------------------------------
    (
        "the commission is paid on a deal that did not hold up",
        "src/commission_plan/engine.py",
        "    closed = [d for d in won if d.closed]",
        "    closed = list(won)",
    ),
    (
        "the quota is measured on what closed rather than what was booked",
        "src/commission_plan/engine.py",
        "    booked_value = sum((d.booked_value for d in won), Decimal(\"0\"))",
        "    booked_value = sum(\n"
        "        (d.booked_value for d in won if d.closed), Decimal(\"0\")\n"
        "    )",
    ),
    # -- the money ------------------------------------------------------------
    (
        "the money is rounded with the wrong rounding",
        "src/commission_plan/engine.py",
        "    return amount.quantize(CENT, rounding=ROUND_HALF_UP)",
        "    return amount.quantize(CENT)",
    ),
    (
        "the money is not rounded at all",
        "src/commission_plan/engine.py",
        "    return amount.quantize(CENT, rounding=ROUND_HALF_UP)",
        "    return amount",
    ),
    # -- the report -----------------------------------------------------------
    (
        "the money shows the sign outside the dollar",
        "src/commission_plan/report.py",
        "    sign = \"-\" if amount < 0 else \"\"\n"
        "    return f\"{sign}${abs(amount):,.2f}\"",
        "    sign = \"-\" if amount < 0 else \"\"\n"
        "    return f\"${sign}{abs(amount):,.2f}\"",
    ),
    (
        "the draw repayment is not shown",
        "src/commission_plan/report.py",
        "    if position.draw_repaid > 0:",
        "    if False:",
    ),
    (
        "the clawback is not shown",
        "src/commission_plan/report.py",
        "    if position.clawback_applied > 0:",
        "    if False:",
    ),
    (
        "the guarantee top-up is not shown",
        "src/commission_plan/report.py",
        "    if position.guarantee_top_up > 0:",
        "    if False:",
    ),
    (
        "the summary does not warn about the things that need a decision",
        "src/commission_plan/report.py",
        "    if problems:",
        "    if False:",
    ),
    (
        "the reason does not show the money as money",
        "src/commission_plan/engine.py",
        "            f\"{_dollars(clawback)} is clawed back out of this payout because a \"",
        "            f\"{clawback:.2f} is clawed back out of this payout because a \"",
    ),
    (
        "the gap between the two measures is not reported",
        "src/commission_plan/engine.py",
        "    elif basis_value != booked_value:",
        "    elif False:",
    ),
    (
        "the seller's time is not compared with the payout",
        "src/commission_plan/engine.py",
        "    if cost_of_time > 0:\n"
        "        if payout < cost_of_time:",
        "    if cost_of_time > 0:\n"
        "        if False:",
    ),
    (
        "the seller is counted once per deal rather than once per plan",
        "src/commission_plan/engine.py",
        "    total_cost = sum((p.cost_of_time for p in positions), Decimal(\"0\"))",
        "    total_cost = sum(\n"
        "        (p.cost_of_time for p in positions for _ in p.positions), Decimal(\"0\")\n"
        "    )",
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
        base = Path(tmp) / "cp"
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
