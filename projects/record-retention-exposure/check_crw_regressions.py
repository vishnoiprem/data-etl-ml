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
        name="X1 -- a record the business said was missing was ignored",
        file="src/crw/engine.py",
        old=(
            "    gone = set(entry.missing) | (needed - set(entry.held))\n"
            "    return gone\n"
        ),
        new=(
            "    gone = set(entry.missing) | (needed - set(entry.held))\n"
            "    return {kind for kind in gone if kind in needed}\n"
        ),
        caught_by=(
            "tests/test_crw_engine.py::TestTheMissingRecords::"
            "test_a_record_the_business_declared_missing_counts_even_if_not_needed"
        ),
    ),
    Revert(
        name="X2 -- an expired entry was still reported as money at risk",
        file="src/crw/engine.py",
        old=(
            "        if expired:\n"
            "            # The authority cannot ask, so there is nothing at risk and\n"
            "            # nothing to spend putting right.\n"
            "            exposure = 0.0\n"
            "            reconstruction = 0.0\n"
        ),
        new=(
            ""
        ),
        caught_by=(
            "tests/test_crw_engine.py::TestTheExposure::"
            "test_an_expired_entry_carries_no_exposure"
        ),
    ),
    Revert(
        name="X3 -- an expired entry still cost money to put right",
        file="src/crw/engine.py",
        old=(
            "        if expired:\n"
            "            # The authority cannot ask, so there is nothing at risk and\n"
            "            # nothing to spend putting right.\n"
            "            exposure = 0.0\n"
            "            reconstruction = 0.0\n"
        ),
        new=(
            "        if expired:\n"
            "            exposure = 0.0\n"
        ),
        caught_by=(
            "tests/test_crw_engine.py::TestTheExposure::"
            "test_an_expired_entry_costs_nothing_to_put_right"
        ),
    ),
    Revert(
        name="X4 -- the severity followed the duty instead of the money at risk",
        file="src/crw/engine.py",
        old=(
            "    if exposure >= policy.critical_value:\n"
            "        return Severity.CRITICAL\n"
            "    if exposure >= policy.high_value:\n"
            "        return Severity.HIGH\n"
            "    if exposure >= policy.medium_value:\n"
            "        return Severity.MEDIUM\n"
            "    return Severity.LOW\n"
        ),
        new=(
            "    if duty_paid >= policy.critical_value:\n"
            "        return Severity.CRITICAL\n"
            "    if duty_paid >= policy.high_value:\n"
            "        return Severity.HIGH\n"
            "    if duty_paid >= policy.medium_value:\n"
            "        return Severity.MEDIUM\n"
            "    return Severity.LOW\n"
        ),
        caught_by=(
            "tests/test_crw_engine.py::TestTheSeverity::"
            "test_the_severity_follows_the_money_at_stake"
        ),
        also=[
            (
                "def _severity_for(risks: list[Risk], exposure: float, policy: Policy)",
                "def _severity_for(risks: list[Risk], duty_paid: float, policy: Policy)",
            ),
            (
                "        severity = _severity_for(risks, exposure, book.policy)",
                "        severity = _severity_for(risks, entry.duty_paid, book.policy)",
            ),
        ],
    ),
    Revert(
        name="X5 -- an entry with nothing at risk was rated as though it had some",
        file="src/crw/engine.py",
        old=(
            "    if exposure <= 0.0:\n"
            "        return Severity.LOW\n"
            "\n"
        ),
        new=(
            ""
        ),
        caught_by=(
            "tests/test_crw_report.py::TestThePageDoesNotContradictItself::"
            "test_an_entry_with_nothing_at_risk_is_not_ranked_as_critical"
        ),
        also=[
            (
                "        severity = _severity_for(risks, exposure, book.policy)",
                "        severity = _severity_for(risks, entry.duty_paid, book.policy)",
            ),
        ],
    ),
    Revert(
        name="X6 -- a missing ruling was offered as something to reconstruct",
        file="src/crw/engine.py",
        old=(
            "            rebuildable = sorted(\n"
            "                kind.value for kind in missing if kind is not DocumentKind.RULING\n"
            "            )\n"
        ),
        new=(
            "            rebuildable = sorted(kind.value for kind in missing)\n"
        ),
        caught_by=(
            "tests/test_crw_engine.py::TestTheRuling::"
            "test_a_lost_ruling_cannot_be_reconstructed"
        ),
    ),
    Revert(
        name="X7 -- a ruling the entry relied on was not needed on file",
        file="src/crw/model.py",
        old=(
            "        if self.relied_on_ruling:\n"
            "            needed.add(DocumentKind.RULING)\n"
        ),
        new=(
            ""
        ),
        caught_by=(
            "tests/test_crw_engine.py::TestTheRuling::"
            "test_a_ruling_the_business_relied_on_is_needed"
        ),
    ),
    Revert(
        name="X8 -- a lost ruling was not reported",
        file="src/crw/engine.py",
        old=(
            "        if (\n"
            "            entry.relied_on_ruling\n"
            "            and DocumentKind.RULING not in entry.held\n"
            "            and not expired\n"
            "        ):\n"
        ),
        new=(
            "        if False:\n"
        ),
        caught_by=(
            "tests/test_crw_engine.py::TestTheRuling::test_a_lost_ruling_is_a_risk"
        ),
    ),
    Revert(
        name="X9 -- an expired entry still carried a lost ruling risk",
        file="src/crw/engine.py",
        old=(
            "            and DocumentKind.RULING not in entry.held\n"
            "            and not expired\n"
        ),
        new=(
            "            and DocumentKind.RULING not in entry.held\n"
        ),
        caught_by=(
            "tests/test_crw_report.py::TestTheRisks::"
            "test_an_expired_entry_does_not_carry_a_lost_ruling_risk"
        ),
    ),
    Revert(
        name="X10 -- an expired entry still carried a missing record risk",
        file="src/crw/engine.py",
        old=(
            "        if missing and not expired:\n"
        ),
        new=(
            "        if missing:\n"
        ),
        caught_by=(
            "tests/test_crw_report.py::TestTheRisks::"
            "test_an_expired_entry_does_not_carry_a_missing_record_risk"
        ),
    ),
    Revert(
        name="X11 -- the chance of the authority asking was not applied",
        file="src/crw/engine.py",
        old=(
            "    exposure = penalty * policy.challenge_rate\n"
        ),
        new=(
            "    exposure = penalty\n"
        ),
        caught_by=(
            "tests/test_crw_engine.py::TestTheExposure::"
            "test_the_chance_of_being_asked_is_the_businesss_to_set"
        ),
    ),
    Revert(
        name="X12 -- the retention window was not the business's to set",
        file="src/crw/engine.py",
        old=(
            "        days_remaining = book.policy.retention_days - age_days\n"
        ),
        new=(
            "        days_remaining = 1825 - age_days\n"
        ),
        caught_by=(
            "tests/test_crw_engine.py::TestTheExpiry::"
            "test_the_retention_window_is_the_businesss_to_set"
        ),
    ),
    Revert(
        name="X13 -- the hardest missing record did not set the penalty",
        file="src/crw/engine.py",
        old=(
            "    worst = max(REPLACEMENT_EFFORT[kind] for kind in missing)\n"
        ),
        new=(
            "    worst = min(REPLACEMENT_EFFORT[kind] for kind in missing)\n"
        ),
        caught_by=(
            "tests/test_crw_engine.py::TestTheExposure::"
            "test_the_hardest_missing_record_sets_the_penalty"
        ),
    ),
    Revert(
        name="X14 -- an entry that was never closed was not flagged",
        file="src/crw/engine.py",
        old=(
            "        if not entry.closed:\n"
        ),
        new=(
            "        if False:\n"
        ),
        caught_by=(
            "tests/test_crw_engine.py::TestTheOpenEntry::test_an_open_entry_is_flagged"
        ),
    ),
    Revert(
        name="X15 -- an entry coming out of time was not flagged",
        file="src/crw/engine.py",
        old=(
            "        if not expired and days_remaining <= book.policy.retention_days // 5:\n"
        ),
        new=(
            "        if False:\n"
        ),
        caught_by=(
            "tests/test_crw_engine.py::TestTheExpiry::"
            "test_an_entry_coming_out_of_time_is_flagged"
        ),
    ),
    Revert(
        name="X16 -- an entry out of time was not flagged",
        file="src/crw/engine.py",
        old=(
            "        if expired:\n"
            "            risks.append(\n"
            "                Risk(\n"
            "                    kind=RiskKind.EXPIRED,\n"
        ),
        new=(
            "        if False:\n"
            "            risks.append(\n"
            "                Risk(\n"
            "                    kind=RiskKind.EXPIRED,\n"
        ),
        caught_by=(
            "tests/test_crw_engine.py::TestTheExpiry::"
            "test_an_old_entry_has_fallen_out_of_time"
        ),
    ),
    Revert(
        name="X17 -- the exposure and the reconstruction cost were the same number",
        file="src/crw/engine.py",
        old=(
            "    reconstruction = entry.duty_paid * policy.reconstruction_cost_rate * worst\n"
        ),
        new=(
            "    reconstruction = exposure\n"
        ),
        caught_by=(
            "tests/test_crw_engine.py::TestTheExposure::"
            "test_the_exposure_and_the_reconstruction_are_kept_apart"
        ),
    ),
    Revert(
        name="X18 -- the cost of reconstructing the records was not the business's to set",
        file="src/crw/engine.py",
        old=(
            "    reconstruction = entry.duty_paid * policy.reconstruction_cost_rate * worst\n"
        ),
        new=(
            "    reconstruction = entry.duty_paid * 0.05 * worst\n"
        ),
        caught_by=(
            "tests/test_crw_engine.py::TestTheExposure::"
            "test_the_reconstruction_cost_is_the_businesss_to_set"
        ),
    ),
    Revert(
        name="X19 -- the penalty was not charged on the missing records",
        file="src/crw/engine.py",
        old=(
            "    penalty = entry.duty_paid * policy.penalty_rate * worst\n"
        ),
        new=(
            "    penalty = 0.0\n"
        ),
        caught_by=(
            "tests/test_crw_engine.py::TestTheExposure::"
            "test_a_missing_record_costs_something"
        ),
    ),
    Revert(
        name="X20 -- the page did not say how many entries could not be defended",
        file="src/crw/report.py",
        old=(
            "    lines.append(f\"  {exposed} of them cannot be defended as they stand\")\n"
        ),
        new=(
            ""
        ),
        caught_by=(
            "tests/test_crw_report.py::TestTheBook::"
            "test_the_book_says_how_many_cannot_be_defended"
        ),
    ),
    Revert(
        name="X21 -- the page did not say what it would cost to put the records right",
        file="src/crw/report.py",
        old=(
            "    lines.append(\n"
            "        f\"  {_money(total_reconstruction(assessments))} is what it would cost to \"\n"
            "        f\"put the missing records back\"\n"
            "    )\n"
        ),
        new=(
            ""
        ),
        caught_by=(
            "tests/test_crw_report.py::TestTheBook::"
            "test_the_book_reports_the_cost_of_putting_it_right"
        ),
    ),
    Revert(
        name="X22 -- the block did not give the days remaining",
        file="src/crw/report.py",
        old=(
            "    lines.append(f\"    days remaining     {assessment.days_remaining}\")\n"
        ),
        new=(
            ""
        ),
        caught_by=(
            "tests/test_crw_report.py::TestTheEntryBlock::"
            "test_the_block_gives_the_days_remaining"
        ),
    ),
    Revert(
        name="X23 -- the block did not say what it would cost to put it right",
        file="src/crw/report.py",
        old=(
            "    if assessment.reconstruction_cost > 0.0:\n"
            "        lines.append(\n"
            "            f\"    to put it right    {_money(assessment.reconstruction_cost)}\"\n"
            "        )\n"
        ),
        new=(
            ""
        ),
        caught_by=(
            "tests/test_crw_report.py::TestTheEntryBlock::"
            "test_the_block_gives_the_cost_of_putting_it_right"
        ),
    ),
    Revert(
        name="X24 -- the page led with the reconstruction cost instead of the risk",
        file="src/crw/report.py",
        old=(
            "    lines.append(\n"
            "        f\"  {_money(total_exposure(assessments))} is at risk if the authority \"\n"
            "        f\"asks for the records and they are not there\"\n"
            "    )\n"
            "    lines.append(\n"
            "        f\"  {_money(total_reconstruction(assessments))} is what it would cost to \"\n"
            "        f\"put the missing records back\"\n"
            "    )\n"
        ),
        new=(
            "    lines.append(\n"
            "        f\"  {_money(total_reconstruction(assessments))} is what it would cost to \"\n"
            "        f\"put the missing records back\"\n"
            "    )\n"
            "    lines.append(\n"
            "        f\"  {_money(total_exposure(assessments))} is at risk if the authority \"\n"
            "        f\"asks for the records and they are not there\"\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_crw_report.py::TestTheBook::"
            "test_the_book_leads_with_the_money_at_risk"
        ),
    ),
    Revert(
        name="X25 -- the page did not list every entry with a risk",
        file="src/crw/report.py",
        old=(
            "    for assessment in _by_severity(assessments):\n"
            "        if not assessment.risks:\n"
            "            continue\n"
            "        kinds = \", \".join(risk.kind.value for risk in assessment.risks)\n"
        ),
        new=(
            "    for assessment in _by_severity(assessments):\n"
            "        if not assessment.risks or not assessment.exposure:\n"
            "            continue\n"
            "        kinds = \", \".join(risk.kind.value for risk in assessment.risks)\n"
        ),
        caught_by=(
            "tests/test_crw_report.py::TestTheBook::test_an_expired_entry_is_still_listed"
        ),
    ),
    Revert(
        name="X26 -- the block did not show every risk",
        file="src/crw/report.py",
        old=(
            "        for risk in assessment.risks:\n"
            "            lines.append(f\"    risk                {risk.kind.value}\")\n"
        ),
        new=(
            "        for risk in assessment.risks[:1]:\n"
            "            lines.append(f\"    risk                {risk.kind.value}\")\n"
        ),
        caught_by=(
            "tests/test_crw_report.py::TestTheRisks::test_the_block_shows_every_risk"
        ),
    ),
    Revert(
        name="X27 -- the risks were not explained on the page",
        file="src/crw/report.py",
        old=(
            "    lines.append(\"WHAT THE RISKS MEAN\")\n"
            "    for kind in RiskKind:\n"
            "        lines.append(f\"  {kind.value:<28} {_RISK_MEANINGS[kind]}\")\n"
        ),
        new=(
            ""
        ),
        caught_by=(
            "tests/test_crw_report.py::TestTheMeanings::test_the_risks_are_explained"
        ),
    ),
    Revert(
        name="X28 -- the severities were not explained on the page",
        file="src/crw/report.py",
        old=(
            "    lines.append(\"WHAT THE SEVERITIES MEAN\")\n"
        ),
        new=(
            ""
        ),
        caught_by=(
            "tests/test_crw_report.py::TestTheMeanings::test_the_severities_are_explained"
        ),
    ),
    Revert(
        name="X29 -- the page did not say how many entries there were",
        file="src/crw/report.py",
        old=(
            "    lines.append(f\"  {entry_count} entries in the book\")\n"
        ),
        new=(
            ""
        ),
        caught_by=(
            "tests/test_crw_report.py::TestTheBook::test_the_book_says_how_many_entries_there_are"
        ),
    ),
    Revert(
        name="X30 -- the page did not say what to do",
        file="src/crw/report.py",
        old=(
            "    lines.append(\"WHAT TO DO\")\n"
        ),
        new=(
            ""
        ),
        caught_by=(
            "tests/test_crw_report.py::TestTheBook::test_the_book_says_what_to_do"
        ),
    ),
    Revert(
        name="X31 -- the report did not end with the entries",
        file="src/crw/report.py",
        old=(
            "    lines: list[str] = [\"THE ENTRIES\"]\n"
        ),
        new=(
            "    lines: list[str] = [\"THE ENTRY\"]\n"
        ),
        caught_by=(
            "tests/test_crw_report.py::TestEveryEntryIsShown::test_the_report_ends_with_the_entries"
        ),
    ),
    Revert(
        name="X33 -- the attention row showed the duty instead of the money at stake",
        file="src/crw/report.py",
        old=(
            "        at_stake = _money(assessment.exposure)\n"
            "        lines.append(\n"
            "            f\"  {assessment.entry.entry_number}  {at_stake}  \"\n"
            "            f\"{assessment.severity.value}  {kinds}\"\n"
            "        )\n"
        ),
        new=(
            "        at_stake = _money(assessment.duty_paid)\n"
            "        lines.append(\n"
            "            f\"  {assessment.entry.entry_number}  {at_stake}  \"\n"
            "            f\"{assessment.severity.value}  {kinds}\"\n"
            "        )\n"
        ),
        caught_by=(
            "tests/test_crw_report.py::TestTheBook::"
            "test_the_attention_row_shows_the_money_at_stake"
        ),
    ),
    Revert(
        name="X32 -- the worst severity was not reported",
        file="src/crw/report.py",
        old=(
            "    lines.append(f\"  the worst of them is {worst_severity(assessments).value}\")\n"
        ),
        new=(
            ""
        ),
        caught_by=(
            "tests/test_crw_report.py::TestTheBook::test_the_book_gives_the_worst_severity"
        ),
    ),
]


def _noticed(output: str) -> bool:
    """Whether a test actually noticed, as opposed to the suite breaking.

    A revert that leaves the source unimportable produces a collection
    ERROR. That is not a test noticing the defect: it is the checker
    breaking, and it would count as guarded for every defect it
    touched. Only a FAILED test counts.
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
