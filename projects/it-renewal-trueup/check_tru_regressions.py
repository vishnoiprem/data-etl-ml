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
        name="X1 -- a seat held by a team was counted as a leaver seat",
        file="src/tru/engine.py",
        old=(
            "    for assignment in _live_assignments(assignments, license_id, as_at):\n"
            "        if assignment.is_team:\n"
            "            continue\n"
            "        person = book.person_for(assignment.holder)\n"
            "        if not _is_leaver(person):\n"
            "            continue\n"
            "        seats += assignment.seats\n"
            "        holders.append(assignment.holder)\n"
            "    return seats, holders\n"
        ),
        new=(
            "    for assignment in _live_assignments(assignments, license_id, as_at):\n"
            "        person = book.person_for(assignment.holder)\n"
            "        if not _is_leaver(person):\n"
            "            continue\n"
            "        seats += assignment.seats\n"
            "        holders.append(assignment.holder)\n"
            "    return seats, holders\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheLeaverSeats::"
            "test_a_team_seat_is_not_a_leaver_seat"
        ),
    ),
    Revert(
        name="X2 -- assignment and usage were treated as the same measure",
        file="src/tru/engine.py",
        old=(
            "    return license.licensed_seats - record.active_seats\n"
        ),
        new=(
            "    return license.licensed_seats\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheUnusedSeats::"
            "test_the_six_unused_seats_are_a_finding"
        ),
    ),
    Revert(
        name="X3 -- the ramp saved exactly as much as the cut",
        file="src/tru/engine.py",
        old=(
            "    return seats_given_up * license.unit_price * year / 2.0\n"
        ),
        new=(
            "    return seats_given_up * license.unit_price * year\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheRampAndTheCut::"
            "test_the_ramp_and_the_cut_are_on_the_same_seats"
        ),
    ),
    Revert(
        name="X4 -- a licence with no ramp was given a ramp figure anyway",
        file="src/tru/engine.py",
        old=(
            "    if contract is None or not contract.offers_ramp:\n"
            "        return None\n"
        ),
        new=(
            "    if contract is None:\n"
            "        return None\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheRampAndTheCut::"
            "test_there_is_no_ramp_figure_where_the_vendor_offers_no_ramp"
        ),
    ),
    Revert(
        name="X5 -- the notice deadline was counted back from the start of the term",
        file="src/tru/engine.py",
        old=(
            "    return license.term_end - timedelta(days=contract.renewal_notice_days)\n"
        ),
        new=(
            "    return license.term_start + timedelta(days=contract.renewal_notice_days)\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheNoticeDeadline::"
            "test_the_deadline_is_counted_back_from_the_end_of_the_term"
        ),
    ),
    Revert(
        name="X6 -- a deadline was invented where the contract had no notice period",
        file="src/tru/engine.py",
        old=(
            "    if contract is None or contract.renewal_notice_days is None:\n"
            "        return None\n"
            "    return license.term_end - timedelta(days=contract.renewal_notice_days)\n"
        ),
        new=(
            "    if contract is None:\n"
            "        return None\n"
            "    notice = contract.renewal_notice_days or 0\n"
            "    return license.term_end - timedelta(days=notice)\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheNoticeDeadline::"
            "test_there_is_no_deadline_where_the_contract_says_nothing"
        ),
    ),
    Revert(
        name="X7 -- a discount was counted where the contract offered none",
        file="src/tru/engine.py",
        old=(
            "    discount = contract.early_commitment_discount\n"
            "    if discount is None or discount <= 0.0:\n"
            "        return None\n"
        ),
        new=(
            "    discount = contract.early_commitment_discount or 0.0\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheCommitmentDiscount::"
            "test_there_is_no_discount_where_the_contract_offers_none"
        ),
    ),
    Revert(
        name="X8 -- a leaver's seat was subtracted from the cut twice",
        file="src/tru/engine.py",
        old=(
            "def _cut_seats(license: License, waste_seats: int) -> int:\n"
        ),
        new=(
            "def _cut_seats(license: License, waste_seats: int, leaver_seats: int = 0) -> int:\n"
        ),
        also=[
            (
                "    return max(0, license.licensed_seats - waste_seats)\n",
                "    return max(0, license.licensed_seats - waste_seats - leaver_seats)\n",
            ),
            (
                "    cut_seats = _cut_seats(license, waste_seats)\n",
                "    cut_seats = _cut_seats(license, waste_seats, leaver_seats)\n",
            ),
        ],
        caught_by=(
            "tests/test_tru_engine.py::TestTheLeaverSeats::"
            "test_a_leavers_seat_is_not_subtracted_twice_from_the_cut"
        ),
    ),
    Revert(
        name="X9 -- a licence nobody had measured was treated as one nobody uses",
        file="src/tru/engine.py",
        old=(
            "    if record is not None and record.active_seats == 0:\n"
        ),
        new=(
            "    if record is None or record.active_seats == 0:\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheUnusedSeats::"
            "test_a_licence_with_no_usage_record_is_not_a_licence_nobody_uses"
        ),
    ),
    Revert(
        name="X10 -- the saving was cut on every licence, not the ones up for renewal",
        file="src/tru/engine.py",
        old=(
            "    return sum(\n"
            "        assessment.amount_at_stake for assessment in _decision_licenses(assessments)\n"
            "    )\n"
        ),
        new=(
            "    return sum(assessment.amount_at_stake for assessment in assessments)\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheRenewalWindow::"
            "test_it_is_not_in_the_saving"
        ),
    ),
    Revert(
        name="X11 -- a licence that was not up for renewal was called a decision",
        file="src/tru/engine.py",
        old=(
            "    window_end = as_at + timedelta(days=policy.renewal_window_days)\n"
            "    return license.term_end <= window_end\n"
        ),
        new=(
            "    return True\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheRenewalWindow::"
            "test_a_licence_with_months_to_run_is_not_a_decision"
        ),
    ),
    Revert(
        name="X12 -- the severity was cut on the usage rate instead of the money",
        file="src/tru/engine.py",
        old=(
            "        severity=_severity_for(saving, policy),\n"
        ),
        new=(
            "        severity=_severity_for(\n"
            "            policy.underuse_ratio if findings else 0.0, policy\n"
            "        ),\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheSeverity::"
            "test_the_band_is_cut_on_the_money_not_the_rate"
        ),
    ),
    Revert(
        name="X13 -- a licence nobody uses was given no money",
        file="src/tru/engine.py",
        old=(
            "    if record.active_seats <= 0:\n"
            "        # Nobody uses it at all. The whole licence is waste.\n"
            "        return license.licensed_seats\n"
        ),
        new=(
            "    if record.active_seats <= 0:\n"
            "        # Nobody uses it at all. The whole licence is waste.\n"
            "        return 0\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheUnusedSeats::"
            "test_a_licence_with_no_seats_assigned_is_still_worth_money"
        ),
    ),
    Revert(
        name="X14 -- a released assignment was still counted as a held seat",
        file="src/tru/engine.py",
        old=(
            "        if assignment.released_on is not None and assignment.released_on <= as_at:\n"
            "            continue\n"
        ),
        new=(
            "        if assignment.released_on is not None and assignment.released_on < as_at:\n"
            "            continue\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheLeaverSeats::"
            "test_a_released_assignment_is_not_counted"
        ),
    ),
    Revert(
        name="X15 -- a duplicate was given a money figure",
        file="src/tru/engine.py",
        old=(
            "                    seats=0,\n"
            "                    amount=None,\n"
            "                )\n"
            "            )\n"
            "\n"
            "        assessments.append(\n"
        ),
        new=(
            "                    seats=0,\n"
            "                    amount=license.unit_price * license.licensed_seats,\n"
            "                )\n"
            "            )\n"
            "\n"
            "        assessments.append(\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheDuplicates::"
            "test_the_flag_carries_no_money"
        ),
    ),
    Revert(
        name="X16 -- the totals did not say how many licences they covered",
        file="src/tru/report.py",
        old=(
            "        f\"would save by acting on the {decisions} licences up for renewal\"\n"
        ),
        new=(
            "        f\"would save\"\n"
        ),
        caught_by=(
            "tests/test_tru_report.py::TestTheHeadline::"
            "test_the_totals_say_how_many_licences_they_cover"
        ),
    ),
    Revert(
        name="X17 -- the licence block printed a ramp figure where there was none",
        file="src/tru/report.py",
        old=(
            "        if assessment.saving_from_ramp is not None:\n"
            "            lines.append(\n"
            "                f\"    saving if ramped {_money(assessment.saving_from_ramp)}\"\n"
            "            )\n"
            "        else:\n"
            "            lines.append(\n"
            "                \"    saving if ramped not available, \"\n"
            "                \"the vendor does not offer a ramp\"\n"
            "            )\n"
        ),
        new=(
            "        lines.append(\n"
            "            f\"    saving if ramped \"\n"
            "            f\"{_money(assessment.saving_from_ramp or 0.0)}\"\n"
            "        )\n"
        ),
        caught_by=(
            "tests/test_tru_report.py::TestTheLicenceBlock::"
            "test_a_licence_with_no_ramp_says_there_is_no_ramp_figure"
        ),
    ),
    Revert(
        name="X18 -- the licence block printed a discount where there was none",
        file="src/tru/report.py",
        old=(
            "        if assessment.saving_from_discount is not None:\n"
            "            lines.append(\n"
            "                f\"    saving if committed early \"\n"
            "                f\"{_money(assessment.saving_from_discount)}\"\n"
            "            )\n"
            "        else:\n"
            "            lines.append(\n"
            "                \"    saving if committed early not available, \"\n"
            "                \"the contract offers no discount\"\n"
            "            )\n"
        ),
        new=(
            "        lines.append(\n"
            "            f\"    saving if committed early \"\n"
            "            f\"{_money(assessment.saving_from_discount or 0.0)}\"\n"
            "        )\n"
        ),
        caught_by=(
            "tests/test_tru_report.py::TestTheLicenceBlock::"
            "test_a_licence_with_no_discount_says_there_is_no_discount"
        ),
    ),
    Revert(
        name="X19 -- a licence with no notice period printed a made-up deadline",
        file="src/tru/report.py",
        old=(
            "    else:\n"
            "        lines.append(\"    decide by        no notice period on this contract\")\n"
        ),
        new=(
            "    else:\n"
            "        lines.append(\n"
            "            \"    decide by        \"\n"
            "            + (assessment.license.term_end.isoformat())\n"
            "        )\n"
        ),
        caught_by=(
            "tests/test_tru_report.py::TestTheLicenceBlock::"
            "test_a_licence_with_no_notice_period_says_so"
        ),
    ),
    Revert(
        name="X20 -- the headline did not say when the business had to decide",
        file="src/tru/report.py",
        old=(
            "    deadline_line = _deadline_line(assessments, policy)\n"
            "    if deadline_line:\n"
            "        lines.append(deadline_line)\n"
        ),
        new=(
            "    deadline_line = \"\"\n"
        ),
        caught_by=(
            "tests/test_tru_report.py::TestTheHeadline::"
            "test_it_says_when_the_business_has_to_decide"
        ),
    ),
    Revert(
        name="X21 -- the headline saving did not reconcile with the rows",
        file="src/tru/report.py",
        old=(
            "        f\"  {_money(total_saving(assessments))} is what the business \"\n"
        ),
        new=(
            "        f\"  {_money(total_saving(assessments) + 1.0)} is what the business \"\n"
        ),
        caught_by=(
            "tests/test_tru_report.py::TestTheHeadline::"
            "test_the_headline_saving_reconciles_with_the_rows"
        ),
    ),
    Revert(
        name="X22 -- a licence nobody uses was reported twice over",
        file="src/tru/engine.py",
        old=(
            "    if unused and record is not None and record.active_seats > 0:\n"
        ),
        new=(
            "    if unused and record is not None:\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheUnusedSeats::"
            "test_a_licence_nobody_uses_is_not_reported_twice_over"
        ),
    ),
    Revert(
        name="X23 -- the share of the licence in use was not the rule",
        file="src/tru/engine.py",
        old=(
            "    if record.active_seats / license.licensed_seats >= policy.underuse_ratio:\n"
            "        return leaver_seats\n"
        ),
        new=(
            "    if False:\n"
            "        return leaver_seats\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheUnusedSeats::"
            "test_a_licence_used_above_the_share_is_not_called_underused"
        ),
    ),
    Revert(
        name="X24 -- the money was counted on the assigned seats, not the licensed ones",
        file="src/tru/engine.py",
        old=(
            "    unused = max(0, waste - leaver_seats)\n"
        ),
        new=(
            "    unused = max(0, assigned_seats - record.active_seats)\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheUnusedSeats::"
            "test_the_money_is_counted_on_the_licensed_seats_not_the_assigned_ones"
        ),
    ),
    Revert(
        name="X25 -- a licence billed on what it uses was reported as wasting the seats it holds",
        file="src/tru/engine.py",
        old=(
            "    if _billed_on(license) is BillingBasis.USAGE:\n"
            "        # The vendor bills for what is used, so an unused seat is not\n"
            "        # billed for and cannot be saved.\n"
            "        return 0\n"
        ),
        new=(
            "    if False:\n"
            "        return 0\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheTrueUpBasis::"
            "test_a_true_up_licence_is_not_reported_as_having_waste"
        ),
    ),
    Revert(
        name="X26 -- a licence billed on what it uses was costed for every seat it held",
        file="src/tru/engine.py",
        old=(
            "    if _billed_on(license) is BillingBasis.USAGE:\n"
            "        return max(0, active_seats)\n"
            "    return license.licensed_seats\n"
        ),
        new=(
            "    return license.licensed_seats\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheTrueUpBasis::"
            "test_a_true_up_licence_costs_only_the_seats_it_used"
        ),
    ),
    Revert(
        name="X27 -- a licence billed on what it uses was told to be cut",
        file="src/tru/engine.py",
        old=(
            "    if license is not None and license.is_true_up:\n"
            "        # A licence billed on what it uses cannot be cut. There is no\n"
            "        # seat count to bring down and nothing to save by bringing one\n"
            "        # down, so the business is told to renew it and the untidy\n"
            "        # finding still says what to tidy up.\n"
            "        if FindingKind.PEAK_BILLED in kinds:\n"
            "            return Verdict.RENEGOTIATE\n"
            "        return Verdict.RENEW\n"
        ),
        new=(
            "    if False:\n"
            "        pass\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheTrueUpBasis::"
            "test_a_true_up_licence_is_not_told_to_be_cut"
        ),
    ),
    Revert(
        name=(
            "X28 -- the nobody-uses finding claimed the leavers' seats as "
            "well, so the same money was on the book twice"
        ),
        file="src/tru/engine.py",
        old=(
            "            unused_seats = max(0, license.licensed_seats - leaver_seats)\n"
        ),
        new=(
            "            unused_seats = license.licensed_seats\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheSeatsAreOnlyCountedOnce::"
            "test_the_findings_add_up_to_the_saving"
        ),
    ),
    Revert(
        name=(
            "X29 -- the unused-seats sentence counted the leavers' seats, "
            "so the two numbers in it did not add up to the seats it claimed"
        ),
        file="src/tru/engine.py",
        old=(
            "        assigned_unused = max(\n"
            "            0, assigned_seats - leaver_seats - record.active_seats\n"
            "        )\n"
        ),
        new=(
            "        assigned_unused = max(0, assigned_seats - record.active_seats)\n"
        ),
        caught_by=(
            "tests/test_tru_engine.py::TestTheSeatsAreOnlyCountedOnce::"
            "test_the_unused_seats_sentence_adds_up_to_the_seats_it_claims"
        ),
    ),
]


def _noticed(output: str) -> bool:
    """Whether a test actually failed.

    A suite that BREAKS is not a suite that NOTICED. A collection
    ERROR -- the package will not import, or the file will not parse --
    is the checker breaking, and it would count as guarded for every
    defect it touched. Only a FAILED test counts.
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
