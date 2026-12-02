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
        "the revenue thresholds are hardcoded instead of read from the table",
        "src/churn_risk_scorer/intervene.py",
        "    for intervention in reversed(INTERVENTIONS):\n"
        "        if score.revenue_at_risk >= INTERVENTION_MIN_REVENUE[intervention]:\n"
        "            return intervention\n"
        "    return \"monitor\"",
        "    for intervention in reversed(INTERVENTIONS):\n"
        "        if score.revenue_at_risk >= {\n"
        "            \"monitor\": 0.0,\n"
        "            \"email_checkin\": 500.0,\n"
        "            \"success_manager_call\": 5_000.0,\n"
        "            \"save_offer\": 20_000.0,\n"
        "            \"executive_escalation\": 50_000.0,\n"
        "        }[intervention]:\n"
        "            return intervention\n"
        "    return \"monitor\"",
    ),
    (
        "an explicit account is promoted past what its revenue justifies",
        "src/churn_risk_scorer/intervene.py",
        "    index = INTERVENTIONS.index(base)\n"
        "    if index + 1 < len(INTERVENTIONS):\n"
        "        promoted = INTERVENTIONS[index + 1]\n"
        "        if score.revenue_at_risk >= INTERVENTION_MIN_REVENUE[promoted]:\n"
        "            return promoted",
        "    index = INTERVENTIONS.index(base)\n"
        "    if index + 1 < len(INTERVENTIONS):\n"
        "        return INTERVENTIONS[index + 1]",
    ),
    (
        "an explicit account with almost no revenue is promoted to a call",
        "src/churn_risk_scorer/intervene.py",
        "    if base == \"monitor\":\n"
        "        return CHEAPEST_TOUCH\n"
        "    return base",
        "    if base == \"monitor\":\n"
        "        return \"success_manager_call\"\n"
        "    return base",
    ),
    (
        "an explicit account is left on monitor",
        "src/churn_risk_scorer/intervene.py",
        "    base = _base_intervention(score)\n"
        "    if not explicit:\n"
        "        return base",
        "    base = _base_intervention(score)\n"
        "    if not explicit or base == \"monitor\":\n"
        "        return base",
    ),
    (
        "the rationale quotes the headline rate instead of the one used",
        "src/churn_risk_scorer/intervene.py",
        "    effort = INTERVENTION_EFFORT_HOURS[intervention]\n"
        "    rate = success_rate",
        "    effort = INTERVENTION_EFFORT_HOURS[intervention]\n"
        "    rate = INTERVENTION_SUCCESS_RATE[intervention]",
    ),
    (
        "the urgency discount is not applied to the success rate",
        "src/churn_risk_scorer/intervene.py",
        "    rate = INTERVENTION_SUCCESS_RATE[intervention]\n"
        "    if intervention in (\"save_offer\", \"executive_escalation\"):\n"
        "        urgency = min(1.0, score.score / 80.0)\n"
        "        rate = rate * (0.4 + 0.6 * urgency)\n"
        "    return rate",
        "    return INTERVENTION_SUCCESS_RATE[intervention]",
    ),
    (
        "the ranking ignores the hours an intervention costs",
        "src/churn_risk_scorer/intervene.py",
        "        value_per_hour = expected_saving / effort if effort > 0 else 0.0",
        "        value_per_hour = expected_saving",
    ),
    (
        "monitor actions are not sorted last",
        "src/churn_risk_scorer/intervene.py",
        "    actions.sort(\n"
        "        key=lambda a: (\n"
        "            a.intervention == \"monitor\",\n"
        "            -a.value_per_hour,\n"
        "            -a.revenue_at_risk,\n"
        "        )\n"
        "    )",
        "    actions.sort(\n"
        "        key=lambda a: (\n"
        "            -a.value_per_hour,\n"
        "            -a.revenue_at_risk,\n"
        "        )\n"
        "    )",
    ),
    (
        "a healthy account with no signals is scored as no risk at all",
        "src/churn_risk_scorer/score.py",
        "    score = BASE_RISK_SCORE",
        "    score = 0.0",
    ),
    (
        "the score is not capped at 100",
        "src/churn_risk_scorer/score.py",
        "    score = max(0.0, min(100.0, score))",
        "    score = max(0.0, score)",
    ),
    (
        "the revenue at risk ignores the length of the relationship",
        "src/churn_risk_scorer/score.py",
        "    return float(max(3, min(24, account.tenure_months or 6)))",
        "    return 12.0",
    ),
    (
        "the portfolio counts the revenue at risk without the explicit signals",
        "src/churn_risk_scorer/intervene.py",
        "    at_risk = [\n"
        "        s for s in scores\n"
        "        if s.score >= risk_threshold or s.account_id in explicit_ids\n"
        "    ]",
        "    at_risk = [s for s in scores if s.score >= risk_threshold]",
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
        base = Path(tmp) / "churn-risk-scorer"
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
