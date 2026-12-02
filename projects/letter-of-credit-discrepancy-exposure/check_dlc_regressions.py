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
        name="X1 -- a clean credit was charged for money that was never pulled forward",
        file="src/dlc/engine.py",
        old=(
            "    pay_now_days = policy.payment_days if discrepancies else 0\n"
        ),
        new=(
            "    pay_now_days = policy.payment_days\n"
        ),
        caught_by=(
            "tests/test_dlc_engine.py::TestTheCosts::"
            "test_a_clean_credit_costs_nothing_to_pay_now"
        ),
    ),
    Revert(
        name="X2 -- a clean credit was charged a waiver fee for nothing",
        file="src/dlc/engine.py",
        old=(
            "    if waived_count:\n"
            "        waiver_days = policy.waiver_delay_days * waived_count\n"
            "        waiver_fees = policy.waiver_fee * waived_count\n"
            "    else:\n"
            "        waiver_days = 0\n"
            "        waiver_fees = 0.0\n"
        ),
        new=(
            "    waiver_days = policy.waiver_delay_days * max(1, waived_count)\n"
            "    waiver_fees = policy.waiver_fee * max(1, waived_count)\n"
        ),
        caught_by=(
            "tests/test_dlc_engine.py::TestTheCosts::"
            "test_a_clean_credit_costs_nothing_to_waive"
        ),
    ),
    Revert(
        name="X3 -- the severity was cut on the cost of paying early",
        file="src/dlc/engine.py",
        old=(
            "        severity=_severity_for(credit.amount, policy),\n"
        ),
        new=(
            "        severity=_severity_for(pay_now_cost, policy),\n"
        ),
        caught_by=(
            "tests/test_dlc_engine.py::TestTheSeverity::"
            "test_the_severity_is_cut_on_the_amount_not_the_cost"
        ),
    ),
    Revert(
        name="X4 -- the two totals were about different books",
        file="src/dlc/engine.py",
        old=(
            "    return sum(assessment.exposure for assessment in _open_credits(assessments))\n"
        ),
        new=(
            "    return sum(assessment.exposure for assessment in assessments)\n"
        ),
        caught_by=(
            "tests/test_dlc_engine.py::TestTheTotals::"
            "test_the_two_totals_cover_the_same_credits"
        ),
    ),
    Revert(
        name="X5 -- a credit that cannot be presented was in the waiver total",
        file="src/dlc/engine.py",
        old=(
            "    return sum(assessment.waiver_cost for assessment in _open_credits(assessments))\n"
        ),
        new=(
            "    return sum(\n"
            "        assessment.waiver_cost\n"
            "        for assessment in assessments\n"
            "        if assessment.discrepancies\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_dlc_engine.py::TestTheTotals::"
            "test_a_credit_that_cannot_be_presented_is_in_neither_total"
        ),
    ),
    Revert(
        name="X6 -- the totals did not say how many credits they covered",
        file="src/dlc/report.py",
        old=(
            "    open_count = open_credit_count(assessments)\n"
        ),
        new=(
            "    open_count = 0\n"
        ),
        caught_by=(
            "tests/test_dlc_report.py::TestTheHeadline::"
            "test_the_totals_say_how_many_credits_they_cover"
        ),
    ),
    Revert(
        name="X7 -- the figure beside a credit was the cost of paying early",
        file="src/dlc/model.py",
        old=(
            "        return self.presentation.credit.amount\n"
        ),
        new=(
            "        if not self.presentable:\n"
            "            return self.presentation.credit.amount\n"
            "        return self.pay_now_cost\n"
        ),
        caught_by=(
            "tests/test_dlc_engine.py::TestTheAmountAtStake::"
            "test_it_is_the_face_value_of_the_credit"
        ),
    ),
    Revert(
        name="X8 -- a credit the bank will refuse showed a cost of paying now",
        file="src/dlc/report.py",
        old=(
            "        lines.append(\"    pay now          not available, "
            "the credit cannot be presented\")\n"
            "        lines.append(\"    get it waived    not available, "
            "there is nothing to waive\")\n"
        ),
        new=(
            "        lines.append(f\"    pay now          {_money(assessment.pay_now_cost)}\")\n"
            "        lines.append(f\"    get it waived    {_money(assessment.waiver_cost)}\")\n"
        ),
        caught_by=(
            "tests/test_dlc_report.py::TestTheCreditBlock::"
            "test_a_credit_that_cannot_be_presented_does_not_show_a_cost"
        ),
    ),
    Revert(
        name="X9 -- the document was named with the wrong article",
        file="src/dlc/model.py",
        old=(
            "        first_letter = self.name[0].lower()\n"
            "        if first_letter in \"aeiou\":\n"
            "            return \"an\"\n"
            "        return \"a\"\n"
        ),
        new=(
            "        return \"a\"\n"
        ),
        caught_by=(
            "tests/test_dlc_engine.py::TestTheDocumentNames::"
            "test_an_insurance_policy_gets_an_an"
        ),
    ),
    Revert(
        name="X10 -- the document was named with its machine name",
        file="src/dlc/model.py",
        old=(
            "        return _DOCUMENT_NAMES[self]\n"
        ),
        new=(
            "        return self.value.replace(\"_\", \" \")\n"
        ),
        caught_by=(
            "tests/test_dlc_engine.py::TestTheDocumentNames::"
            "test_every_document_has_a_name_of_its_own"
        ),
    ),
    Revert(
        name="X11 -- an expired credit was treated as if it could be waived",
        file="src/dlc/engine.py",
        old=(
            "            waivable=Waivable.NOT_WAIVABLE,\n"
            "            reason_text=(\n"
            "                f\"The credit expired on {credit.expiry.isoformat()} and the \"\n"
        ),
        new=(
            "            waivable=Waivable.WAIVABLE,\n"
            "            reason_text=(\n"
            "                f\"The credit expired on {credit.expiry.isoformat()} and the \"\n"
        ),
        caught_by=(
            "tests/test_dlc_engine.py::TestTheExpiredCredit::"
            "test_an_expired_credit_cannot_be_waived"
        ),
    ),
    Revert(
        name="X12 -- a late shipment outside the window was treated as waivable",
        file="src/dlc/engine.py",
        old=(
            "            waivable=Waivable.NOT_WAIVABLE,\n"
            "            reason_text=(\n"
            "                f\"The goods shipped on \"\n"
            "                f\"{presentation.shipped_on.isoformat()}, \"\n"
            "                f\"{days_late} days after the latest shipment date of \"\n"
            "                f\"{credit.latest_shipment.isoformat()}. A late shipment \"\n"
        ),
        new=(
            "            waivable=Waivable.WAIVABLE_WITHIN_LATE_WINDOW,\n"
            "            reason_text=(\n"
            "                f\"The goods shipped on \"\n"
            "                f\"{presentation.shipped_on.isoformat()}, \"\n"
            "                f\"{days_late} days after the latest shipment date of \"\n"
            "                f\"{credit.latest_shipment.isoformat()}. A late shipment \"\n"
        ),
        caught_by=(
            "tests/test_dlc_engine.py::TestTheLateShipment::"
            "test_a_shipment_outside_the_window_cannot_be_waived"
        ),
    ),
    Revert(
        name="X13 -- a missing document was also counted as a mismatch",
        file="src/dlc/engine.py",
        old=(
            "        if document is None:\n"
            "            # The document is missing, and that is its own discrepancy.\n"
            "            continue\n"
        ),
        new=(
            "        if document is None:\n"
            "            document = PresentedDocument(kind=kind)\n"
        ),
        caught_by=(
            "tests/test_dlc_engine.py::TestTheDiscrepancies::"
            "test_a_missing_document_is_not_also_a_mismatch"
        ),
    ),
    Revert(
        name="X14 -- a waiver that could not be asked for in time was asked for",
        file="src/dlc/engine.py",
        old=(
            "        if days_to_deadline < waiver_days:\n"
            "            presentable = False\n"
        ),
        new=(
            "        if days_to_deadline < 0:\n"
            "            presentable = False\n"
        ),
        caught_by=(
            "tests/test_dlc_engine.py::TestTheResolution::"
            "test_a_waiver_that_cannot_be_asked_for_in_time_is_not_asked_for"
        ),
    ),
    Revert(
        name="X15 -- the invoice was not checked against the expiry date",
        file="src/dlc/engine.py",
        old=(
            "    if document is None or document.dated_on is None:\n"
            "        return []\n"
            "    if document.dated_on <= credit.expiry:\n"
            "        return []\n"
        ),
        new=(
            "    if document is None or document.dated_on is None:\n"
            "        return []\n"
            "    return []\n"
        ),
        caught_by=(
            "tests/test_dlc_engine.py::TestTheDiscrepancies::"
            "test_an_invoice_dated_after_the_expiry_is_a_discrepancy"
        ),
    ),
    Revert(
        name="X16 -- the port on the bill of lading was not checked",
        file="src/dlc/engine.py",
        old=(
            "            if document.port != credit.required_port:\n"
        ),
        new=(
            "            if False:\n"
        ),
        caught_by=(
            "tests/test_dlc_engine.py::TestTheDiscrepancies::"
            "test_the_wrong_port_is_a_discrepancy"
        ),
    ),
    Revert(
        name="X17 -- the amount on the invoice was not checked",
        file="src/dlc/engine.py",
        old=(
            "        if document.amount != credit.amount:\n"
        ),
        new=(
            "        if False:\n"
        ),
        caught_by=(
            "tests/test_dlc_engine.py::TestTheDiscrepancies::"
            "test_the_wrong_amount_is_a_discrepancy"
        ),
    ),
    Revert(
        name="X18 -- the wording on the document was not checked",
        file="src/dlc/engine.py",
        old=(
            "        if document.wording != required:\n"
        ),
        new=(
            "        if False:\n"
        ),
        caught_by=(
            "tests/test_dlc_engine.py::TestTheDiscrepancies::"
            "test_the_wrong_wording_is_a_discrepancy"
        ),
    ),
    Revert(
        name="X19 -- the document the credit calls for was not required",
        file="src/dlc/engine.py",
        old=(
            "        if presentation.document_for(kind) is None:\n"
        ),
        new=(
            "        if False:\n"
        ),
        caught_by=(
            "tests/test_dlc_engine.py::TestTheDiscrepancies::"
            "test_a_missing_document_is_a_discrepancy"
        ),
    ),
    Revert(
        name="X20 -- a credit with nothing wrong with it was charged a discrepancy fee",
        file="src/dlc/engine.py",
        old=(
            "    discrepancy_fees = policy.discrepancy_fee * len(discrepancies)\n"
        ),
        new=(
            "    discrepancy_fees = policy.discrepancy_fee * max(1, len(discrepancies))\n"
        ),
        caught_by=(
            "tests/test_dlc_engine.py::TestTheCosts::"
            "test_a_clean_credit_costs_nothing_to_pay_now"
        ),
    ),
    Revert(
        name="X21 -- the clean credits were left out of the headline counts",
        file="src/dlc/report.py",
        old=(
            "    clean = sum(\n"
            "        1 for assessment in assessments "
            "if assessment.resolution is Resolution.PROCEED\n"
            "    )\n"
        ),
        new=(
            "    clean = 0\n"
        ),
        caught_by=(
            "tests/test_dlc_report.py::TestTheHeadline::test_it_counts_the_clean_credits"
        ),
    ),
    Revert(
        name="X22 -- the credits that cannot be presented were not counted",
        file="src/dlc/report.py",
        old=(
            "    dead = sum(\n"
            "        1 for assessment in assessments if not assessment.presentable\n"
            "    )\n"
        ),
        new=(
            "    dead = 0\n"
        ),
        caught_by=(
            "tests/test_dlc_report.py::TestTheHeadline::"
            "test_it_counts_the_credits_that_cannot_be_presented"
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
