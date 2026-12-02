#!/usr/bin/env python3
"""Revert each defect and prove the tests notice.

A test that cannot fail on the broken code is not guarding anything.
This script breaks the code in one way at a time and checks that the
test suite fails. Every entry below is a real defect that was found
by reading the demo's output, not by reading the code.

Run it with:

    python3 check_cdc_regressions.py

It exits 0 when every defect is guarded, and 1 when one is not.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src" / "cdc"

#: Each defect: a name, the file it lives in, the old text, the text
#: that puts the defect back, and the test that has to catch it.
#
#: The "old" is the code as it is now. The "new" is the code as it
#: was before the fix -- the defect. Each one has to be a genuine
#: change: a revert that is arithmetically identical to the original
#: would pass silently and would prove nothing.
REVERTS: tuple[tuple[str, str, str, str, str], ...] = (
    # ---------------------------------------------------------- D1
    (
        "D1 the duty rate line shows the duty owed, not the rate",
        "report.py",
        """    lines.append(f"    {'duty rate':<22} {_rate(_applicable_rate(verdict)):>14}")""",
        """    lines.append(
        f"    {'duty rate':<22} {money(verdict.duty_owed):>14} paid"
    )""",
        "test_the_rate_line_shows_a_rate_and_not_a_money_amount",
    ),
    # ---------------------------------------------------------- D1b
    (
        "D1b the rate leaves out the additional measure",
        "report.py",
        """    return base + line.additional_measure""",
        """    return base""",
        "test_the_rate_includes_the_additional_measure",
    ),
    # ---------------------------------------------------------- D2
    (
        "D2 the headline does not name the declarations it covers",
        "report.py",
        """        names = ", ".join(book.claimed_references)
        lines.append(
            f"  {money(book.total_claimed)} of the over-payment is on"
            f" declarations worth claiming -- {names}"
        )""",
        """        lines.append(
            f"  {money(book.total_claimed)} of the over-payment is on"
            f" declarations worth claiming"
        )""",
        "test_the_headline_names_the_declarations_it_covers",
    ),
    # ---------------------------------------------------------- D3/D4
    (
        "D3 an invalid preference is in the list of things to claim on",
        "model.py",
        """        return tuple(v for v in self.verdicts if v.verdict is Verdict.OVERPAID)""",
        """        return tuple(
            v
            for v in self.verdicts
            if v.verdict in (Verdict.OVERPAID, Verdict.PREFERENCE_WRONG)
        )""",
        "test_an_invalid_preference_is_not_in_the_claiming_list",
    ),
    # ---------------------------------------------------------- D4
    (
        "D4 an invalid preference is not in the list to amend",
        "model.py",
        """            in (
                Verdict.UNDERPAID,
                Verdict.MISCLASSIFIED,
                Verdict.VALUE_WRONG,
                Verdict.PREFERENCE_WRONG,
            )""",
        """            in (
                Verdict.UNDERPAID,
                Verdict.MISCLASSIFIED,
                Verdict.VALUE_WRONG,
            )""",
        "test_an_invalid_preference_is_in_the_amending_list",
    ),
    # ---------------------------------------------------------- D5
    (
        "D5 the exposure of a wrong classification is nothing",
        "engine.py",
        """        return max(duty_owed, declaration.duty_paid)""",
        """        return 0.0""",
        "test_a_wrong_line_is_exposed_by_what_was_paid_on_it",
    ),
    # ---------------------------------------------------------- D5b
    (
        "D5b the exposure of an invalid preference is nothing",
        "engine.py",
        """        # The tool already worked the duty out at the *ordinary*
        # rate, because the preference is not valid. That duty is
        # what the authority will ask for, and it is at risk because
        # the declaration paid the preferential rate instead.
        return duty_owed""",
        """        return 0.0""",
        "test_an_invalid_preference_is_exposed_by_the_duty_it_owes",
    ),
    # ---------------------------------------------------------- D5c
    (
        "D5c the exposure of a wrong value is nothing",
        "engine.py",
        """    if wrong_value or restricted:
        # The authority will assess the duty on the right value,
        # which is what `duty_owed` is.
        return duty_owed""",
        """    if wrong_value or restricted:
        return 0.0""",
        "test_a_wrong_value_on_a_duty_line_is_exposed_by_the_duty_owed",
    ),
    # ---------------------------------------------------------- D6
    (
        "D6 the misclassified line is part of the over-payment block",
        "report.py",
        """    lines.extend(_difference_lines(book))
    lines.append("")
    lines.extend(_misclassified_lines(book))""",
        """    lines.extend(_difference_lines(book))
    lines.extend(_misclassified_lines(book))""",
        "test_the_misclassified_line_is_not_inside_the_overpayment_split",
    ),
    # ---------------------------------------------------------- D6b
    (
        "D6b the misclassified line reads as a continuation",
        "report.py",
        """        f"  {money(book.total_misclassified)} of duty was paid on goods that"
        f" were classified under the wrong line, so none of it can be relied on\"""",
        """        f"  and {money(book.total_misclassified)} of duty was paid on goods"
        f" that were classified under the wrong line, so none of it can be"
        f" relied on\"""",
        "test_the_misclassified_line_is_not_inside_the_overpayment_split",
    ),
    # ---------------------------------------------------------- D7
    (
        "D7 the reason for a misclassification does not name the money",
        "engine.py",
        """            f" {correct_line.description} -- and {declaration.duty_paid:,.2f}"
            f" of duty was paid on it\"""",
        """            f" {correct_line.description}\"""",
        "test_the_reason_for_a_misclassification_names_the_money_paid",
    ),
    # ---------------------------------------------------------- D8
    (
        "D8 the over-payment is not fully accounted for",
        "model.py",
        """        return sum(
            v.difference
            for v in self.verdicts
            if v.difference > 0 and v.declaration.reference not in claimed
        )""",
        """        return 0.0""",
        "test_the_whole_overpayment_is_accounted_for",
    ),
    # ---------------------------------------------------------- D9
    (
        "D9 a wrong value is lumped in with an underpayment",
        "engine.py",
        """            if gap > limit:
                if abs(difference) == 0:""",
        """            if gap > limit:
                if False:""",
        "test_the_reason_for_a_wrong_value_does_not_say_the_duty_is_short",
    ),
    # ---------------------------------------------------------- D10
    (
        "D10 the amending list shows the difference, not the exposure",
        "report.py",
        """            if verdict.exposure > 0:
                amount = f"{money(verdict.exposure)} at stake\"""",
        """            if abs(verdict.difference) > 0:
                amount = f"{money(abs(verdict.difference))} at stake\"""",
        "test_the_amending_list_shows_what_is_at_stake",
    ),
    # ---------------------------------------------------------- D10b
    (
        "D10b a declaration with nothing at stake says nothing",
        "report.py",
        """            elif verdict.restricted:
                amount = "no duty at stake, but it cannot be imported without a licence"
            else:
                amount = "no duty at stake, but the declaration is still wrong\"""",
        """            else:
                amount = f"{money(verdict.exposure)} at stake\"""",
        "test_a_declaration_with_nothing_at_stake_says_so_plainly",
    ),
    # ---------------------------------------------------------- D11
    (
        "D11 the preference at risk measures the duty paid, not the risk",
        "model.py",
        """        return sum(
            v.exposure
            for v in self.verdicts
            if v.preference_invalid
        )""",
        """        return sum(
            v.declaration.duty_paid
            for v in self.verdicts
            if v.preference_invalid
        )""",
        "test_the_preference_at_risk_is_the_money_that_can_be_asked_for",
    ),
    # ---------------------------------------------------------- D13
    (
        "D13 the legend explains a verdict that cannot happen",
        "report.py",
        """    (
        Verdict.REVIEW,
        "nothing is wrong that can be named, but the declaration is worth a"
        " second look",
    ),""",
        """    (
        Verdict.REVIEW,
        "nothing is wrong that can be named, but the declaration is worth a"
        " second look",
    ),
    (
        Verdict.NONE,
        "there is nothing to judge",
    ),""",
        "test_no_verdict_in_the_legend_is_unreachable",
    ),
    # ---------------------------------------------------------- D14
    (
        "D14 the declared rate is not shown when the line is wrong",
        "report.py",
        """    declared_rate = _declared_rate(declaration)
    if declared_rate is not None and declared_rate != _applicable_rate(verdict):""",
        """    declared_rate = None
    if declared_rate is not None and declared_rate != _applicable_rate(verdict):""",
        "test_the_declared_rate_is_shown_when_the_line_is_wrong",
    ),
    # ---------------------------------------------------------- D12
    (
        "D12 the underpayment line does not say what it covers",
        "report.py",
        """            f"  {money(under)} less duty was paid than was owed on the"
            f" declarations that were simply underpaid\"""",
        """            f"  {money(under)} less duty was paid than was owed\"""",
        "test_the_underpayment_line_says_which_declarations_it_covers",
    ),
)


def run_tests() -> bool:
    """Run the suite. Returns True when it passed."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-p", "no:cacheprovider", "-x", "-q"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    return result.returncode == 0


def main() -> int:
    """Revert each defect in turn and prove the suite catches it."""
    if not run_tests():
        print("The suite does not pass to begin with. Fix that first.")
        return 1

    failures: list[str] = []
    print(f"Reverting {len(REVERTS)} defects, one at a time.\n")

    for name, filename, new_text, old_text, test in REVERTS:
        target = SRC / filename
        original = target.read_text()
        count = original.count(new_text)
        if count != 1:
            print(f"  NOT GUARDED  {name}")
            print(f"    the anchor appears {count} times in {filename} -- the revert")
            print("    cannot be applied, so nothing was proved")
            failures.append(name)
            continue

        try:
            target.write_text(original.replace(new_text, old_text))
            passed = run_tests()
        finally:
            target.write_text(original)

        if passed:
            print(f"  NOT GUARDED  {name}")
            print(f"    {test} still passed with the defect put back")
            failures.append(name)
        else:
            print(f"  guarded      {name}")

    print()
    if failures:
        print(f"{len(failures)} of {len(REVERTS)} defects are not guarded:")
        for name in failures:
            print(f"  - {name}")
        return 1

    print(f"All {len(REVERTS)} defects are guarded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
