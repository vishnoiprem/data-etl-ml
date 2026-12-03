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
        "the notice deadline ignores the notice period",
        "src/renewal/engine.py",
        "deadline = contract.renews_on - timedelta(days=contract.notice_days)",
        "deadline = contract.renews_on",
    ),
    (
        "a passed deadline is not marked as overdue",
        "src/renewal/engine.py",
        "overdue=days < 0,",
        "overdue=False,",
    ),
    (
        "the days late are counted as a negative number",
        "src/renewal/model.py",
        "return max(-self.days_to_deadline, 0)",
        "return -self.days_to_deadline",
    ),
    (
        "the increase is not applied to the current cost",
        "src/renewal/engine.py",
        "renewal_cost = _money(contract.current_annual_cost * (Decimal(\"1\") + increase))",
        "renewal_cost = _money(contract.current_annual_cost)",
    ),
    (
        "the market gap is measured against the current cost",
        "src/renewal/engine.py",
        "assessment.market_gap = _money(renewal_cost - contract.market_price)",
        "assessment.market_gap = _money(contract.current_annual_cost - contract.market_price)",
    ),
    (
        "the target to argue for is worse than the renewal price",
        "src/renewal/engine.py",
        "target_cost = min(target_cost, renewal_cost)",
        "target_cost = target_cost",
    ),
    (
        "a contract past its deadline is not marked as committed",
        "src/renewal/engine.py",
        "    if urgency.overdue:\n"
        "        # The notice window has closed. The contract has not renewed\n"
        "        # yet, but the price is committed and the only thing left is\n"
        "        # to make the next term cheaper.\n"
        "        return \"price committed\"",
        "    if False:\n"
        "        # The notice window has closed. The contract has not renewed\n"
        "        # yet, but the price is committed and the only thing left is\n"
        "        # to make the next term cheaper.\n"
        "        return \"price committed\"",
    ),
    (
        "a contract that cannot be left is not to be renegotiated",
        "src/renewal/engine.py",
        "    if not contract.can_exit:\n        return \"renegotiate\"",
        "    if False:\n        return \"renegotiate\"",
    ),
    (
        "a contract that cannot be switched in time is not to be renegotiated",
        "src/renewal/engine.py",
        "    if contract.switching_days and contract.switching_days > urgency.days_to_deadline:\n"
        "        return \"renegotiate\"",
        "    if False:\n        return \"renegotiate\"",
    ),
    (
        "a small contract is still worth a meeting",
        "src/renewal/engine.py",
        "    if not assessment.is_actionable:\n        return \"note\"",
        "    if False:\n        return \"note\"",
    ),
    (
        "a contract above the market is not to be renegotiated",
        "src/renewal/engine.py",
        "    if assessment.market_gap > 0:\n        return \"renegotiate\"",
        "    if False:\n        return \"renegotiate\"",
    ),
    (
        "a contract due soon is not to be decided now",
        "src/renewal/engine.py",
        "    if urgency.days_to_deadline <= 30:\n        return \"decide now\"",
        "    if False:\n        return \"decide now\"",
    ),
    (
        "the number of days left is printed as a negative number",
        "src/renewal/engine.py",
        "        days_left = max(assessment.urgency.days_to_deadline, 0)",
        "        days_left = assessment.urgency.days_to_deadline",
    ),
    (
        "the reason for a passed deadline does not say the price is committed",
        "src/renewal/engine.py",
        "f\"already committed\"",
        "f\"already sorted\"",
    ),
    (
        "the money still winnable includes the money already committed",
        "src/renewal/model.py",
        "            if not a.urgency.overdue and a.market_gap > 0\n",
        "            if a.market_gap > 0\n",
    ),
    (
        "the money already committed is counted with the money still winnable",
        "src/renewal/model.py",
        "            a.market_gap for a in self.contracts if a.urgency.overdue and a.market_gap > 0\n",
        "            a.market_gap for a in self.contracts if a.market_gap > 0\n",
    ),
    (
        "the watchlist carries the same title as the summary",
        "src/renewal/report.py",
        'lines.append("  THE WATCHLIST")',
        'lines.append("  THE RENEWAL WATCH")',
    ),
    (
        "the watchlist table is wider than the page",
        "src/renewal/report.py",
        "f\"{'NOW':>11}{'AT RENEWAL':>13}{'ARGUE FOR':>12}\"",
        "f\"{'NOW':>13}{'AT RENEWAL':>15}{'ARGUE FOR':>14}\"",
    ),
    (
        "a detail line is wider than the page",
        "src/renewal/report.py",
        "    lines.append(f\"  {'Costs now':<38}{_money(assessment.current_cost):>14}\")",
        "    lines.append(f\"  {'Costs now':<50}{_money(assessment.current_cost):>30}\")",
    ),
    (
        "the urgent list takes in contracts that are not due for months",
        "src/renewal/model.py",
        "            a for a in self.contracts if a.urgency.overdue or a.urgency.days_to_deadline <= 30",
        "            a for a in self.contracts if a.urgency.overdue or a.urgency.days_to_deadline <= 365",
    ),
    (
        "the extra a year is counted over the surviving list only",
        "src/renewal/model.py",
        "        return sum(a.annual_increase for a in self.contracts)",
        "        return sum(a.annual_increase for a in self.contracts if a.action != \"price committed\")",
    ),
    (
        "one day is said as one days",
        "src/renewal/engine.py",
        '    return "1 day" if count == 1 else f"{count} days"',
        '    return f"{count} days"',
    ),
    (
        "no time left is said as zero days",
        "src/renewal/engine.py",
        'f"supplier and there is no time left to do it in"',
        'f"supplier and there are only 0 days to do it in"',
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
        base = Path(tmp) / "renewal"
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
