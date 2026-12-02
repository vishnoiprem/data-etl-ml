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
        "an order over the department limit does not need finance",
        "src/approvals/engine.py",
        "    if order.amount > policy.department_limit:\n"
        "        steps.append(ApprovalStep(role=\"finance\"))",
        "    if False:\n"
        "        steps.append(ApprovalStep(role=\"finance\"))",
    ),
    (
        "an order over the finance limit does not need the director",
        "src/approvals/engine.py",
        "    if order.amount > policy.finance_limit:\n"
        "        steps.append(ApprovalStep(role=\"director\"))",
        "    if False:\n"
        "        steps.append(ApprovalStep(role=\"director\"))",
    ),
    (
        "an order over the director limit does not need the board",
        "src/approvals/engine.py",
        "    if order.amount > policy.director_limit:\n"
        "        steps.append(ApprovalStep(role=\"board\"))",
        "    if False:\n"
        "        steps.append(ApprovalStep(role=\"board\"))",
    ),
    (
        "the budget holder is not always the first approver",
        "src/approvals/engine.py",
        "    steps: list[ApprovalStep] = [\n"
        "        ApprovalStep(role=\"budget holder\")\n"
        "    ]",
        "    steps: list[ApprovalStep] = []",
    ),
    (
        "a risky supplier does not need somebody senior",
        "src/approvals/engine.py",
        "    if supplier is not None and supplier.risky:",
        "    if False:",
    ),
    (
        "a risky supplier gets the director twice",
        "src/approvals/engine.py",
        "        if not any(step.role == \"director\" for step in steps):\n"
        "            steps.append(ApprovalStep(role=\"director\"))",
        "        steps.append(ApprovalStep(role=\"director\"))",
    ),
    (
        "an unapproved supplier does not need vetting",
        "src/approvals/engine.py",
        "    if supplier is not None and not supplier.approved:",
        "    if False:",
    ),
    (
        "the approval given is not counted",
        "src/approvals/engine.py",
        "    steps = max(0, min(approvals_given, len(chain)))",
        "    steps = 0",
    ),
    (
        "an order is approved before the chain is finished",
        "src/approvals/engine.py",
        "    assessment.approved = steps >= len(chain)",
        "    assessment.approved = steps >= 1",
    ),
    (
        "a rejected order is still treated as pending",
        "src/approvals/engine.py",
        "    if rejected:\n"
        "        assessment.rejected = True",
        "    if False:\n"
        "        assessment.rejected = True",
    ),
    (
        "the days waiting are counted from the wrong day",
        "src/approvals/model.py",
        "        return max((self.as_of - self.order.raised_on).days, 0)",
        "        return max((self.as_of - self.order.raised_on).days, 30)",
    ),
    (
        "the days waiting can be negative",
        "src/approvals/model.py",
        "        return max((self.as_of - self.order.raised_on).days, 0)",
        "        return (self.as_of - self.order.raised_on).days",
    ),
    (
        "an order waiting exactly the limit counts as stuck",
        "src/approvals/model.py",
        "        return self.is_pending and self.days_waiting > self.policy.chase_after_days",
        "        return self.is_pending and self.days_waiting >= self.policy.chase_after_days",
    ),
    (
        "a small order waiting a long time is still worth chasing",
        "src/approvals/model.py",
        "        return self.is_stuck and self.is_actionable",
        "        return self.is_stuck",
    ),
    (
        "an order worth chasing does not have to be stuck",
        "src/approvals/model.py",
        "        return self.is_stuck and self.is_actionable",
        "        return self.is_actionable",
    ),
    (
        "the value chasing is the value waiting",
        "src/approvals/model.py",
        "        return sum(a.amount for a in self.urgent)",
        "        return sum(a.amount for a in self.pending)",
    ),
    (
        "the value stuck leaves out the orders that are not worth chasing",
        "src/approvals/model.py",
        "        return sum(a.amount for a in self.stuck)",
        "        return sum(a.amount for a in self.urgent)",
    ),
    (
        "the reason for an order over the limit is not given",
        "src/approvals/engine.py",
        "    if order.amount > policy.department_limit:\n"
        "        reasons.append(",
        "    if False:\n"
        "        reasons.append(",
    ),
    (
        "the reason for a risky supplier is not given",
        "src/approvals/engine.py",
        "    if supplier is not None and supplier.risky:\n"
        "        reasons.append(",
        "    if False:\n"
        "        reasons.append(",
    ),
    (
        "a split purchase is not mentioned",
        "src/approvals/engine.py",
        "    if order.is_split_purchase:",
        "    if False:",
    ),
    (
        "a single quote under the threshold is still raised",
        "src/approvals/engine.py",
        "    if order.is_single_quote and order.amount > policy.quote_threshold:",
        "    if order.is_single_quote:",
    ),
    (
        "the queue does not hold every order",
        "src/approvals/engine.py",
        "    assessments = [\n"
        "        assess(\n"
        "            order,\n"
        "            policy=policy,\n"
        "            as_of=as_of,\n"
        "            supplier=by_name.get(order.supplier),\n"
        "            approvals_given=approvals_given.get(order.reference, 0),\n"
        "            rejected=order.reference in rejected,\n"
        "        )\n"
        "        for order in orders\n"
        "    ]",
        "    assessments = [\n"
        "        assess(\n"
        "            order,\n"
        "            policy=policy,\n"
        "            as_of=as_of,\n"
        "            supplier=by_name.get(order.supplier),\n"
        "            approvals_given=approvals_given.get(order.reference, 0),\n"
        "            rejected=order.reference in rejected,\n"
        "        )\n"
        "        for order in orders[:1]\n"
        "    ]",
    ),
    (
        "the who is holding what groups by nobody",
        "src/approvals/model.py",
        "            groups.setdefault(assessment.waiting_on_role, []).append(assessment)",
        "            groups.setdefault(\"\", []).append(assessment)",
    ),
    (
        "the chase list does not say which orders are not worth chasing",
        "src/approvals/report.py",
        "    too_small = [a for a in q.stuck if not a.is_actionable]",
        "    too_small = []",
    ),
    (
        "the chase list includes the orders not worth chasing",
        "src/approvals/report.py",
        "    for assessment in q.urgent:\n        lines.extend(_one(assessment))",
        "    for assessment in q.stuck:\n        lines.extend(_one(assessment))",
    ),
    (
        "the verdict names the orders that are not worth chasing",
        "src/approvals/report.py",
        "    if q.urgent:\n"
        "        names = \", \".join(a.reference for a in q.urgent)",
        "    if q.stuck:\n"
        "        names = \", \".join(a.reference for a in q.stuck)",
    ),
    (
        "the queue table is wider than the page",
        "src/approvals/report.py",
        "        \"  \" + f\"{_cell('ORDER', 10)}{_cell('DEPARTMENT', 20)}{_cell('WAITING ON', 18)}\"\n"
        "        f\"{'DAYS':>6}{'AMOUNT':>13}\"",
        "        \"  \" + f\"{_cell('ORDER', 16)}{_cell('DEPARTMENT', 26)}{_cell('WAITING ON', 24)}\"\n"
        "        f\"{'DAYS':>8}{'AMOUNT':>15}\"",
    ),
    (
        "the who is holding what report does not say who",
        "src/approvals/report.py",
        "    lines.append(f\"  {role.upper()}\")",
        "    lines.append(f\"  held\")",
    ),
]


def run_suite(root: Path) -> tuple[bool, str]:
    """Run the tests in a copy of the project."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    return result.returncode == 0, result.stdout + result.stderr


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "approvals"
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
