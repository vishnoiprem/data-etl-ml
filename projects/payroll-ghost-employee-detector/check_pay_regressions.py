#!/usr/bin/env python3
"""Prove the tests guard the defects.

Every defect found while building this project is listed below as a
**revert**: a change that puts the defect back. The checker applies
each revert to a copy of the source, runs the suite, and checks that a
test actually **failed**.

Two rules make the result mean something.

**A suite that BREAKS is not a suite that NOTICED.** A revert that
leaves the source unimportable produces a collection ERROR. That is
not a test noticing the defect -- it is the checker breaking, and it
would count as guarded for every defect it touched. Only a `FAILED `
line counts.

**Every revert needs a test that fails on it ALONE.** Running the
whole suite proves the revert is caught *somewhere*, which is not the
same thing: two reverts that both touch one number mask each other.
Each revert below names the single test that must catch it, and the
checker runs that test on its own.

Run it with no arguments to check every revert.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

PROJECT = Path(__file__).resolve().parent


@dataclass
class Revert:
    """One defect, and the change that puts it back."""

    #: What this defect was.
    name: str

    #: The file to change, relative to the project.
    file: str

    #: The text to find.
    old: str

    #: The text to put in its place.
    new: str

    #: The single test that must catch it.
    caught_by: str

    #: More changes to the same file, applied together.
    also: list[tuple[str, str]] = field(default_factory=list)

    #: Changes to other files, applied together.
    also_in: list[tuple[str, str, str]] = field(default_factory=list)

    def apply(self, root: Path) -> None:
        """Put this defect back in the copy of the project."""
        target = root / self.file
        text = target.read_text()
        if text.count(self.old) != 1:
            raise AssertionError(
                f"the anchor appears {text.count(self.old)} times in {self.file}, "
                f"so the revert is not safe to apply"
            )
        target.write_text(text.replace(self.old, self.new))
        for extra_old, extra_new in self.also:
            text = target.read_text()
            if text.count(extra_old) != 1:
                raise AssertionError(
                    f"the extra anchor appears {text.count(extra_old)} times in "
                    f"{self.file}, so the revert is not safe to apply"
                )
            target.write_text(text.replace(extra_old, extra_new))
        for other_file, other_old, other_new in self.also_in:
            other = root / other_file
            text = other.read_text()
            if text.count(other_old) != 1:
                raise AssertionError(
                    f"the anchor appears {text.count(other_old)} times in "
                    f"{other_file}, so the revert is not safe to apply"
                )
            other.write_text(text.replace(other_old, other_new))


REVERTS = [
    Revert(
        name="X1 -- a final payment for a leaver was charged as a ghost",
        file="src/pay/engine.py",
        old=(
            "    if payment.is_final_payment:\n"
            "        # The payroll has said this is the last payment for the\n"
            "        # employee. That is what a final payment is, and it is\n"
            "        # legitimate: it is the accrued holiday and the last\n"
            "        # timesheet. It is not a ghost payment and it is not charged.\n"
            "        return None\n"
        ),
        new=(
            "    if False:\n"
            "        pass\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheTerminatedGhost::"
            "test_a_final_payment_for_a_terminated_employee_is_not_a_ghost"
        ),
    ),
    Revert(
        name="X2 -- the duplicate check ignored the period",
        file="src/pay/engine.py",
        old=(
            "        if other_payment.period != payment.period:\n"
            "            # A different period is not a duplicate. Two employees on a\n"
            "            # joint account are paid in different periods and that is\n"
            "            # how it should be.\n"
            "            continue\n"
        ),
        new=(
            "        if False:\n"
            "            continue\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheDuplicateAccount::"
            "test_two_employees_paid_into_one_account_in_different_periods_is_not"
        ),
    ),
    Revert(
        name="X3 -- the duplicate check did not look at the earnings types",
        file="src/pay/engine.py",
        old=(
            "    if not payment.is_earnings(book.policy.earnings_types):\n"
            "        return findings\n"
        ),
        new=(
            "    if False:\n"
            "        return findings\n"
        ),
        also=[
            (
                "        if not other_payment.is_earnings(book.policy.earnings_types):\n"
                "            continue\n",
                "        if False:\n"
                "            continue\n",
            ),
        ],
        caught_by=(
            "tests/test_pay_engine.py::TestTheDuplicateAccount::"
            "test_an_expense_reimbursement_is_not_a_duplicate"
        ),
    ),
    Revert(
        name="X4 -- an account the business knows is shared was flagged",
        file="src/pay/engine.py",
        old=(
            "    if account is not None and account.shared_account:\n"
            "        # The business knows this account is shared. Flagging it would\n"
            "        # be flagging something that has already been looked at.\n"
            "        return findings\n"
        ),
        new=(
            "    if False:\n"
            "        return findings\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheDuplicateAccount::"
            "test_a_known_shared_account_is_not_a_duplicate"
        ),
    ),
    Revert(
        name="X5 -- the termination was compared against the period, not the pay date",
        file="src/pay/engine.py",
        old=(
            "    if run.pay_date <= employee.terminated_on:\n"
            "        return False\n"
        ),
        new=(
            "    if False:\n"
            "        return False\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheTerminatedGhost::"
            "test_the_termination_is_compared_against_the_pay_date"
        ),
    ),
    Revert(
        name="X6 -- the payment for the month somebody left in was a ghost",
        file="src/pay/engine.py",
        old=(
            "    return period_start > employee.terminated_on\n"
        ),
        new=(
            "    return run.pay_date > employee.terminated_on\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheTerminatedGhost::"
            "test_a_payment_before_the_termination_is_not_a_ghost"
        ),
    ),
    Revert(
        name="X7 -- a leaver's whole year's salary was charged for one ghost payment",
        file="src/pay/engine.py",
        old=(
            "        kind=FindingKind.TERMINATED_STILL_PAID,\n"
            "        employee_id=employee.employee_id,\n"
            "        payment=payment,\n"
            "        amount=payment.gross_amount,\n"
        ),
        new=(
            "        kind=FindingKind.TERMINATED_STILL_PAID,\n"
            "        employee_id=employee.employee_id,\n"
            "        payment=payment,\n"
            "        amount=employee.annual_salary,\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheTerminatedGhost::"
            "test_the_ghost_money_is_the_money_paid_after_the_termination"
        ),
    ),
    Revert(
        name="X8 -- a payment with no timesheet was also an hours jump",
        file="src/pay/engine.py",
        old=(
            "    if any(\n"
            "        finding.treatment is MoneyTreatment.RECOVERABLE for finding in findings\n"
            "    ):\n"
            "        return findings\n"
            "\n"
            "    hours_jump = _hours_jump_finding(employee, payment, book)\n"
        ),
        new=(
            "    hours_jump = _hours_jump_finding(employee, payment, book)\n"
        ),
        also=[
            (
                "    if not payment.has_timesheet:\n"
                "        # There is no timesheet behind this payment at all, so there\n"
                "        # is nothing to compare the hours paid against. The absence of\n"
                "        # a timesheet is the other rule's job, and reporting it twice\n"
                "        # would put the same money on the book twice under two names.\n"
                "        return None\n"
                "\n",
                "",
            ),
        ],
        caught_by=(
            "tests/test_pay_engine.py::TestTheNoTimesheet::"
            "test_the_no_timesheet_finding_is_not_also_an_hours_jump"
        ),
    ),
    Revert(
        name="X9 -- the timesheet on file was not used as the evidence",
        file="src/pay/engine.py",
        old=(
            "    if book.timesheet_for(employee.employee_id, payment.period) is not None:\n"
            "        # There is a timesheet on file for this employee in this\n"
            "        # period, even though the payment record does not carry the\n"
            "        # flag. The flag is a payroll note; the file is the evidence.\n"
            "        return None\n"
        ),
        new=(
            "    if False:\n"
            "        return None\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheNoTimesheet::"
            "test_a_timesheet_on_file_saves_the_payment"
        ),
    ),
    Revert(
        name="X10 -- a salary above the band was reported as money owed back",
        file="src/pay/engine.py",
        old=(
            "        amount=payment.gross_amount,\n"
            "        treatment=MoneyTreatment.QUERY_ONLY,\n"
            "        reason_text=reason,\n"
            "        action_text=(\n"
            "            f\"Check whether {employee.name}'s band should be raised, or \"\n"
            "            f\"whether the pay was set by mistake.\"\n"
            "        ),\n"
        ),
        new=(
            "        amount=payment.gross_amount,\n"
            "        treatment=MoneyTreatment.RECOVERABLE,\n"
            "        reason_text=reason,\n"
            "        action_text=(\n"
            "            f\"Check whether {employee.name}'s band should be raised, or \"\n"
            "            f\"whether the pay was set by mistake.\"\n"
            "        ),\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheAboveBand::"
            "test_the_above_band_money_does_not_come_back"
        ),
    ),
    Revert(
        name="X11 -- a final payment was annualised and called above the band",
        file="src/pay/engine.py",
        old=(
            "    if payment.is_final_payment:\n"
            "        return None\n"
        ),
        new=(
            "    if False:\n"
            "        return None\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheAboveBand::"
            "test_a_final_payment_is_not_above_the_band"
        ),
    ),
    Revert(
        name="X12 -- a recoverable payment was also counted as a band query",
        file="src/pay/engine.py",
        old=(
            "    if any(\n"
            "        finding.treatment is MoneyTreatment.RECOVERABLE for finding in findings\n"
            "    ):\n"
            "        return findings\n"
        ),
        new=(
            "    if False:\n"
            "        return findings\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheAboveBand::"
            "test_a_recoverable_payment_is_not_also_a_band_query"
        ),
    ),
    Revert(
        name="X13 -- a recoverable payment was also counted as an hours query",
        file="src/pay/engine.py",
        old=(
            "    if any(\n"
            "        finding.treatment is MoneyTreatment.RECOVERABLE for finding in findings\n"
            "    ):\n"
            "        return findings\n"
        ),
        new=(
            "    if False:\n"
            "        return findings\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheHoursJump::"
            "test_a_recoverable_payment_is_not_also_an_hours_query"
        ),
    ),
    Revert(
        name="X14 -- one payment with two findings was counted twice",
        file="src/pay/engine.py",
        old=(
            "        amounts.setdefault(key, finding.amount)\n"
        ),
        new=(
            "        amounts[key] = finding.amount\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheTerminatedGhost::"
            "test_the_first_finding_on_a_payment_sets_the_figure"
        ),
    ),
    Revert(
        name="X15 -- the review date was a setting that changed nothing",
        file="src/pay/engine.py",
        old=(
            "    as_at = book.policy.as_at\n"
            "    if as_at is None:\n"
            "        return True\n"
            "    run = book.run_for(payment.run_id)\n"
            "    if run is None:\n"
            "        return True\n"
            "    return run.pay_date <= as_at\n"
        ),
        new=(
            "    return True\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheReviewDate::"
            "test_a_payment_after_the_review_date_is_out_of_scope"
        ),
    ),
    Revert(
        name="X16 -- three employees on one account got two findings",
        file="src/pay/engine.py",
        old=(
            "    first = min(\n"
            "        (employee.employee_id, *(other.employee_id for other, _ in others))\n"
            "    )\n"
            "    if employee.employee_id != first:\n"
            "        return findings\n"
        ),
        new=(
            "    first = employee.employee_id\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheDuplicateAccount::"
            "test_three_employees_on_one_account_get_one_finding"
        ),
    ),
    Revert(
        name="X17 -- the duplicate money was one employee's payment, not the whole",
        file="src/pay/engine.py",
        old=(
            "    amount = sum(amounts[1:])\n"
        ),
        new=(
            "    amount = payment.gross_amount\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheDuplicateAccount::"
            "test_the_duplicate_money_is_the_payments_less_the_largest"
        ),
    ),
    Revert(
        name="X18 -- the rows did not say which money they were",
        file="src/pay/report.py",
        old=(
            "            f\"{_action_text(assessment)}  \"\n"
            "            f\"{_treatment_word(assessment)}  {kinds}\"\n"
        ),
        new=(
            "            f\"{_action_text(assessment)}  {kinds}\"\n"
        ),
        caught_by=(
            "tests/test_pay_report.py::TestTheAttentionList::"
            "test_each_row_says_whether_its_money_can_come_back"
        ),
    ),
    Revert(
        name="X19 -- a salary payment with no timesheet was a finding",
        file="src/pay/engine.py",
        old=(
            "    if payment.type not in (PaymentType.HOURLY, PaymentType.OVERTIME):\n"
            "        return None\n"
            "    if payment.has_timesheet:\n"
            "        return None\n"
        ),
        new=(
            "    if payment.has_timesheet:\n"
            "        return None\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheNoTimesheet::"
            "test_a_salary_payment_with_no_timesheet_is_not_a_finding"
        ),
    ),
    Revert(
        name="X20 -- a salaried employee was given an hours jump",
        file="src/pay/engine.py",
        old=(
            "    if payment.type not in (PaymentType.HOURLY, PaymentType.OVERTIME):\n"
            "        return None\n"
            "\n"
            "    threshold = book.policy.hours_jump_threshold\n"
        ),
        new=(
            "    threshold = book.policy.hours_jump_threshold\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheHoursJump::"
            "test_a_salary_payment_does_not_have_a_hours_jump"
        ),
    ),
    Revert(
        name="X21 -- the monthly pay was not annualised before the band",
        file="src/pay/engine.py",
        old=(
            "    annualised = payment.gross_amount * periods_per_year\n"
        ),
        new=(
            "    annualised = payment.gross_amount\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheAboveBand::"
            "test_the_monthly_payment_is_annualised_before_the_comparison"
        ),
    ),
    Revert(
        name="X22 -- the severity was cut on the count and not the money",
        file="src/pay/engine.py",
        old=(
            "        severity=_severity_for(\n"
            "            recoverable if recoverable > 0.0 else query, book.policy\n"
            "        ),\n"
        ),
        new=(
            "        severity=_severity_for(float(len(findings)), book.policy),\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheSeverity::"
            "test_the_severity_is_cut_on_the_money_not_the_number_of_employees"
        ),
    ),
    Revert(
        name="X23 -- the totals did not say how many employees they covered",
        file="src/pay/engine.py",
        old=(
            "    return sum(\n"
            "        1 for assessment in assessments if assessment.recoverable_amount > 0.0\n"
            "    )\n"
        ),
        new=(
            "    return 0\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheTotals::"
            "test_the_totals_say_how_many_employees_they_cover"
        ),
    ),
    Revert(
        name="X24 -- an employee who was not on the run was assessed anyway",
        file="src/pay/engine.py",
        old=(
            "    paid_ids = {\n"
            "        payment.employee_id\n"
            "        for payment in book.payments\n"
            "        if payment.run_id == book.run.run_id\n"
            "        and _payment_in_scope(payment, book)\n"
            "    }\n"
        ),
        new=(
            "    paid_ids = {\n"
            "        payment.employee_id\n"
            "        for payment in book.payments\n"
            "        if payment.run_id == book.run.run_id\n"
            "    }\n"
        ),
        caught_by=(
            "tests/test_pay_engine.py::TestTheBook::"
            "test_an_employee_paid_after_the_review_date_is_not_on_the_book"
        ),
    ),
]


def _noticed(output: str) -> bool:
    """Whether a test actually failed.

    A suite that BREAKS is not a suite that NOTICED. A collection
    ERROR -- the package will not import, or the file will not parse
    -- is the checker breaking, and it would count as guarded for
    every defect it touched. Only a FAILED test counts.
    """
    for line in output.splitlines():
        if line.startswith("FAILED "):
            return True
    return False


def _summary(output: str) -> str:
    """The last few lines of the output, for the reader."""
    lines = [line for line in output.splitlines() if line.strip()]
    return "\n              ".join(lines[-6:])


def _run(root: Path, test_id: str | None = None) -> tuple[int, str]:
    """Run pytest in the copy, and return the output."""
    command = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider"]
    if test_id is not None:
        command.append(test_id)
    result = subprocess.run(
        command,
        cwd=root,
        capture_output=True,
        text=True,
    )
    return result.returncode, result.stdout + result.stderr


def check_one(revert: Revert) -> tuple[bool, str]:
    """Whether one revert is guarded by a test that fails on it alone.

    The single test named on the revert is run on its own, not the
    whole suite. Running the whole suite proves the revert is caught
    *somewhere*, which is not the same thing: two reverts that both
    touch one number mask each other, and a revert that only trips an
    unrelated test is not guarded at all.
    """
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "project"
        shutil.copytree(PROJECT, root, ignore=shutil.ignore_patterns("__pycache__"))
        try:
            revert.apply(root)
        except AssertionError as exc:
            return False, str(exc)

        code, output = _run(root, revert.caught_by)
        if code == 0:
            return False, (
                f"the test that should catch it passed on the reverted code "
                f"({revert.caught_by})"
            )
        if not _noticed(output):
            return False, f"the suite broke rather than a test failing\n{_summary(output)}"
        return True, ""


def main() -> int:
    """Check every revert, and report."""
    print(f"checking {len(REVERTS)} reverts in {PROJECT.name}")
    print()

    unguarded: list[str] = []
    for revert in REVERTS:
        guarded, why = check_one(revert)
        if guarded:
            print(f"  guarded    {revert.name}")
        else:
            unguarded.append(f"{revert.name} -- {why}")
            print(f"  UNGUARDED  {revert.name}")
            print(f"              {why}")

    print()
    if unguarded:
        print(f"{len(unguarded)} of {len(REVERTS)} defects are NOT guarded by a test:")
        for item in unguarded:
            print(f"  - {item}")
        return 1

    print(
        f"every defect found while building this is guarded by a test "
        f"({len(REVERTS)} of {len(REVERTS)})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
