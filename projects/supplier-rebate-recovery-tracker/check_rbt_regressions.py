#!/usr/bin/env python3
"""Prove the tests guard the rules they claim to guard.

Each entry below puts one broken behaviour back and checks the test
suite goes **red**. A revert that passes silently is not a pass: it
means the test does not actually guard the rule, and the fix is to find
out why -- almost always because the fixture did not isolate the rule --
and fix the fixture. Weakening the assertion is never the answer.

Run it from the project root:

    python3 check_rbt_regressions.py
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
        "the material amount is not applied to the verdict",
        "src/rbt/model.py",
        "        if self.recoverable >= self.policy.material_amount:\n"
        "            return Verdict.CLAIM\n",
        "        if self.recoverable > 0:\n"
        "            return Verdict.CLAIM\n",
    ),
    # ---------------------------------------------------------------- D2
    (
        "the rebate rate is rendered as a whole number of percent",
        "src/rbt/report.py",
        '            f"    the rebate                  {verdict.reached_band.rate * 100:g}%"',
        '            f"    the rebate                  {verdict.reached_band.rate * 100:.0f}%"',
    ),
    # ---------------------------------------------------------------- D3
    (
        "the reason says a tier was not reached when one was",
        "src/rbt/engine.py",
        "    # A claim worth making comes first, because it is money.\n"
        "    if recoverable >= policy.material_amount:\n",
        "    if tier is Tier.REACHED:\n"
        "        if recoverable >= policy.material_amount:\n"
        "            return (\n"
        '                f"the business earned {earned:,.2f} and has not claimed it, and"\n'
        '                f" there are {period.days_to_claim} days left to claim it"\n'
        "            )\n"
        "        return (\n"
        '            f"the business earned {earned:,.2f} and has not claimed it, but"\n'
        '            f" that is less than the {policy.material_amount:,.2f} the business"\n'
        '            f" says is worth chasing"\n'
        "        )\n"
        "    # A claim worth making comes first, because it is money.\n"
        "    if recoverable >= policy.material_amount:\n",
    ),
    # ---------------------------------------------------------------- D4
    (
        "the chase spend is labelled as qualifying spend",
        "src/rbt/report.py",
        '            f" of spend"\n',
        '            f" of qualifying spend"\n',
    ),
    # ---------------------------------------------------------------- D5
    (
        "the summary does not say what the worth-claiming total is",
        "src/rbt/report.py",
        "    lines.append(\n"
        '        f"  {money(book.worth_claiming_total)} of that is worth claiming,"\n'
        '        f" and the rest is too small to be worth the email"\n'
        "    )\n",
        "",
    ),
    # ---------------------------------------------------------------- D6
    (
        "a small claim is reported as nothing to do",
        "src/rbt/model.py",
        "        if self.recoverable > 0:\n"
        "            return Verdict.MINOR\n"
        "        return Verdict.MONITOR\n",
        "        return Verdict.MONITOR\n",
    ),
    # ---------------------------------------------------------------- D7
    (
        "the small claim is checked before the chase",
        "src/rbt/model.py",
        "        # The chase is checked before the small claim, because a chase\n"
        "        # is worth more than the small claim it would sit alongside.\n"
        "        # Checking the small claim first would hide the chase entirely\n"
        "        # on a period that happened to have both.\n"
        "        if self.chase_worth is not None and self.chase_worth > 0:\n"
        "            return Verdict.CHASE\n"
        "        if self.recoverable > 0:\n"
        "            return Verdict.MINOR\n",
        "        if self.recoverable > 0:\n"
        "            return Verdict.MINOR\n"
        "        if self.chase_worth is not None and self.chase_worth > 0:\n"
        "            return Verdict.CHASE\n",
    ),
    # ---------------------------------------------------------------- D8
    (
        "the chase is not netted against the rebate already earned",
        "src/rbt/engine.py",
        "        already = band.rate * qualifying_spend if band is not None else 0.0\n"
        "        gain = (next_band.rate * next_band.threshold - already)"
        " * policy.chase_rate\n",
        "        gain = next_band.rate * next_band.threshold * policy.chase_rate\n",
    ),
    # ---------------------------------------------------------------- D9
    (
        "the reason text branches on the tier rather than the verdict",
        "src/rbt/engine.py",
        "    # A claim worth making comes first, because it is money.\n"
        "    if recoverable >= policy.material_amount:\n"
        "        return (\n"
        '            f"the business earned {earned:,.2f} and has not claimed it, and"\n'
        '            f" there are {period.days_to_claim} days left to claim it"\n'
        "        )\n"
        "\n"
        "    # Then the chase, which is worth more than the small claim it\n"
        "    # would otherwise sit alongside.\n"
        "    if chase_worth is not None and chase_worth > 0:\n",
        "    if tier is Tier.REACHED:\n"
        "        if recoverable >= policy.material_amount:\n"
        "            return (\n"
        '                f"the business earned {earned:,.2f} and has not claimed it, and"\n'
        '                f" there are {period.days_to_claim} days left to claim it"\n'
        "            )\n"
        "        return (\n"
        '            f"the business earned {earned:,.2f} and has not claimed it, but"\n'
        '            f" that is less than the {policy.material_amount:,.2f} the business"\n'
        '            f" says is worth chasing"\n'
        "        )\n"
        "    if chase_worth is not None and chase_worth > 0:\n"
        "        return (\n"
        '            f"the business has not reached a tier, but spending"\n'
        '            f" {chase_spend:,.2f} more would be worth {chase_worth:,.2f}"\n'
        "        )\n"
        "    if recoverable > 0:\n"
        "        return (\n"
        '            f"the business earned {earned:,.2f} and has not claimed it, but"\n'
        '            f" that is less than the {policy.material_amount:,.2f} the business"\n'
        '            f" says is worth chasing"\n'
        "        )\n"
        "\n"
        "    # A claim worth making comes first, because it is money.\n"
        "    if recoverable >= policy.material_amount:\n",
    ),
    # ---------------------------------------------------------------- D10
    (
        "the qualifying share is not applied to the spend",
        "src/rbt/engine.py",
        "    qualifying_spend = period.spend * agreement.qualifying_share\n",
        "    qualifying_spend = period.spend\n",
    ),
    # ---------------------------------------------------------------- D11
    (
        "the qualifying share is rendered as a whole number of percent",
        "src/rbt/report.py",
        '        f" ({agreement.qualifying_share * 100:g}%)",',
        '        f" ({agreement.qualifying_share * 100:.0f}%)",',
    ),
    # ---------------------------------------------------------------- D12
    (
        "the chase rate is not stated",
        "src/rbt/report.py",
        '                f" at a {policy.chase_rate * 100:g}% chase rate"\n',
        "",
    ),
    # ---------------------------------------------------------------- D13
    (
        "the lapsed total counts the collection rate as a loss",
        "src/rbt/model.py",
        '        return sum(v.earned for v in self.verdicts if v.tier is Tier.LAPSED)\n',
        "        return sum(v.earned - v.recoverable for v in self.verdicts)\n",
    ),
    # ---------------------------------------------------------------- D14
    (
        "the lapsed money is also counted as uncollected",
        "src/rbt/model.py",
        "        return sum(\n"
        "            v.earned - v.recoverable\n"
        "            for v in self.verdicts\n"
        "            if v.tier is not Tier.LAPSED\n"
        "        )\n",
        "        return sum(v.earned - v.recoverable for v in self.verdicts)\n",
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
