#!/usr/bin/env python3
"""Break the code on purpose, and check the tests notice.

Every defect that was found while building this project is listed
below. Each one is a real mistake that was made, found by running the
thing and reading the output, and fixed. The fix is in the source
code; the test is the guard.

This script puts each defect back, runs the suite, and checks that
the suite fails. A defect that the suite still passes is not guarded by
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
        "the spend-based band is measured at the discounted price",
        "src/vca/model.py",
        "        spend = quantity * self.unit_price",
        "        spend = quantity * self.band_for(quantity).unit_price",
    ),
    (
        "the spend-based band is never reached",
        "src/vca/model.py",
        "            if tier.reached(quantity, spend, self.tier_basis):",
        "            if tier.reached(quantity, 0.0, self.tier_basis):",
    ),
    (
        "the units threshold is measured against the spend",
        "src/vca/model.py",
        "        if basis is TierBasis.UNITS:\n"
        "            return quantity >= self.threshold",
        "        if basis is TierBasis.UNITS:\n"
        "            return spend >= self.threshold",
    ),
    (
        "the minimum spend is added to the units instead of flooring them",
        "src/vca/engine.py",
        "    cost = supplier_cost(supplier, units)\n"
        "    if supplier.minimum_spend > 0:\n"
        "        return max(cost, supplier.minimum_spend)\n"
        "    return cost",
        "    cost = supplier_cost(supplier, units)\n"
        "    if supplier.minimum_spend > 0:\n"
        "        return cost + supplier.minimum_spend\n"
        "    return cost",
    ),
    (
        "the one-off cost of the move is not compared over the horizon",
        "src/vca/model.py",
        "        return round(self.period_cost * months + self.switching_cost, 2)",
        "        return round(self.period_cost, 2)",
    ),
    (
        "the saving is not measured over the horizon",
        "src/vca/model.py",
        "        return round(baseline.cost_over(months) - self.cost_over(months), 2)",
        "        return round(baseline.period_cost - self.period_cost, 2)",
    ),
    (
        "the payback is not the one-off divided by the period saving",
        "src/vca/model.py",
        "        if self.switching_cost <= 0:\n"
        "            return 0.0\n"
        "        return self.switching_cost / per_period",
        "        return None",
    ),
    (
        "the money is not rounded to the penny",
        "src/vca/model.py",
        "        return round(self.period_cost * months + self.switching_cost, 2)",
        "        return self.period_cost * months + self.switching_cost",
    ),
    (
        "the concentration rule is measured against the supplier's own volume",
        "src/vca/engine.py",
        "        share = units / category_total",
        "        share = units / max(1.0, units)",
    ),
    (
        "the concentration rule does not notice a share that is already there",
        "src/vca/engine.py",
        "        was = today.get(supplier.name, 0.0) / category_total",
        "        was = 0.0",
    ),
    (
        "the concentration rule forbids the position the business is already in",
        "src/vca/engine.py",
        "        if share > limit and share > was:",
        "        if share > limit:",
    ),
    (
        "the gap rule measures the longest notice instead of the shortest",
        "src/vca/engine.py",
        "    shortest_notice = min(dropped)",
        "    shortest_notice = max(dropped)",
    ),
    (
        "the gap rule measures the suppliers being kept, not the ones dropped",
        "src/vca/engine.py",
        "        if units > 0 and s.name != supplier.name",
        "        if units > 0 and s.name == supplier.name",
    ),
    (
        "the switching cost is charged in full however little moves",
        "src/vca/engine.py",
        "    incoming = supplier.switching_cost * share",
        "    incoming = supplier.switching_cost",
    ),
    (
        "the wind-down cost of the supplier being left is not charged",
        "src/vca/engine.py",
        "    outgoing += other.switching_cost * other_share",
        "    outgoing += 0.0",
    ),
    (
        "a supplier that cannot be removed is still used as a giver",
        "src/vca/engine.py",
        "    if not supplier.can_be_removed:\n"
        '        return f"{supplier.name} cannot be removed"',
        "    if False:\n"
        '        return f"{supplier.name} cannot be removed"',
    ),
    (
        "the commitments of the suppliers being dropped are not checked",
        "src/vca/engine.py",
        "    for supplier, units in category.suppliers:\n"
        "        if supplier.name == target.name or units <= 0:\n"
        "            continue\n"
        "        blocked = _removal_block(supplier, units)\n"
        "        if blocked is not None:\n"
        "            return blocked\n"
        "    return None",
        "    return None",
    ),
    (
        "the partial move loses the volume it moved",
        "src/vca/engine.py",
        "            allocation = []\n"
        "            for supplier, units in category.suppliers:",
        "            allocation = []\n"
        "            for supplier, units in category.suppliers:\n"
        "                if supplier.name == taker.name:\n"
        "                    continue",
    ),
    (
        "the partial move leaves a fraction of an order behind",
        "src/vca/engine.py",
        "            if 0 < moving < taker.minimum_order_units:\n"
        "                continue",
        "            pass",
    ),
    (
        "the threshold note is measured against the supplier's own volume",
        "src/vca/engine.py",
        "        short = tier.threshold - total",
        "        short = tier.threshold - units",
    ),
    (
        "the threshold note is not given for every supplier",
        "src/vca/engine.py",
        "    for supplier, units in category.suppliers:\n"
        "        if units <= 0:\n"
        "            continue\n"
        "        tier = next_tier(supplier)",
        "    for supplier, units in category.suppliers[:1]:\n"
        "        if units <= 0:\n"
        "            continue\n"
        "        tier = next_tier(supplier)",
    ),
    (
        "the threshold note speaks in units for a spend-based band",
        "src/vca/engine.py",
        "        if supplier.tier_basis is TierBasis.SPEND:\n"
        "            spend_now = total * supplier.unit_price",
        "        if False:\n"
        "            spend_now = total * supplier.unit_price",
    ),
    (
        "the recommendation is left blank when the move is a partial one",
        "src/vca/model.py",
        "    target_supplier: str | None = None",
        "    target_supplier: str | None = ''",
    ),
    (
        "the report quotes an option the business is not allowed to take",
        "src/vca/report.py",
        "    allowed = [\n"
        "        o\n"
        "        for o in consolidation.options\n"
        "        if o.label != consolidation.baseline.label and o.is_allowed\n"
        "    ]",
        "    allowed = [\n"
        "        o\n"
        "        for o in consolidation.options\n"
        "        if o.label != consolidation.baseline.label\n"
        "    ]",
    ),
    (
        "the reason is assembled from the supplier instead of the move",
        "src/vca/report.py",
        "        what = best.label if best is not None else \"the cheaper way\"",
        "        what = f\"putting it all with {consolidation.recommended_supplier}\"",
    ),
    (
        "an alternative that costs the same is called the cheapest",
        "src/vca/report.py",
        "    if cheapest.cost_over(horizon) >= consolidation.baseline.cost_over(horizon):",
        "    if False:",
    ),
    (
        "the nearest miss is never explained",
        "src/vca/engine.py",
        "    caveats.extend(_nearest_miss_notes(baseline, options, horizon, outcome))",
        "    pass",
    ),
    (
        "the nearest miss ignores the cost of the move",
        "src/vca/engine.py",
        "        if o.label != baseline.label and o.switching_cost > 0",
        "        if o.label != baseline.label and o.switching_cost >= 0",
    ),
    (
        "the blocked notes are repeated for every blocked option",
        "src/vca/engine.py",
        "        if reason and reason not in notes:",
        "        if reason:",
    ),
    (
        "the blocked saving is counted as a saving",
        "src/vca/model.py",
        "        return sum(\n"
        "            c.saving\n"
        "            for c in self.consolidations\n"
        "            if c.outcome is Outcome.CONSOLIDATE and c.saving is not None\n"
        "        )",
        "        return sum(\n"
        "            (c.saving or c.blocked_saving or 0.0)\n"
        "            for c in self.consolidations\n"
        "        )",
    ),
    (
        "the horizon is hard-coded to a year in the report",
        "src/vca/report.py",
        "            f\" {horizon} periods\"\n"
        "        )",
        "            f\" {12} periods\"\n"
        "        )",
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
        base = Path(tmp) / "vca"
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
