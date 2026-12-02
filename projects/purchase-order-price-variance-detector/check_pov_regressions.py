#!/usr/bin/env python3
"""Prove the tests guard the rules they claim to guard.

Each entry below puts one broken behaviour back and checks the test
suite goes **red**. A revert that passes silently is not a pass: it
means the test does not actually guard the rule, and the fix is to find
out why -- almost always because the fixture did not isolate the rule --
and fix the fixture. Weakening the assertion is never the answer.

Run it from the project root:

    python3 check_pov_regressions.py
"""

from __future__ import annotations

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
        "a quantity break is applied to a part it does not belong to",
        "src/pov/engine.py",
        "    applicable = [\n"
        "        b\n"
        "        for b in breaks\n"
        "        if b.part == contract.part and b.supplier == contract.supplier\n"
        "        and quantity >= b.quantity\n"
        "    ]\n",
        "    applicable = [b for b in breaks if quantity >= b.quantity]\n",
    ),
    # ---------------------------------------------------------------- D2
    (
        "the recovery rate is preceded by the wrong article",
        "src/pov/report.py",
        '            f" at {policy.recovery_rate * 100:g}% recovery rate"',
        '            f" at a {policy.recovery_rate * 100:g}% recovery rate"',
    ),
    # ---------------------------------------------------------------- D3
    (
        "the unpriced share is rendered to six significant figures",
        "src/pov/report.py",
        '        f" ({book.unpriced_share * 100:.1f}% of the book)"',
        '        f" ({book.unpriced_share * 100:g}% of the book)"',
    ),
    # ---------------------------------------------------------------- D4
    (
        "goods that were never delivered are not money the business can get back",
        "src/pov/engine.py",
        "    if undelivered_value > 0:\n"
        "        recoverable += undelivered_value * policy.recovery_rate\n",
        "",
    ),
    # ---------------------------------------------------------------- D5
    (
        "the worth-claiming list quotes the gross overpayment",
        "src/pov/report.py",
        '                f" -> {money(verdict.recoverable)}"\n',
        '                f" -> {money(verdict.total_variance)}"\n',
    ),
    # ---------------------------------------------------------------- D6
    (
        "the summary says the recoverable total is part of the overpayment",
        "src/pov/report.py",
        '        f"  {money(book.total_recoverable)} is expected back in all"\n',
        '        f"  {money(book.total_recoverable)} of that is expected back"\n',
    ),
    # ---------------------------------------------------------------- D7
    (
        "a short delivery at the agreed price is reported as nothing to do",
        "src/pov/model.py",
        "        if self.undelivered_value > 0:\n"
        "            if self.recoverable >= self.policy.material_amount:\n"
        "                return Verdict.CLAIM\n"
        "            return Verdict.DISPUTE\n",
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
    )
    return result.returncode


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        baseline_root = Path(tmp) / "baseline"
        shutil.copytree(ROOT, baseline_root, ignore=shutil.ignore_patterns("__pycache__"))

        print(f"baseline: {len(REVERTS)} reverts to check")
        if run_tests(baseline_root) != 0:
            print("FAIL: the suite does not pass before any revert is applied.")
            return 1
        print("baseline: the suite passes.\n")

        failures: list[str] = []

        for name, relative, fixed, broken in REVERTS:
            work = Path(tmp) / name.replace(" ", "_")
            shutil.copytree(baseline_root, work)
            target = work / relative

            text = target.read_text()
            if text.count(fixed) != 1:
                failures.append(
                    f"{name}\n    the fixed text was not found exactly once in "
                    f"{relative} (found {text.count(fixed)}) -- the revert is a "
                    f"no-op, so it cannot guard anything"
                )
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
