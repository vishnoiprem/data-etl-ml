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
    # --- the variance only compares what matched ----------------------
    (
        "the variance counts the money that matched nothing",
        "src/cashflow_forecast/engine.py",
        "        actual = sum(\n"
        "            a.signed_amount for a in match.matched_actuals if a.bucket is bucket\n"
        "        )",
        "        actual = sum(\n"
        "            a.signed_amount\n"
        "            for a in match.matched_actuals + match.unmatched_actuals\n"
        "            if a.bucket is bucket\n"
        "        )",
    ),
    (
        "the variance counts a flow that matched nothing",
        "src/cashflow_forecast/engine.py",
        "            if f.bucket is bucket and f.flow_id in matched_ids",
        "            if f.bucket is bucket and f.is_realised",
    ),
    (
        "a bucket that holds only unmatched money drops out of the table",
        "src/cashflow_forecast/engine.py",
        "        | {a.bucket for a in match.unmatched_actuals}\n"
        "    )",
        "        | set()\n"
        "    )",
    ),
    # --- the match ignored the bucket --------------------------------
    (
        "a movement is matched to one in a different bucket",
        "src/cashflow_forecast/engine.py",
        "            if a.direction is flow.direction\n"
        "            and a.bucket is flow.bucket",
        "            if a.direction is flow.direction",
    ),
    # --- the pessimistic case was better than the base case ----------
    (
        "the pessimistic case moves the payments earlier",
        "src/cashflow_forecast/engine.py",
        "        if flow.direction is FlowDirection.INFLOW:\n"
        "            return base * 2 + 10\n"
        "        return base + 3",
        "        if flow.direction is FlowDirection.INFLOW:\n"
        "            return base * 2 + 10\n"
        "        return base - 3",
    ),
    (
        "the pessimistic case does not haircut the inflows",
        "src/cashflow_forecast/engine.py",
        "        if flow.direction is FlowDirection.INFLOW:\n"
        "            return flow.amount * 0.9\n"
        "        return flow.amount * 1.1",
        "        if flow.direction is FlowDirection.INFLOW:\n"
        "            return flow.amount\n"
        "        return flow.amount * 1.1",
    ),
    (
        "the optimistic case does not bring the money forward",
        "src/cashflow_forecast/engine.py",
        "    if flow.direction is FlowDirection.INFLOW:\n"
        "        return -base - 3\n"
        "    return -base",
        "    if flow.direction is FlowDirection.INFLOW:\n"
        "        return base + 3\n"
        "    return base",
    ),
    # --- the money after the horizon was dropped ---------------------
    (
        "the money that lands after the horizon is dropped",
        "src/cashflow_forecast/engine.py",
        "    tail = _flows_beyond(counted, scenario, week_list)\n"
        "    if tail:",
        "    tail = []\n"
        "    if tail:",
    ),
    (
        "a week after the horizon counts as a shortfall week",
        "src/cashflow_forecast/engine.py",
        "    shortfall = [\n"
        "        w.week\n"
        "        for w in weeks[: policy.horizon_weeks]\n"
        "        if w.closing_balance < policy.minimum_cash\n"
        "    ]",
        "    shortfall = [\n"
        "        w.week\n"
        "        for w in weeks\n"
        "        if w.closing_balance < policy.minimum_cash\n"
        "    ]",
    ),
    # --- the speculative flows were counted in the base case ---------
    (
        "the flows below the certainty threshold are counted in the base case",
        "src/cashflow_forecast/engine.py",
        "    counted = flows\n"
        "    if scenario is Scenario.BASE:\n"
        "        counted = [\n"
        "            f\n"
        "            for f in flows\n"
        "            if _certainty_rank(f.certainty) >= _certainty_rank(policy.minimum_certainty)\n"
        "        ]",
        "    counted = flows",
    ),
    # --- the matching was too strict ----------------------------------
    (
        "the amount has to match exactly to be the same movement",
        "src/cashflow_forecast/engine.py",
        "            and abs(a.amount - flow.amount) <= tolerance",
        "            and abs(a.amount - flow.amount) < 0.001",
    ),
    (
        "the tolerance has no floor",
        "src/cashflow_forecast/engine.py",
        "    return max(abs(expected) * MATCH_TOLERANCE_RATE, MATCH_TOLERANCE_FLOOR)",
        "    return abs(expected) * MATCH_TOLERANCE_RATE",
    ),
    (
        "the actual has to land on the same day to be the same movement",
        "src/cashflow_forecast/engine.py",
        "            and abs((a.value_date - flow.due_date).days) <= MATCH_DATE_WINDOW_DAYS",
        "            and abs((a.value_date - flow.due_date).days) <= 0",
    ),
    # --- the late payments --------------------------------------------
    (
        "a payment that never arrived counts as late with no grace period",
        "src/cashflow_forecast/engine.py",
        "        if f.is_realised and f.delay_days > policy.grace_period_days",
        "        if f.delay_days >= policy.grace_period_days",
    ),
    (
        "a payment that landed early counts as late",
        "src/cashflow_forecast/engine.py",
        "        if f.is_realised and f.delay_days > policy.grace_period_days",
        "        if f.is_realised and abs(f.delay_days) > policy.grace_period_days",
    ),
    (
        "the grace period is not applied",
        "src/cashflow_forecast/engine.py",
        "        if f.is_realised and f.delay_days > policy.grace_period_days",
        "        if f.is_realised and f.delay_days > 0",
    ),
]


def run_suite(project: Path) -> tuple[bool, str]:
    """Run the test suite in the project. Returns (passed, output)."""
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider"],
        cwd=project,
        capture_output=True,
        text=True,
        timeout=300,
    )
    return completed.returncode == 0, completed.stdout + completed.stderr


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "cashflow"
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
