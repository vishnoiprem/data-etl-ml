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
        name=(
            "X1 -- the escalations were counted from the start of the term "
            "instead of from the end of the rent-free period"
        ),
        file="src/lse/engine.py",
        old=(
            "    first_review = _add_months(\n"
            "        _rent_free_end(lease), lease.review_frequency_months\n"
            "    )\n"
        ),
        new=(
            "    first_review = _add_months(\n"
            "        lease.start_date, lease.review_frequency_months\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_lse_engine.py::TestTheRentFreePeriod::"
            "test_the_rent_is_not_escalated_during_the_free_period"
        ),
    ),
    Revert(
        name=(
            "X2 -- the second escalation was counted by years elapsed since "
            "the start of the term rather than by review periods since the "
            "first review"
        ),
        file="src/lse/engine.py",
        old=(
            "    elapsed = lease_month - first_review_month\n"
            "    return elapsed // lease.review_frequency_months + 1\n"
        ),
        new=(
            "    elapsed = lease_month - 1\n"
            "    return elapsed // lease.review_frequency_months + 1\n"
        ),
        caught_by=(
            "tests/test_lse_engine.py::TestTheRentFreePeriod::"
            "test_the_second_escalation_does_not_come_a_year_early"
        ),
    ),
    Revert(
        name=(
            "X3 -- the fixed figure on a greater-of lease was compared with "
            "a monthly rent instead of an annual one"
        ),
        file="src/lse/engine.py",
        old=(
            "    indexed = base * multiplier\n"
            "    floor = lease.greater_of_floor\n"
        ),
        new=(
            "    indexed = base * multiplier\n"
            "    floor = lease.greater_of_floor * escalations\n"
        ),
        caught_by=(
            "tests/test_lse_engine.py::TestTheGreaterOf::"
            "test_the_floor_is_not_compared_with_a_monthly_rent"
        ),
    ),
    Revert(
        name=(
            "X4 -- the index period the lease names was ignored and the "
            "reading on the review date was always used"
        ),
        file="src/lse/engine.py",
        old=(
            "    current = _cpi_for(\n"
            "        readings, review_dates[escalations - 1], lease.index_period\n"
            "    )\n"
        ),
        new=(
            "    current = _cpi_for(\n"
            "        readings, review_dates[escalations - 1], IndexPeriod.REVIEW_DATE\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_lse_engine.py::TestTheIndex::"
            "test_the_average_of_the_prior_year_is_used_when_the_lease_asks_for_it"
        ),
    ),
    Revert(
        name=(
            "X5 -- a reading published after the review date was used for a "
            "lease that asks for the latest available one"
        ),
        file="src/lse/engine.py",
        old=(
            "    if period is IndexPeriod.LATEST_AVAILABLE:\n"
            "        chosen = None\n"
            "        for reading in ordered:\n"
            "            if reading.reading_date <= review_date:\n"
            "                chosen = reading\n"
            "            else:\n"
            "                break\n"
        ),
        new=(
            "    if period is IndexPeriod.LATEST_AVAILABLE:\n"
            "        chosen = None\n"
            "        for reading in ordered:\n"
            "            chosen = reading\n"
        ),
        caught_by=(
            "tests/test_lse_engine.py::TestTheIndex::"
            "test_the_reading_on_the_review_date_is_not_used_for_a_latest_available_lease"
        ),
    ),
    Revert(
        name=(
            "X6 -- the base index reading was taken at the end of the "
            "rent-free period instead of the start of the term"
        ),
        file="src/lse/engine.py",
        old=(
            "    base_reading = _cpi_for(\n"
            "        readings, lease.start_date, IndexPeriod.LATEST_AVAILABLE\n"
            "    )\n"
        ),
        new=(
            "    base_reading = _cpi_for(\n"
            "        readings, _rent_free_end(lease), IndexPeriod.LATEST_AVAILABLE\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_lse_engine.py::TestTheIndex::"
            "test_the_base_reading_is_taken_at_the_start_of_the_term"
        ),
    ),
    Revert(
        name=(
            "X7 -- a review that nothing had been billed on was reported "
            "as a fault in the schedule"
        ),
        file="src/lse/engine.py",
        old=(
            "                if not any(first <= month <= last for month in governed):\n"
            "                    continue\n"
        ),
        new=(
            "                if False:\n"
            "                    continue\n"
        ),
        caught_by=(
            "tests/test_lse_engine.py::TestTheIndex::"
            "test_a_reading_for_a_review_that_nothing_has_been_paid_on_is_not_a_fault"
        ),
    ),
    Revert(
        name=(
            "X8 -- an ended lease carried an over-charge that could not be "
            "claimed back"
        ),
        file="src/lse/engine.py",
        old=(
            "    for lease_month in sorted(base_invoiced):\n"
            "        if lease_month > term_months:\n"
            "            continue\n"
            "        if ended:\n"
            "            continue\n"
        ),
        new=(
            "    for lease_month in sorted(base_invoiced):\n"
            "        if lease_month > term_months:\n"
            "            continue\n"
        ),
        caught_by=(
            "tests/test_lse_engine.py::TestTheEndedLease::"
            "test_an_escalation_after_the_end_date_is_not_exposure"
        ),
    ),
    Revert(
        name=(
            "X9 -- an ended lease carried a shortfall that could not be "
            "asked for at a review"
        ),
        file="src/lse/engine.py",
        old=(
            "    for lease_month in sorted(service_invoiced):\n"
            "        if ended:\n"
            "            continue\n"
        ),
        new=(
            "    for lease_month in sorted(service_invoiced):\n"
    ),
        caught_by=(
            "tests/test_lse_engine.py::TestTheEndedLease::"
            "test_an_ended_lease_carries_no_money"
        ),
    ),
    Revert(
        name=(
            "X10 -- a month of the term beyond the end date was compared "
            "against the rent"
        ),
        file="src/lse/engine.py",
        old=(
            "    for lease_month in sorted(base_invoiced):\n"
            "        if lease_month > term_months:\n"
            "            continue\n"
        ),
        new=(
            "    for lease_month in sorted(base_invoiced):\n"
            "        if False:\n"
            "            continue\n"
        ),
        caught_by=(
            "tests/test_lse_engine.py::TestTheEndedLease::"
            "test_a_month_beyond_the_end_date_of_a_live_lease_is_not_compared"
        ),
    ),
    Revert(
        name=(
            "X11 -- the service charge was checked against the escalated "
            "base rent instead of the fixed sum in the lease"
        ),
        file="src/lse/engine.py",
        old=(
            "        expected = _monthly(lease.service_charge)\n"
        ),
        new=(
            "        expected = _monthly(lease.service_charge)\n"
            "        if lease_month >= 13:\n"
            "            expected *= (1.0 + lease.escalation_percent)\n"
        ),
        caught_by=(
            "tests/test_lse_engine.py::TestTheServiceCharge::"
            "test_the_service_charge_is_not_checked_against_the_escalated_rent"
        ),
    ),
    Revert(
        name=(
            "X12 -- the lower figure on a greater-of lease was never shown, "
            "so the tenant had nothing to argue for"
        ),
        file="src/lse/engine.py",
        old=(
            "                alternative_amount=_monthly(floor),\n"
        ),
        new=(
            "                alternative_amount=None,\n"
        ),
        caught_by=(
            "tests/test_lse_engine.py::TestTheGreaterOf::"
            "test_the_lower_figure_is_reported_so_that_it_can_be_argued"
        ),
    ),
    Revert(
        name=(
            "X13 -- a sub-lease's over-charge was said to be claimable back"
        ),
        file="src/lse/engine.py",
        old=(
            "        if lease.is_sublease and not policy.sublease_claimable:\n"
            "            return Verdict.DISPUTE_THE_HEAD_TENANT\n"
        ),
        new=(
            "        if False:\n"
            "            return Verdict.DISPUTE_THE_HEAD_TENANT\n"
        ),
        caught_by=(
            "tests/test_lse_engine.py::TestTheVerdict::"
            "test_a_sublease_over_charge_goes_to_the_head_tenant"
        ),
    ),
    Revert(
        name=(
            "X14 -- the totals did not say how many leases they covered"
        ),
        file="src/lse/report.py",
        old=(
            "        f\"{_plural(overcharged_count(assessments), 'lease')} where it \"\n"
        ),
        new=(
            "        f\"{_plural(0, 'lease')} where it \"\n"
        ),
        caught_by=(
            "tests/test_lse_report.py::TestTheHeadline::"
            "test_it_says_how_many_leases_each_total_covers"
        ),
    ),
    Revert(
        name=(
            "X15 -- the two money totals were printed as one net figure"
        ),
        file="src/lse/report.py",
        old=(
            "    lines.append(\n"
            "        f\"  {_money(total_overcharged(assessments))} is what the landlords \"\n"
        ),
        new=(
            "    lines.append(\n"
            "        f\"  {_money(total_overcharged(assessments) - total_undercharged(assessments))} \"\n"
            "        f\"is what the landlords \"\n"
        ),
        caught_by=(
            "tests/test_lse_report.py::TestTheHeadline::"
            "test_the_over_charge_total_is_the_sum_of_the_over_charges"
        ),
    ),
    Revert(
        name=(
            "X16 -- the report said '1 leases' instead of '1 lease'"
        ),
        file="src/lse/report.py",
        old=(
            "def _plural(count: int, word: str) -> str:\n"
            "    \"\"\"A count and a word, with the word made plural where it should be.\"\"\"\n"
            "    if count == 1:\n"
            "        return f\"{count} {word}\"\n"
            "    return f\"{count} {word}s\"\n"
        ),
        new=(
            "def _plural(count: int, word: str) -> str:\n"
            "    \"\"\"A count and a word, with the word made plural where it should be.\"\"\"\n"
            "    return f\"{count} {word}s\"\n"
        ),
        caught_by=(
            "tests/test_lse_report.py::TestTheHeadline::"
            "test_it_says_how_many_leases_each_total_covers"
        ),
    ),
    Revert(
        name=(
            "X17 -- a lease with a difference over many months did not say "
            "how many months it covered"
        ),
        file="src/lse/report.py",
        old=(
            "                lines.append(\n"
            "                    f\"    months             {finding.months_affected}\"\n"
            "                )\n"
        ),
        new=(
            "                lines.append(\n"
            "                    f\"    months             1\"\n"
            "                )\n"
        ),
        caught_by=(
            "tests/test_lse_report.py::TestWhatToDo::"
            "test_the_lease_block_says_how_many_months_the_difference_covers"
        ),
    ),
    Revert(
        name=(
            "X18 -- a review that had not arrived yet was treated as if it "
            "had been missed"
        ),
        file="src/lse/engine.py",
        old=(
            "    return bool(_review_dates(lease)) and as_at >= _review_dates(lease)[0]\n"
        ),
        new=(
            "    return bool(_review_dates(lease))\n"
        ),
        caught_by=(
            "tests/test_lse_engine.py::TestTheReviewDate::"
            "test_a_review_that_has_not_arrived_is_not_overdue"
        ),
    ),
    Revert(
        name=(
            "X19 -- a difference inside the tolerance was reported as an "
            "error"
        ),
        file="src/lse/engine.py",
        old=(
            "        invoiced = base_invoiced[lease_month]\n"
            "        expected = _monthly(due)\n"
            "\n"
            "        difference = invoiced - expected\n"
            "        if abs(difference) <= policy.tolerance:\n"
            "            continue\n"
        ),
        new=(
            "        invoiced = base_invoiced[lease_month]\n"
            "        expected = _monthly(due)\n"
            "\n"
            "        difference = invoiced - expected\n"
            "        if False:\n"
            "            continue\n"
        ),
        caught_by=(
            "tests/test_lse_engine.py::TestTheTolerance::"
            "test_a_difference_inside_the_tolerance_is_not_an_error"
        ),
    ),
    Revert(
        name=(
            "X20 -- the severity was cut on the escalation rate rather than "
            "on the money at stake"
        ),
        file="src/lse/engine.py",
        old=(
            "        severity=_severity_for(amount_at_stake, policy),\n"
        ),
        new=(
            "        severity=_severity_for(lease.escalation_percent, policy),\n"
        ),
        caught_by=(
            "tests/test_lse_engine.py::TestTheSeverity::"
            "test_the_severity_is_cut_on_the_money_not_the_rate"
        ),
    ),
    Revert(
        name=(
            "X21 -- the over-charge and the shortfall were netted off into "
            "one figure in the lease's own block"
        ),
        file="src/lse/report.py",
        old=(
            "    lines.append(f\"    over-charged    {_money(assessment.overcharged)}\")\n"
            "    lines.append(f\"    shortfall       {_money(assessment.undercharged)}\")\n"
        ),
        new=(
            "    lines.append(f\"    over-charged    {_money(assessment.overcharged)}\")\n"
            "    lines.append(\n"
            "        f\"    shortfall       \"\n"
            "        f\"{_money(assessment.overcharged - assessment.undercharged)}\"\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_lse_report.py::TestTheLeaseBlock::"
            "test_the_block_gives_a_figure_for_each_direction"
        ),
    ),
    Revert(
        name=(
            "X22 -- the last month of every lease was dropped from the "
            "term, because the months that had elapsed were counted "
            "rather than the months in the term"
        ),
        file="src/lse/engine.py",
        old=(
            "    return _months_between(lease.start_date, lease.end_date) + 1\n"
        ),
        new=(
            "    return _months_between(lease.start_date, lease.end_date)\n"
        ),
        caught_by=(
            "tests/test_lse_engine.py::TestTheEndedLease::"
            "test_the_last_month_of_the_term_is_still_a_month_of_rent"
        ),
    ),
    Revert(
        name=(
            "X23 -- a month with an invoice but no base rent on it was read "
            "as a base rent of zero, so the tenant was told it owed rent it "
            "had never been invoiced for"
        ),
        file="src/lse/engine.py",
        old=(
            "    for lease_month in sorted(base_invoiced):\n"
            "        if lease_month > term_months:\n"
            "            continue\n"
            "        if ended:\n"
            "            continue\n"
            "\n"
            "        due, alternative, note = _base_rent_for(\n"
            "            lease, readings, lease_month\n"
            "        )\n"
            "        invoiced = base_invoiced[lease_month]\n"
        ),
        new=(
            "    for lease_month in _periods_of(lease, invoices):\n"
            "        if lease_month > term_months:\n"
            "            continue\n"
            "        if ended:\n"
            "            continue\n"
            "\n"
            "        due, alternative, note = _base_rent_for(\n"
            "            lease, readings, lease_month\n"
            "        )\n"
            "        # the wrong reading: a month with no base rent invoice\n"
            "        # on it is a month of zero rent\n"
            "        invoiced = base_invoiced.get(lease_month, 0.0)\n"
        ),
        caught_by=(
            "tests/test_lse_engine.py::TestTheMonthTheLandlordHasNotBilled::"
            "test_a_month_with_only_a_service_charge_is_not_an_under_charge"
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
