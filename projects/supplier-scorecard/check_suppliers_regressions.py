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
        "the grace period is not allowed for",
        "src/suppliers/engine.py",
        "        days_late = delivery.days_late - policy.late_grace_days",
        "        days_late = delivery.days_late",
    ),
    (
        "the delivery score is the best order rather than the average",
        "src/suppliers/engine.py",
        "    return round(total / len(deliveries), 1)",
        "    return round(max(100.0 - (d.days_late * 10.0), 0.0) for d in deliveries)[0], 1)",
    ),
    (
        "an early delivery is scored as a failure",
        "src/suppliers/engine.py",
        "        if days_late <= 0:\n"
        "            # On time, early, or inside the grace period. Full marks.\n"
        "            total += 100.0\n"
        "            continue",
        "        if days_late < 0:\n"
        "            # An order that arrived early is a failure.\n"
        "            total += max(0.0, 100.0 + (days_late * 10.0))\n"
        "            continue",
    ),
    (
        "a late order costs nothing",
        "src/suppliers/engine.py",
        "            delay_cost += delivery.value * policy.cost_of_delay * Decimal(days_late)",
        "            delay_cost += Decimal(\"0\")",
    ),
    (
        "the grace period costs money",
        "src/suppliers/engine.py",
        "        days_late = delivery.days_late - policy.late_grace_days\n"
        "        if days_late > 0:\n"
        "            delay_cost +=",
        "        days_late = delivery.days_late\n"
        "        if days_late > 0:\n"
        "            delay_cost +=",
    ),
    (
        "the wrong goods cost a fraction of the order",
        "src/suppliers/engine.py",
        "            defect_cost += delivery.value",
        "            defect_cost += delivery.value / 10",
    ),
    (
        "the price gap is a failure cost",
        "src/suppliers/model.py",
        "        return self.delay_cost + self.defect_cost",
        "        return self.delay_cost + self.defect_cost + self.price_gap",
    ),
    (
        "a supplier with no market price is punished for it",
        "src/suppliers/engine.py",
        "    if record.market_price is None or record.market_price <= 0:\n"
        "        return 100.0",
        "    if record.market_price is None or record.market_price <= 0:\n"
        "        return 0.0",
    ),
    (
        "a supplier below the market price is punished for it",
        "src/suppliers/engine.py",
        "    if ratio <= Decimal(\"1\"):\n        return 100.0",
        "    if ratio <= Decimal(\"1\"):\n        return 50.0",
    ),
    (
        "the price gap is not reported",
        "src/suppliers/engine.py",
        "    if scorecard.price_gap > 0 and record.market_price is not None:",
        "    if False:",
    ),
    (
        "a supplier with no history is judged",
        "src/suppliers/engine.py",
        "    if delivery_count < policy.minimum_deliveries:\n"
        "        return \"not enough history\"",
        "    if False:\n        return \"not enough history\"",
    ),
    (
        "a critical supplier can be replaced",
        "src/suppliers/engine.py",
        "    if scorecard.critical:\n"
        "        # The business depends on this supplier. Replacing it is not\n"
        "        # an option, so the answer is always to work on it.\n"
        "        return \"manage\"",
        "    if False:\n        return \"manage\"",
    ),
    (
        "the verdict uses the average rather than the weakest part",
        "src/suppliers/engine.py",
        "    if weakest_score < policy.replace_below:\n        return \"replace\"",
        "    if scorecard.overall < policy.replace_below:\n        return \"replace\"",
    ),
    (
        "the verdict ignores the weakest part",
        "src/suppliers/engine.py",
        "    if weakest_score < policy.target_score or scorecard.overall < policy.target_score:\n"
        "        return \"review\"",
        "    if scorecard.overall < policy.target_score:\n        return \"review\"",
    ),
    (
        "one order is said as one orders",
        "src/suppliers/engine.py",
        "    orders = \"order\" if total == 1 else \"orders\"",
        "    orders = \"orders\"",
    ),
    (
        "one wrong order is said as were",
        "src/suppliers/engine.py",
        "            f\"{'was' if wrong == 1 else 'were'} wrong\"",
        "            f\"were wrong\"",
    ),
    (
        "the book is ranked by the average score rather than by the cost",
        "src/suppliers/model.py",
        "        return sorted(self.scores, key=lambda s: (-s.total_cost, s.supplier))",
        "        return sorted(self.scores, key=lambda s: (s.overall, s.supplier))",
    ),
    (
        "the underperforming list uses the average rather than the weakest part",
        "src/suppliers/model.py",
        "            if s.weakest[1] < self.policy.target_score\n"
        "            or s.overall < self.policy.target_score",
        "            if s.overall < self.policy.target_score",
    ),
    (
        "the price gap total is left out of the book",
        "src/suppliers/model.py",
        "        return sum(s.price_gap for s in self.scores)",
        "        return Decimal(\"0\")",
    ),
    (
        "the problems list includes the suppliers not worth a meeting",
        "src/suppliers/report.py",
        "        s for s in b.ranked_by_cost if s.verdict != \"keep\" and s.is_actionable",
        "        s for s in b.ranked_by_cost if s.verdict != \"keep\"",
    ),
    (
        "the problems list does not say what it left out",
        "src/suppliers/report.py",
        "    if too_small:\n        names = \", \".join(s.supplier for s in too_small)",
        "    if False:\n        names = \", \".join(s.supplier for s in too_small)",
    ),
    (
        "the verdict does not mention the price",
        "src/suppliers/report.py",
        "    if b.total_price_gap > 0:",
        "    if False:",
    ),
    (
        "the scorecard table is wider than the page",
        "src/suppliers/report.py",
        "        \"  \" + f\"{_cell('SUPPLIER', 22)}{_cell('DELIVERY', 9)}\"\n"
        "        f\"{_cell('QUALITY', 8)}{_cell('PRICE', 7)}{_cell('RESPONSE', 8)}\"\n"
        "        f\"{'OVERALL':>9}{'FAILURES':>13}\"",
        "        \"  \" + f\"{_cell('SUPPLIER', 26)}{_cell('DELIVERY', 11)}\"\n"
        "        f\"{_cell('QUALITY', 10)}{_cell('PRICE', 9)}{_cell('RESPONSE', 10)}\"\n"
        "        f\"{'OVERALL':>10}{'FAILURES':>14}\"",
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
        base = Path(tmp) / "suppliers"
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
