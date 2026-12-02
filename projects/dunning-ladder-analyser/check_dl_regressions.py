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
    # -- the lift -------------------------------------------------------------
    (
        "a step lifts the odds by the lift itself, not by a share of what was left",
        "src/dunning_ladder/engine.py",
        "        after = min(1.0, rate + step.lift * (1.0 - rate))",
        "        after = min(1.0, rate + step.lift)",
    ),
    (
        "the ceiling uses the same wrong lift as the plan",
        "src/dunning_ladder/engine.py",
        "    for step in _steps_to_try(invoice, policy):\n"
        "        rate = min(1.0, rate + step.lift * (1.0 - rate))",
        "    for step in _steps_to_try(invoice, policy):\n"
        "        rate = min(1.0, rate + step.lift)",
    ),
    # -- the plan's return ----------------------------------------------------
    (
        "the plan's return is the invoice's worth, not what the dunning brought in",
        "src/dunning_ladder/engine.py",
        "    plan.expected_recovery = sum(step.expected_recovery for step in taken)",
        "    plan.expected_recovery = invoice.amount",
    ),
    (
        "the step that ends the ladder is counted as money brought in",
        "src/dunning_ladder/engine.py",
        "    taken = [step for step in plan.steps if step.worth_taking]",
        "    taken = list(plan.steps)",
    ),
    # -- whether to climb at all ----------------------------------------------
    (
        "the step that ends the ladder is the step the plan recommends",
        "src/dunning_ladder/engine.py",
        "    plan.next_step = taken[-1]",
        "    plan.next_step = plan.steps[-1]",
    ),
    (
        "a plan that worked is still called a write-off",
        "src/dunning_ladder/engine.py",
        "    plan.outcome = Outcome.ESCALATE\n"
        "    plan.reason = (\n"
        "        f\"Take the '{taken[-1].step.name}' step. \"",
        "    plan.outcome = Outcome.WRITE_OFF\n"
        "    plan.reason = (\n"
        "        f\"Take the '{taken[-1].step.name}' step. \"",
    ),
    (
        "the time limit does not stop the ladder",
        "src/dunning_ladder/engine.py",
        "        over_time = minutes_spent + minutes > policy.max_minutes_per_invoice",
        "        over_time = False",
    ),
    (
        "the money limit is the only limit",
        "src/dunning_ladder/engine.py",
        "        over_money = money_spent + cost > policy.max_spend_per_invoice",
        "        over_money = False",
    ),
    # -- the odds -------------------------------------------------------------
    (
        "the odds do not fall when the customer has been late before",
        "src/dunning_ladder/engine.py",
        "    rate -= invoice.late_history * policy.history_penalty",
        "    rate -= 0.0",
    ),
    (
        "the odds do not fall when the customer has already been chased",
        "src/dunning_ladder/engine.py",
        "    rate -= invoice.steps_sent * policy.step_fatigue",
        "    rate -= 0.0",
    ),
    # -- the report -----------------------------------------------------------
    (
        "the report shows the odds where the money at risk belongs",
        "src/dunning_ladder/report.py",
        "        lines.append(\n"
        "            f\"    After the plan, the invoice is paid in full \"\n"
        "            f\"{_percent(plan.pay_off_rate)} of the time.\"\n"
        "        )\n"
        "        lines.append(\n"
        "            f\"    {_money(plan.outstanding)} of it is still at risk.\"\n"
        "        )",
        "        lines.append(\n"
        "            f\"    That leaves {_percent(plan.pay_off_rate)} of the invoice \"\n"
        "            \"still to come in.\"\n"
        "        )",
    ),
    (
        "the report does not say how much money is still at risk",
        "src/dunning_ladder/report.py",
        "    lines.append(f\"  {'Still at risk':<28}{_money(plan.outstanding):>22}\")",
        "    lines.append(f\"  {'Still at risk':<28}{_money(0.0):>22}\")",
    ),
    (
        "the report shows money for a step that is not being taken",
        "src/dunning_ladder/report.py",
        "            if step.worth_taking:\n"
        "                returns = _money(step.expected_recovery)\n"
        "                net = _money(step.expected_recovery - step.cost)\n"
        "            else:\n"
        "                returns = \"not taken\"\n"
        "                net = \"not taken\"",
        "            returns = _money(step.expected_recovery)\n"
        "            net = _money(step.expected_recovery - step.cost)",
    ),
    (
        "the work list only explains the write-offs",
        "src/dunning_ladder/report.py",
        "    left = [p for p in plans if p.outcome is not Outcome.ESCALATE]",
        "    left = [p for p in plans if p.outcome is Outcome.WRITE_OFF]",
    ),
    (
        "the work list does not show the money at risk",
        "src/dunning_ladder/report.py",
        "            f\"{_money(plan.outstanding):>12}\"\n"
        "            f\"{_outcome_label(plan.outcome):>12}\"",
        "            f\"{_money(0.0):>12}\"\n"
        "            f\"{_outcome_label(plan.outcome):>12}\"",
    ),
    (
        "the book is not split into what is and is not still chaseable",
        "src/dunning_ladder/report.py",
        "    chaseable = sum(p.invoice.amount for p in escalating)",
        "    chaseable = sum(p.invoice.amount for p in plans)",
    ),
]


def run_suite(root: Path) -> tuple[bool, str]:
    """Run the tests. Returns whether they passed, and the output."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    return result.returncode == 0, result.stdout + result.stderr


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "dunning_ladder"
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
