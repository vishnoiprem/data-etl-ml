#!/usr/bin/env python3
"""Break the code on purpose, and check the tests notice.

Every defect that was found while building this project is listed
below. Each one is a real mistake that was made, found by running the
thing and reading the output, and fixed. The fix is in the source
code; the test is the guard.

This script puts each defect back, runs the suite, and checks that
the suite fails. A defect that the suite still passes is not guarded
by anything, and the guard has to be written before the project is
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
        # Spend that is already under an agreement has been priced
        # deliberately. Calling the difference between that price and
        # a benchmark a "gap" reports a saving on money the business
        # has already negotiated down.
        "spend that is already under an agreement is treated as a gap",
        "src/sug/engine.py",
        "    if category.off_contract_share <= 0:\n"
        '        return "the spend is already under an agreement, so the price'
        ' has been negotiated"\n',
        "",
    ),
    (
        # A benchmark of a different thing is a comparison, not an
        # alternative. The difference between two different things is
        # not money the business can bank.
        "a benchmark of a different thing is treated as a saving",
        "src/sug/engine.py",
        "    if category.benchmark.quality not in _USABLE_QUALITIES:\n"
        "        return (\n"
        "            f\"the {category.benchmark.quality.replace('_', ' ')}\"\n"
        "            f\" is not the same thing, so the difference is not a saving\"\n"
        "        )\n",
        "",
    ),
    (
        # A gap with nowhere to go is not addressable: there is no
        # supplier to go to.
        "a gap with nowhere to go is treated as addressable",
        "src/sug/engine.py",
        "    if category.benchmark.alternatives < 1:\n"
        '        return "there is no other supplier, so there is nowhere for the price to go"\n',
        "",
    ),
    (
        # The business is already paying less than the benchmark, so
        # there is no gap.
        "a price below the benchmark is treated as a gap",
        "src/sug/engine.py",
        "    if _gap_per_unit(category) <= 0:\n"
        '        return "the business is already paying less than the benchmark,'
        ' so there is no gap"\n',
        "",
    ),
    (
        # A lump sum with no stated share of addressable spend has
        # nothing to work from.
        "a lump sum with no addressable share is treated as addressable",
        "src/sug/engine.py",
        "    if category.lump_sum:\n"
        "        if category.benchmark.addressable_share is None:\n"
        "            return (\n"
        '                "this is a lump sum, and the business has not said what"\n'
        '                " share of it is addressable, so there is nothing to work from"\n'
        "            )\n"
        "        return \"\"\n",
        "    if category.lump_sum:\n"
        "        return \"\"\n",
    ),
    (
        # A lump sum has no unit price. The business says what share
        # of it is addressable, and that share is the gap. A made-up
        # price produces a made-up gap, and a made-up gap on the
        # biggest line in the book is the most expensive kind of wrong.
        "a lump sum is allowed to carry a unit price",
        "src/sug/model.py",
        "        if self.lump_sum and self.actual_price > 0:\n"
        '            raise ValueError("a lump sum has no unit price")\n',
        "",
    ),
    (
        # A lump sum's addressable share is the gap. Reverting to the
        # per-unit arithmetic makes the gap a product of a price of
        # zero and a unit count of zero, which is nothing.
        "a lump sum's gap is worked out per unit",
        "src/sug/engine.py",
        "            price_gap = (\n"
        "                category.off_contract_spend\n"
        "                * (category.benchmark.addressable_share or 0.0)\n"
        "            )\n",
        "            price_gap = (\n"
        "                _gap_per_unit(category)\n"
        "                * category.units\n"
        "                * category.off_contract_share\n"
        "            )\n",
    ),
    (
        # A gap that cannot be closed has no price. Showing the
        # difference anyway and then saying "but it would save nothing"
        # underneath puts a number in the reader's head and then takes
        # it away, and the number is the part that sticks.
        #
        # The fixture has to be a blocked category that *does* have
        # off-contract spend, or the reverted arithmetic works out to
        # zero anyway and the suite cannot see the difference.
        "a gap that cannot be closed still shows a difference",
        "src/sug/engine.py",
        "        price_gap = 0.0\n"
        "        addressable_saving = 0.0\n",
        "        price_gap = (\n"
        "            _gap_per_unit(category)\n"
        "            * category.units\n"
        "            * category.off_contract_share\n"
        "        )\n"
        "        addressable_saving = price_gap * policy.capture_rate\n",
    ),
    (
        # A category nobody is going to remediate is not costing the
        # business anything to leave alone. Netting the remediation
        # against a saving of zero reports a negative saving, and that
        # number flows into the total for the whole book.
        "a blocked category pays for its own remediation",
        "src/sug/engine.py",
        "    saving = gross_saving - category.remediation_cost if addressable else 0.0\n",
        "    saving = gross_saving - category.remediation_cost\n",
    ),
    (
        # The business will not get the whole difference. A tool that
        # books the whole of it is a tool that overstates.
        "the whole price gap is claimed as a saving",
        "src/sug/engine.py",
        "        addressable_saving = price_gap * policy.capture_rate\n",
        "        addressable_saving = price_gap\n",
    ),
    (
        # The gap is the money spent above the benchmark, on the spend
        # that happened without an agreement.
        "the gap counts the spend that is under an agreement",
        "src/sug/engine.py",
        "            price_gap = (\n"
        "                _gap_per_unit(category)\n"
        "                * category.units\n"
        "                * category.off_contract_share\n"
        "            )\n",
        "            price_gap = (\n"
        "                _gap_per_unit(category)\n"
        "                * category.units\n"
        "            )\n",
    ),
    (
        # The headline that introduces the list of categories worth
        # fixing has to quote the sum of that list.
        "the headline quotes the whole book and not the list under it",
        "src/sug/report.py",
        '        lines.append(f"  {money(plan.worth_fixing_saving)} would be saved by:")\n',
        '        lines.append(f"  {money(plan.total_saving)} would be saved by:")\n',
    ),
    (
        # The business's label is a claim. Printing it on the "the
        # gap" line when the tool has just judged the gap unclosable
        # prints the claim as a confirmed finding.
        "the businesss label is shown as a confirmed finding",
        "src/sug/report.py",
        '        lines.append(\n'
        '            f"    it was put on the list as     {_gap_words(category.gap)}"\n'
        "        )\n"
        '        lines.append(\n'
        '            f"    but there is no gap to close   {verdict.blocked_reason}"\n'
        "        )\n",
        '        lines.append(f"    the gap                     {_gap_words(category.gap)}")\n'
        '        lines.append(\n'
        '            f"    but there is no gap to close   {verdict.blocked_reason}"\n'
        "        )\n",
    ),
    (
        # There is no action to weigh, so there is nothing to price.
        "a blocked category is priced for a remediation",
        "src/sug/report.py",
        '    lines.append("  WHAT IT WOULD COST")\n'
        "    if verdict.addressable:\n"
        "        lines.append(\n"
        '            f"    bringing it under management {money(verdict.remediation_cost)}"\n'
        "        )\n"
        "        lines.append(\n"
        '            f"    and it would save            {money(verdict.saving)}"\n'
        '            f" over {policy.horizon_months} periods"\n'
        "        )\n"
        "    else:\n",
        '    lines.append("  WHAT IT WOULD COST")\n'
        "    if True:\n"
        "        lines.append(\n"
        '            f"    bringing it under management {money(verdict.remediation_cost)}"\n'
        "        )\n"
        "        lines.append(\n"
        '            f"    and it would save            {money(verdict.saving)}"\n'
        '            f" over {policy.horizon_months} periods"\n'
        "        )\n"
        "    else:\n",
    ),
    (
        # A lump sum's share of addressable spend is not a price
        # difference, and must not be printed on the line a price
        # difference goes on.
        "a lump sums share is shown as a price difference",
        "src/sug/report.py",
        '            lines.append(\n'
        '                f"    of which is addressable       {money(verdict.price_gap)} a period"\n'
        "            )\n",
        '            lines.append(\n'
        '                f"    the difference               {money(verdict.price_gap)} a period"\n'
        "            )\n",
    ),
    (
        # The categories are ordered by what they are worth, dearest
        # first, so the reader starts at the top of the list.
        "the categories are not ordered by what they are worth",
        "src/sug/engine.py",
        "    verdicts = tuple(\n"
        "        sorted(\n"
        "            (analyse(c, policy) for c in categories),\n"
        "            key=lambda v: v.addressable_saving,\n"
        "            reverse=True,\n"
        "        )\n"
        "    )\n",
        "    verdicts = tuple(analyse(c, policy) for c in categories)\n",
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
        base = Path(tmp) / "sug"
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
