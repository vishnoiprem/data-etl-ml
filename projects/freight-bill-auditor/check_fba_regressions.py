#!/usr/bin/env python3
"""Prove the tests guard the rules they claim to guard.

Each entry below puts one broken behaviour back and checks the test
suite goes **red**. A revert that passes silently is not a pass: it
means the test does not actually guard the rule, and the fix is to
find out why -- almost always because the fixture did not isolate the
rule -- and fix the fixture. Weakening the assertion is never the
answer.

The defects listed here are the ones that were found by reading the
demo's output, in the order they were found. Each one is a behaviour
the tool had that made it lie to the reader.

Run it from the project root:

    python3 check_fba_regressions.py
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent

#: (what the revert does, file to patch, the FIXED text, the BROKEN text)
REVERTS: list[tuple[str, str, str, str]] = [
    # ---------------------------------------------------------------- D1
    (
        "the summary adds the gross gap to the recoverable",
        "src/fba/report.py",
        '        f"  {money(book.total_recoverable)} of the"\n'
        '        f" {money(book.total_excess_worthwhile)} is expected back, at a"\n'
        '        f" {_rate(book.policy.recovery_rate)} recovery rate"\n',
        '        f"  {money(book.total_recoverable)} of the"\n'
        '        f" {money(book.total_excess_worthwhile)} is expected back, at a"\n'
        '        f" {_rate(book.policy.recovery_rate)} recovery rate"\n'
        '        f"  {money(book.total_recoverable)} of that is on bills worth"\n'
        '        f" disputing"\n',
    ),
    # ---------------------------------------------------------------- D2
    (
        "the summary adds the recoverable to the two shares",
        "src/fba/report.py",
        '    lines.append(\n'
        '        f"  and the two add up to {money(gross)}, which is all of it"\n'
        '    )\n',
        '    lines.append(\n'
        '        f"  and the two add up to {money(gross)}, which is all of it"\n'
        '    )\n'
        '    lines.append(\n'
        '        f"  {money(book.total_recoverable)} of that is expected back"\n'
        '    )\n',
    ),
    # ---------------------------------------------------------------- D3
    (
        "a charge with no agreed rate counts as fine",
        "src/fba/model.py",
        "        if self.expected_amount is None:\n"
        "            return Verdict.UNEXPLAINED\n",
        "        if self.expected_amount is None:\n"
        "            return Verdict.ACCEPT\n",
    ),
    # ---------------------------------------------------------------- D4
    (
        "a charge below the agreed rate is treated as the business's favour",
        "src/fba/model.py",
        "        if self.excess is not None and self.excess < 0:\n"
        "            return Verdict.UNDERCHARGED\n",
        "        if self.excess is not None and self.excess < 0:\n"
        "            return Verdict.ACCEPT\n",
    ),
    # ---------------------------------------------------------------- D5
    (
        "the reason under a review contradicts the verdict",
        "src/fba/engine.py",
        '    if not charge_verdicts:\n'
        '        return (\n'
        '            f"this bill carries no charges to check, so there is nothing to"\n'
        '            f" judge"\n'
        '        )\n',
        '    if not charge_verdicts:\n'
        '        return (\n'
        '            f"this bill carries no charges to check, so there is nothing to"\n'
        '            f" dispute"\n'
        '        )\n',
    ),
    # ---------------------------------------------------------------- D6
    (
        "a charge with no agreed rate is not counted as unexplained",
        "src/fba/engine.py",
        "    unexplained_amount = sum(\n"
        "        v.charge.amount\n"
        "        for v in charge_verdicts\n"
        "        if v.expected_amount is None\n"
        "    )\n",
        "    unexplained_amount = 0.0\n",
    ),
    # ---------------------------------------------------------------- D7
    (
        "the free allowance is not taken off the chargeable units",
        "src/fba/model.py",
        "        return max(0.0, self.units - self.free_units - self.tolerance_units)\n",
        "        return self.units\n",
    ),
    # ---------------------------------------------------------------- D8
    (
        "the free allowance is not taken off at all",
        "src/fba/model.py",
        "        return max(0.0, self.units - self.free_units - self.tolerance_units)\n",
        "        return max(0.0, self.units - self.tolerance_units)\n",
    ),
    # ---------------------------------------------------------------- D9
    (
        "the recovery rate is ignored",
        "src/fba/model.py",
        "            if self.recoverable >= self.policy.material_amount:\n"
        "                return Verdict.DISPUTE\n",
        "            if self.recoverable > 0:\n"
        "                return Verdict.DISPUTE\n",
    ),
    # --------------------------------------------------------------- D10
    (
        "the out-of-step rate is worked out and never printed",
        "src/fba/report.py",
        "    if verdict.charge.agreed_rate is None or verdict.book_rate is None:\n"
        "        return []\n",
        "    if verdict.charge.agreed_rate is None or verdict.book_rate is None:\n"
        "        return []\n"
        "    if verdict.verdict.value != \"review\":\n"
        "        return []\n",
    ),
    # --------------------------------------------------------------- D11
    (
        "the share is rendered to six significant figures",
        "src/fba/report.py",
        '    return f"{rate * 100:.1f}%"\n',
        '    return f"{rate * 100:.6f}%"\n',
    ),
    # --------------------------------------------------------------- D12
    (
        "the accessorial share is not a share of the bill",
        "src/fba/model.py",
        "        billed = self.total_billed\n"
        "        if billed <= 0:\n"
        "            return 0.0\n"
        "        return self.total_accessorials / billed\n",
        "        billed = self.total_billed\n"
        "        if billed <= 0:\n"
        "            return 0.0\n"
        "        return self.total_accessorials\n",
    ),
    # --------------------------------------------------------------- D13
    (
        "the expected-back figure does not say where it is counted",
        "src/fba/report.py",
        '            f" {_rate(verdict.policy.recovery_rate)} recovery rate,"\n'
        '            f" and it is in the book\'s expected-back figure"\n',
        '            f" {_rate(verdict.policy.recovery_rate)} recovery rate"\n',
    ),
    # --------------------------------------------------------------- D16
    (
        "one chargeable unit is said in the plural",
        "src/fba/engine.py",
        '    units = "unit" if charge.chargeable_units == 1 else "units"\n',
        '    units = "units"\n',
    ),
    # --------------------------------------------------------------- D17
    (
        "the allowance sentence does not show the units charged",
        "src/fba/engine.py",
        '    parts = [f"{charge.units:g} units charged"]\n',
        '    parts = []\n',
    ),
    # --------------------------------------------------------------- D18
    (
        "a charge below the rate says the rate allows it",
        "src/fba/engine.py",
        '            f"the charge is {abs(excess):,.2f} below the agreed rate"\n'
        '            f"{allowance}, so the rate used is not the rate that was"\n'
        '            f" agreed"\n',
        '            f"the charge is {abs(excess):,.2f} less than the agreed rate"\n'
        '            f" allows, so the rate used is not the rate that was agreed"\n',
    ),
    # --------------------------------------------------------------- D19
    (
        "the count of charges is written with a lazy plural",
        "src/fba/engine.py",
        'def _count(number: int, noun: str) -> str:\n'
        '    """A count with the noun that goes with it.\n'
        '\n'
        '    "1 charge" and "2 charges". A lazy "(s)" makes the reader do the\n'
        '    work of working out which one they are looking at.\n'
        '    """\n'
        '    if number == 1:\n'
        '        return f"{number} {noun}"\n'
        '    return f"{number} {noun}s"\n',
        'def _count(number: int, noun: str) -> str:\n'
        '    """A count with the noun that goes with it."""\n'
        '    return f"{number} {noun}(s)"\n',
    ),
    # --------------------------------------------------------------- D20
    (
        "the bill's reason is worked out before the charges are marked",
        "src/fba/engine.py",
        "    rebuilt = tuple(\n"
        "        _bill(\n"
        "            v.shipment,\n"
        "            policy,\n"
        "            tuple(by_shipment.get(id(v.shipment), [])),\n"
        "        )\n"
        "        for v in verdicts\n"
        "    )\n",
        "    rebuilt = tuple(\n"
        "        replace(\n"
        "            v,\n"
        "            charge_verdicts=tuple(by_shipment.get(id(v.shipment), [])),\n"
        "        )\n"
        "        for v in verdicts\n"
        "    )\n",
    ),
    # --------------------------------------------------------------- D21
    (
        "the legend claims a review means every charge is agreed",
        "src/fba/report.py",
        '        Verdict.REVIEW,\n'
        '        "the bill is worth a second look: a charge is out of step with"\n'
        '        " the rest of the book, or the carrier has not explained it",\n',
        '        Verdict.REVIEW,\n'
        '        "every charge is agreed, but the bill is worth a second look",\n',
    ),
    # --------------------------------------------------------------- D22
    (
        "the book's rate is the mean of the other charges of the same kind",
        "src/fba/engine.py",
        "        book_rate = _lower_median(by_kind[verdict.charge.kind])\n",
        "        others = [\n"
        "            v.charge.agreed_rate\n"
        "            for v in verdicts\n"
        "            if v is not verdict\n"
        "            and v.charge.kind is verdict.charge.kind\n"
        "            and v.charge.agreed_rate is not None\n"
        "        ]\n"
        "        book_rate = statistics.median(others) if others else 0.0\n",
    ),
    # --------------------------------------------------------------- D23
    (
        "a rate within the tolerance is still called out of step",
        "src/fba/engine.py",
        "                rate_out_of_step=difference > policy.rate_tolerance,\n",
        "                rate_out_of_step=difference > 0,\n",
    ),
    # --------------------------------------------------------------- D24
    (
        "the verb does not agree with the count of charges",
        "src/fba/engine.py",
        'def _do_not_add_up(number: int) -> str:\n'
        '    """The verb that goes with the number of charges.\n'
        '\n'
        '    "1 charge that does not add up", "2 charges that do not add up".\n'
        '    """\n'
        '    if number == 1:\n'
        '        return "does not add up"\n'
        '    return "do not add up"\n',
        'def _do_not_add_up(number: int) -> str:\n'
        '    """The verb that goes with the number of charges."""\n'
        '    return "do not add up"\n',
    ),
    # --------------------------------------------------------------- D25
    (
        "a bill with two findings only says the first",
        "src/fba/engine.py",
        "    if findings:\n"
        '        if len(findings) == 1:\n'
        "            return findings[0]\n"
        '        return f"{findings[0]}, and {findings[1]}"\n',
        "    if findings:\n"
        "        return findings[0]\n",
    ),
    # --------------------------------------------------------------- D26
    (
        "the charge is called a rate",
        "src/fba/engine.py",
        '            f"{_count(len(out_of_step), \'charge\')} {verb} billed at a rate"\n'
        '            f" nobody else in the book is paying ({names})"\n',
        '            f"{_count(len(out_of_step), \'charge\')} {verb} a rate"\n'
        '            f" nobody else in the book is paying ({names})"\n',
    ),
    # --------------------------------------------------------------- D27
    (
        "the actions only say what to do about the first finding",
        "src/fba/report.py",
        "        out_of_step = [\n"
        "            v for v in verdict.charge_verdicts if v.rate_out_of_step\n"
        "        ]\n"
        "        if out_of_step:\n",
        "        out_of_step = []\n"
        "        if out_of_step:\n",
    ),
    # --------------------------------------------------------------- D28
    (
        "the unexplained money is not said to be outside the excess",
        "src/fba/report.py",
        '        f" with no agreed rate, so that part of it cannot be checked -- it"\n'
        '        f" is not in the {money(book.total_excess)} above"\n',
        '        f" with no agreed rate, so that part of it cannot be checked"\n',
    ),
    # --------------------------------------------------------------- D29
    (
        "the under-charged figure is measured across the bills",
        "src/fba/model.py",
        "        return sum(\n"
        "            abs(c.excess)\n"
        "            for v in self.verdicts\n"
        "            for c in v.charge_verdicts\n"
        "            if c.excess is not None and c.excess < 0\n"
        "        )\n",
        "        return sum(\n"
        "            abs(v.excess) for v in self.verdicts if v.excess < 0\n"
        "        )\n",
    ),
    # --------------------------------------------------------------- D30
    (
        "the under-charged sentence does not read properly",
        "src/fba/report.py",
        '        f"  and {money(book.total_undercharged)} was charged below the agreed"\n'
        '        f" rates, which is not in the {money(book.total_excess)} above either"\n'
        '        f" -- the rate used is not the rate agreed"\n',
        '        f"  and {money(book.total_undercharged)} of charges came in below the"\n'
        '        f" agreed rates, which is not in the {money(book.total_excess)} above"\n'
        '        f" either -- the rate used is not the rate agreed"\n',
    ),
    # --------------------------------------------------------------- D31
    (
        "the legend does not say what undercharged means",
        "src/fba/report.py",
        '        Verdict.UNDERCHARGED,\n'
        '        "a charge is below the agreed rate, so the rate used is not the rate agreed",\n',
        '        Verdict.UNDERCHARGED,\n'
        '        "the bill is below the agreed rates, so the rate used is not the rate agreed",\n',
    ),
    # --------------------------------------------------------------- D32
    (
        "a bill with no charges is reported as accepted",
        "src/fba/model.py",
        "        if not self.charge_verdicts:\n"
        "            return Verdict.NONE\n",
        "",
    ),
]


def run_tests(root: Path) -> int:
    """Run the suite in `root` and return the pytest exit code."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        cwd=root,
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    return result.returncode


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        baseline_root = Path(tmp) / "baseline"
        shutil.copytree(
            ROOT, baseline_root, ignore=shutil.ignore_patterns("__pycache__")
        )

        print(f"baseline: {len(REVERTS)} reverts to check")
        if run_tests(baseline_root) != 0:
            print("FAIL: the suite does not pass before any revert is applied.")
            return 1
        print("baseline: the suite passes.\n")

        failures: list[str] = []

        for name, relative, fixed, broken in REVERTS:
            work = Path(tmp) / name.replace(" ", "_")[:40]
            shutil.copytree(baseline_root, work)
            target = work / relative

            text = target.read_text()
            if text.count(fixed) != 1:
                failures.append(
                    f"{name}\n    the fixed text was not found exactly once in "
                    f"{relative} (found {text.count(fixed)}) -- the revert is a "
                    f"no-op, so it cannot guard anything"
                )
                print(f"  NO-OP        {name}")
                continue

            target.write_text(text.replace(fixed, broken))

            code = run_tests(work)
            if code == 0:
                failures.append(
                    f"{name}\n    the suite still passed -- the tests do not "
                    f"guard this rule"
                )
                print(f"  NOT GUARDED  {name}")
            else:
                print(f"  guarded      {name}")

        print()
        if failures:
            print(f"{len(failures)} of {len(REVERTS)} reverts are not guarded:\n")
            for failure in failures:
                print(f"  {failure}\n")
            print(
                "A revert that passes silently is a gap in the tests, not a "
                "victory.\nFix the fixture so it isolates the rule. Do not "
                "weaken the assertion."
            )
            return 1

        print(f"All {len(REVERTS)} of them are guarded.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
