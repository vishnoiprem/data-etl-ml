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
        name="X1 -- the payroll cutoff was applied to every leaver",
        file="src/sso/engine.py",
        old=(
            "    if not _was_in_finance(leaver, employee):\n"
            "        return None\n"
        ),
        new=(
            "    if False:\n"
            "        return None\n"
        ),
        caught_by=(
            "tests/test_sso_engine.py::TestTheStillOpenAccount::"
            "test_the_payroll_cutoff_does_not_apply_to_a_leaver_who_was_not_in_finance"
        ),
    ),
    Revert(
        name="X2 -- the contractor rule was applied to everybody",
        file="src/sso/engine.py",
        old=(
            "            if employee is not None and employee.is_contractor:\n"
        ),
        new=(
            "            if employee is not None:\n"
        ),
        caught_by=(
            "tests/test_sso_engine.py::TestTheContractor::"
            "test_a_permanent_employee_on_the_same_timeline_is_not_a_contract_case"
        ),
    ),
    Revert(
        name="X3 -- an event on the last working day counted as an incident",
        file="src/sso/engine.py",
        old=(
            "        if event.account_id == account.account_id and event.date > last_working_day\n"
        ),
        new=(
            "        if event.account_id == account.account_id and event.date >= last_working_day\n"
        ),
        caught_by=(
            "tests/test_sso_engine.py::TestTheAccessEvents::"
            "test_an_event_on_the_last_working_day_is_not_an_incident"
        ),
    ),
    Revert(
        name="X4 -- the shared account was not a row of its own",
        file="src/sso/engine.py",
        old=(
            "    return leaver_rows + assess_shared_accounts(book)\n"
        ),
        new=(
            "    return leaver_rows\n"
        ),
        caught_by=(
            "tests/test_sso_engine.py::TestTheSharedAccount::"
            "test_a_live_shared_account_with_no_owner_is_its_own_row"
        ),
    ),
    Revert(
        name="X5 -- an incident was also charged as an open exposure",
        file="src/sso/engine.py",
        old=(
            "        and finding.account_id not in used_account_ids\n"
        ),
        new=(
            "        and True\n"
        ),
        caught_by=(
            "tests/test_sso_engine.py::TestTheAccessEvents::"
            "test_an_incident_is_not_also_charged_as_an_open_exposure"
        ),
    ),
    Revert(
        name="X6 -- the severity was cut on the number of accounts",
        file="src/sso/engine.py",
        old=(
            "        severity=_severity_for(\n"
            "            exposure_cost + incident_cost + personal_route_cost, policy\n"
            "        ),\n"
        ),
        new=(
            "        severity=_severity_for(\n"
            "            float(len(findings)), policy\n"
            "        ),\n"
        ),
        caught_by=(
            "tests/test_sso_engine.py::TestTheSeverity::"
            "test_the_severity_is_cut_on_the_money_not_the_number_of_accounts"
        ),
    ),
    Revert(
        name="X7 -- a personal reset route was charged the open-account money",
        file="src/sso/engine.py",
        old=(
            "        account_id=account.account_id,\n"
            "        cost=policy.personal_route_cost,\n"
        ),
        new=(
            "        account_id=account.account_id,\n"
            "        cost=policy.privileged_exposure_cost,\n"
        ),
        caught_by=(
            "tests/test_sso_engine.py::TestThePersonalEmail::"
            "test_the_personal_route_costs_less_than_an_open_account"
        ),
    ),
    Revert(
        name="X8 -- a late revocation was measured from the wrong day",
        file="src/sso/engine.py",
        old=(
            "            late_by = _days_between(due, closed_on)\n"
        ),
        new=(
            "            late_by = _days_between(leaver.last_working_day, closed_on)\n"
        ),
        caught_by=(
            "tests/test_sso_engine.py::TestTheLateRevocation::"
            "test_the_days_late_are_measured_from_the_deadline"
        ),
    ),
    Revert(
        name="X9 -- a contractor's account that did not lapse carried no money",
        file="src/sso/engine.py",
        old=(
            "        in (FindingKind.STILL_OPEN, FindingKind.PAYROLL_CUTOFF_BREACH,\n"
            "            FindingKind.CONTRACT_NOT_LAPSED)\n"
        ),
        new=(
            "        in (FindingKind.STILL_OPEN, FindingKind.PAYROLL_CUTOFF_BREACH)\n"
        ),
        caught_by=(
            "tests/test_sso_engine.py::TestTheContractor::"
            "test_a_contractors_open_account_carries_money"
        ),
    ),
    Revert(
        name="X10 -- a closed account that was used was not an incident",
        file="src/sso/engine.py",
        old=(
            "        if _events_after(book.events, account, leaver.last_working_day)\n"
        ),
        new=(
            "        if account.revoked_on is None\n"
            "        and _events_after(book.events, account, leaver.last_working_day)\n"
        ),
        caught_by=(
            "tests/test_sso_engine.py::TestTheAccessEvents::"
            "test_a_late_revocation_that_was_used_is_an_incident_too"
        ),
    ),
    Revert(
        name="X11 -- the headline total did not say how many rows it covered",
        file="src/sso/report.py",
        old=(
            "    flagged = flagged_row_count(assessments)\n"
        ),
        new=(
            "    flagged = 0\n"
        ),
        caught_by=(
            "tests/test_sso_report.py::TestTheHeadline::"
            "test_the_totals_say_how_many_rows_they_cover"
        ),
    ),
    Revert(
        name="X12 -- the headline total was not the sum of the rows",
        file="src/sso/report.py",
        old=(
            "        f\"  {_money(total_cost(assessments))} is what the whole book costs\"\n"
        ),
        new=(
            "        f\"  {_money(total_exposure(assessments))} is what the whole book costs\"\n"
        ),
        caught_by=(
            "tests/test_sso_report.py::TestTheHeadline::"
            "test_the_headline_total_is_the_sum_of_the_rows"
        ),
    ),
    Revert(
        name="X13 -- the incident money was put into the exposure total",
        file="src/sso/engine.py",
        old=(
            "    return sum(assessment.exposure_cost for assessment in assessments)\n"
        ),
        new=(
            "    return sum(\n"
            "        assessment.exposure_cost + assessment.incident_cost\n"
            "        for assessment in assessments\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_sso_report.py::TestTheHeadline::"
            "test_it_does_not_put_the_incident_money_in_the_exposure_total"
        ),
    ),
    Revert(
        name="X14 -- the verdict let a personal route outrank an open account",
        file="src/sso/engine.py",
        old=(
            "    kinds = {finding.kind for finding in findings}\n"
            "    if FindingKind.STILL_OPEN in kinds:\n"
            "        return Verdict.DISABLE_ACCOUNT\n"
        ),
        new=(
            "    kinds = {finding.kind for finding in findings}\n"
            "    if FindingKind.PERSONAL_EMAIL_ON_FILE in kinds:\n"
            "        return Verdict.CLEAR_PERSONAL_ROUTE\n"
            "    if FindingKind.STILL_OPEN in kinds:\n"
            "        return Verdict.DISABLE_ACCOUNT\n"
        ),
        caught_by=(
            "tests/test_sso_engine.py::TestTheVerdict::"
            "test_an_open_account_outranks_a_personal_route_on_the_same_row"
        ),
    ),
    Revert(
        name="X15 -- a leaver still inside the grace period was an exception",
        file="src/sso/engine.py",
        old=(
            "            if today > due:\n"
        ),
        new=(
            "            if today >= due:\n"
        ),
        caught_by=(
            "tests/test_sso_engine.py::TestTheStillOpenAccount::"
            "test_a_leaver_who_is_still_in_their_grace_period_is_not_an_exception"
        ),
    ),
    Revert(
        name="X16 -- the report did not mark the incident on the attention line",
        file="src/sso/report.py",
        old=(
            "        if assessment.had_incident and \"incident\" not in kinds:\n"
            "            kinds = \", \".join(filter(None, (kinds, \"incident\")))\n"
        ),
        new=(
            "        if False:\n"
            "            kinds = \", \".join(filter(None, (kinds, \"incident\")))\n"
        ),
        caught_by=(
            "tests/test_sso_report.py::TestTheAttentionList::"
            "test_it_marks_an_incident_on_the_line"
        ),
    ),
    Revert(
        name="X17 -- a leaver the HR list called privileged was priced as standard",
        file="src/sso/engine.py",
        old=(
            "    if leaver_was_privileged:\n"
            "        return policy.privileged_exposure_cost\n"
        ),
        new=(
            "    if False:\n"
            "        return policy.privileged_exposure_cost\n"
        ),
        caught_by=(
            "tests/test_sso_engine.py::TestTheStillOpenAccount::"
            "test_a_leaver_the_hr_record_calls_privileged_is_priced_as_privileged"
        ),
    ),
    Revert(
        name="X18 -- the employee record could not put a leaver in the payroll case",
        file="src/sso/engine.py",
        old=(
            "    if employee is not None and employee.system_role is SystemRole.FINANCE:\n"
            "        return True\n"
        ),
        new=(
            "    if False:\n"
            "        return True\n"
        ),
        caught_by=(
            "tests/test_sso_engine.py::TestTheStillOpenAccount::"
            "test_the_employee_record_alone_can_put_a_leaver_in_the_payroll_case"
        ),
    ),
    Revert(
        name="X19 -- the reason called a privileged account a standard one",
        file="src/sso/engine.py",
        old=(
            "            f\"It is a {_privilege(account, leaver.was_privileged)} account, \"\n"
        ),
        new=(
            "            f\"It is a {_privilege(account)} account, \"\n"
        ),
        caught_by=(
            "tests/test_sso_engine.py::TestTheStillOpenAccount::"
            "test_the_reason_says_the_account_is_privileged_when_it_is_priced_as_one"
        ),
    ),
    Revert(
        name=(
            "X20 -- the payroll cutoff was only checked on an account that "
            "was still open, so a finance leaver's account that was closed "
            "late was reported as an ordinary late revocation"
        ),
        file="src/sso/engine.py",
        old=(
            "        if cutoff is not None and closed_on > cutoff:\n"
            "            days_late = _days_between(cutoff, closed_on)\n"
            "            findings.append(\n"
            "                _payroll_finding(leaver, account, employee, policy, days_late)\n"
            "            )\n"
            "        else:\n"
            "            late_by = _days_between(due, closed_on)\n"
            "            if late_by > 0:\n"
            "                findings.append(\n"
            "                    _late_revocation_finding(leaver, account, employee, policy, late_by)\n"
            "                )\n"
        ),
        new=(
            "        late_by = _days_between(due, closed_on)\n"
            "        if late_by > 0:\n"
            "            findings.append(\n"
            "                _late_revocation_finding(leaver, account, employee, policy, late_by)\n"
            "            )\n"
        ),
        caught_by=(
            "tests/test_sso_engine.py::TestThePayrollCutoffOnAClosedAccount::"
            "test_an_account_closed_after_the_payroll_cutoff_is_a_payroll_breach"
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
