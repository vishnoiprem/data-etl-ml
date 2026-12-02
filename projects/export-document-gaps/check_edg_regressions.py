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

    #: The single test that must fail on this revert.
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
                f"{self.name}: the anchor appears {text.count(self.old)} times in "
                f"{self.file}, so the revert is not safe to apply"
            )
        text = text.replace(self.old, self.new)
        for old, new in self.also:
            if text.count(old) != 1:
                raise AssertionError(
                    f"{self.name}: the second anchor appears {text.count(old)} times"
                )
            text = text.replace(old, new)
        target.write_text(text)

        for other_file, old, new in self.also_in:
            other = root / other_file
            other_text = other.read_text()
            if other_text.count(old) != 1:
                raise AssertionError(
                    f"{self.name}: the anchor in {other_file} appears "
                    f"{other_text.count(old)} times"
                )
            other.write_text(other_text.replace(old, new))


#: The defects found while building this project.
REVERTS: list[Revert] = [
    Revert(
        name="E1 -- a complete file was worth nothing",
        file="src/edg/engine.py",
        old=(
            "    if any(gap.kind in UNFIXABLE_GAPS for gap in gaps):\n"
            "        return 0.0\n"
        ),
        new=(
            "    if gaps and any(gap.kind in UNFIXABLE_GAPS for gap in gaps):\n"
            "        return 0.0\n"
            "    if not gaps:\n"
            "        return 0.0\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheCompleteFile::"
            "test_a_complete_file_is_worth_money"
        ),
    ),
    Revert(
        name="E2 -- a fixable gap took the whole figure to nothing",
        file="src/edg/engine.py",
        old=(
            "    if any(gap.kind in UNFIXABLE_GAPS for gap in gaps):\n"
            "        return 0.0\n"
        ),
        new=(
            "    if gaps:\n"
            "        return 0.0\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheMoney::"
            "test_a_fixable_gap_still_leaves_money_behind_it"
        ),
    ),
    Revert(
        name="E3 -- every gap counted as money that was gone for good",
        file="src/edg/engine.py",
        old=(
            "    return sum(\n"
            "        assessment.duty_at_stake\n"
            "        for assessment in assessments\n"
            "        if any(gap.kind in UNFIXABLE_GAPS for gap in assessment.gaps)\n"
            "    )\n"
        ),
        new=(
            "    return sum(\n"
            "        assessment.duty_at_stake\n"
            "        for assessment in assessments\n"
            "        if assessment.gaps\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheBlocked::"
            "test_only_the_unfixable_money_is_blocked"
        ),
    ),
    Revert(
        name="E4 -- a closed window left the file looking incomplete",
        file="src/edg/engine.py",
        old=(
            "    return all(gap.kind in UNFIXABLE_GAPS for gap in gaps)\n"
        ),
        new=(
            "    return not gaps\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheFileAndTheClaim::"
            "test_a_closed_window_leaves_the_file_complete"
        ),
    ),
    Revert(
        name="E5 -- a closed window did not outrank a fixable gap",
        file="src/edg/engine.py",
        old=(
            "    if any(gap.kind in UNFIXABLE_GAPS for gap in gaps):\n"
            "        # The money is gone and nothing brings it back. That is worth\n"
            "        # knowing even when the sum is small.\n"
            "        return Severity.HIGH\n"
            "    return Severity.LOW\n"
        ),
        new=(
            "    return Severity.LOW\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheSeverity::"
            "test_a_closed_window_outranks_a_fixable_gap"
        ),
    ),
    Revert(
        name="E6 -- a document that had been asked for counted as held",
        file="src/edg/engine.py",
        old=(
            "    document = shipment.document(kind)\n"
            "    return document is not None and document.status is DocumentStatus.HELD\n"
        ),
        new=(
            "    document = shipment.document(kind)\n"
            "    return document is not None\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheEvidence::"
            "test_a_requested_exit_confirmation_is_not_held"
        ),
    ),
    Revert(
        name="E7 -- the export entry was not checked for a number",
        file="src/edg/engine.py",
        old=(
            "    if not shipment.export_entry_number:\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheEntryNumber::"
            "test_a_missing_entry_number_is_found"
        ),
    ),
    Revert(
        name="E8 -- a missing import linkage was not found",
        file="src/edg/engine.py",
        old=(
            "    if not shipment.linked_import_number:\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheImportLinkage::"
            "test_no_linkage_is_found"
        ),
    ),
    Revert(
        name="E9 -- the wrong import linkage was not found",
        file="src/edg/engine.py",
        old=(
            "    elif shipment.linked_import_number != source.entry_number:\n"
        ),
        new=(
            "    elif False:\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheImportLinkage::"
            "test_the_wrong_linkage_is_found"
        ),
    ),
    Revert(
        name="E10 -- the descriptions were not compared",
        file="src/edg/engine.py",
        old=(
            "    if not _description_matches(shipment):\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheDescription::"
            "test_a_mismatch_is_found"
        ),
    ),
    Revert(
        name="E11 -- the quantities were not compared",
        file="src/edg/engine.py",
        old=(
            "    if shipment.quantity > source.quantity:\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheQuantity::"
            "test_too_much_is_found"
        ),
    ),
    Revert(
        name="E12 -- the dates were not compared",
        file="src/edg/engine.py",
        old=(
            "    if shipment.exported_on < source.imported_on:\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheDates::"
            "test_an_export_before_its_import_is_found"
        ),
    ),
    Revert(
        name="E13 -- the claim window was not checked",
        file="src/edg/engine.py",
        old=(
            "    if deadline is not None and today > deadline:\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheWindow::"
            "test_a_closed_window_is_found"
        ),
    ),
    Revert(
        name="E14 -- the certificate of origin was not checked",
        file="src/edg/engine.py",
        old=(
            "    if shipment.needs_certificate_of_origin and not _held(\n"
            "        shipment, DocumentKind.CERTIFICATE_OF_ORIGIN\n"
            "    ):\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheCertificate::"
            "test_a_missing_certificate_is_found"
        ),
    ),
    Revert(
        name="E15 -- the two destinations were not compared",
        file="src/edg/engine.py",
        old=(
            "    if not _destination_matches(shipment):\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheDestination::"
            "test_a_mismatch_is_found"
        ),
    ),
    Revert(
        name="E16 -- the exit confirmation was not checked for",
        file="src/edg/engine.py",
        old=(
            "    if not _held(shipment, DocumentKind.EXIT_CONFIRMATION):\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheEvidence::"
            "test_a_missing_exit_confirmation_is_found"
        ),
    ),
    Revert(
        name="E17 -- the transport document was not checked for",
        file="src/edg/engine.py",
        old=(
            "    if not _held(shipment, DocumentKind.TRANSPORT_DOCUMENT):\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheEvidence::"
            "test_a_missing_transport_document_is_found"
        ),
    ),
    Revert(
        name="E18 -- a missing export entry did not stop the other checks",
        file="src/edg/engine.py",
        old=(
            "        return gaps\n"
            "\n"
            "    # 2. Does the export entry have a number?\n"
        ),
        new=(
            "        gaps.append(\n"
            "            Gap(\n"
            "                kind=GapKind.NO_EXIT_CONFIRMATION,\n"
            "                shipment_id=shipment.shipment_id,\n"
            "                severity=Severity.NONE,\n"
            "                reason_text=\"There is no exit confirmation.\",\n"
            "                action_text=\"Get the exit confirmation.\",\n"
            "            )\n"
            "        )\n"
            "        return gaps\n"
            "\n"
            "    # 2. Does the export entry have a number?\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheMissingExportEntry::"
            "test_no_export_entry_stops_the_other_checks"
        ),
    ),
    Revert(
        name="E19 -- the cost of the work was not taken off",
        file="src/edg/engine.py",
        old=(
            "    net = (duty_at_stake - policy.recovery_cost) * policy.recovery_rate\n"
        ),
        new=(
            "    net = duty_at_stake * policy.recovery_rate\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheMoney::"
            "test_the_cost_of_the_work_is_taken_off"
        ),
    ),
    Revert(
        name="E20 -- the failure rate was not taken off",
        file="src/edg/engine.py",
        old=(
            "    net = (duty_at_stake - policy.recovery_cost) * policy.recovery_rate\n"
        ),
        new=(
            "    net = duty_at_stake - policy.recovery_cost\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheMoney::"
            "test_the_failure_rate_is_taken_off"
        ),
    ),
    Revert(
        name="E21 -- the threshold did not decide what was worth acting on",
        file="src/edg/engine.py",
        old=(
            "    return duty_at_stake >= policy.minimum_file_value\n"
        ),
        new=(
            "    return True\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheThreshold::"
            "test_a_file_below_the_threshold_is_not_worth_acting_on"
        ),
    ),
    Revert(
        name="E22 -- the severity was not worked out from the money",
        file="src/edg/engine.py",
        old=(
            "    if duty_at_stake >= policy.critical_file_value:\n"
            "        return Severity.CRITICAL\n"
            "    if duty_at_stake >= policy.high_file_value:\n"
            "        return Severity.HIGH\n"
            "    if duty_at_stake >= policy.medium_file_value:\n"
            "        return Severity.MEDIUM\n"
        ),
        new=(
            "    if duty_at_stake >= policy.critical_file_value:\n"
            "        return Severity.CRITICAL\n"
        ),
        caught_by=(
            "tests/test_edg_engine.py::TestTheSeverity::"
            "test_the_severity_follows_the_money"
        ),
    ),
    Revert(
        name="E23 -- the page showed only the first gap on a shipment",
        file="src/edg/report.py",
        old=(
            "        for gap in assessment.gaps:\n"
            "            lines.append(\n"
            "                f\"  {assessment.shipment.shipment_id}  {gap.action_text}\"\n"
            "            )\n"
        ),
        new=(
            "        for gap in assessment.gaps[:1]:\n"
            "            lines.append(\n"
            "                f\"  {assessment.shipment.shipment_id}  {gap.action_text}\"\n"
            "            )\n"
        ),
        caught_by=(
            "tests/test_edg_report.py::TestTheBook::"
            "test_the_book_shows_every_action"
        ),
    ),
    Revert(
        name="E24 -- the page listed a shipment once per gap",
        file="src/edg/report.py",
        old=(
            "            kinds = \", \".join(gap.kind.value for gap in assessment.gaps)\n"
            "            duty = _money(assessment.duty_at_stake)\n"
            "            severity = assessment.gaps[0].severity.value\n"
            "            shipment_id = assessment.shipment.shipment_id\n"
            "            lines.append(f\"  {shipment_id}  {duty}  {severity}  {kinds}\")\n"
        ),
        new=(
            "            for gap in assessment.gaps:\n"
            "                lines.append(\n"
            "                    f\"  {assessment.shipment.shipment_id}  \"\n"
            "                    f\"{_money(assessment.duty_at_stake)}  {gap.severity.value}  \"\n"
            "                    f\"{gap.kind.value}\"\n"
            "                )\n"
        ),
        caught_by=(
            "tests/test_edg_report.py::TestTheBook::"
            "test_the_book_lists_a_shipment_once"
        ),
    ),
    Revert(
        name="E25 -- the page said the file was not complete when it was",
        file="src/edg/report.py",
        old=(
            "        if assessment.file_complete:\n"
            "            lines.append(\"    file                COMPLETE, TOO LATE TO CLAIM\")\n"
            "        else:\n"
            "            lines.append(\"    file                NOT COMPLETE\")\n"
        ),
        new=(
            "        lines.append(\"    file                NOT COMPLETE\")\n"
        ),
        caught_by=(
            "tests/test_edg_report.py::TestTheFileAndTheClaim::"
            "test_a_closed_window_does_not_say_the_file_is_not_complete"
        ),
    ),
    Revert(
        name="E26 -- the page did not say the money was gone for good",
        file="src/edg/report.py",
        old=(
            "    blocked = engine.total_blocked(assessments)\n"
            "    if blocked > 0.0:\n"
            "        lines.append(\n"
            "            f\"  {_money(blocked)} of duty can no longer be claimed at all\"\n"
            "        )\n"
        ),
        new=(
            "    blocked = engine.total_blocked(assessments)\n"
        ),
        caught_by=(
            "tests/test_edg_report.py::TestTheBook::"
            "test_the_book_reports_the_money_that_is_gone"
        ),
    ),
    Revert(
        name="E27 -- the page did not say the money waiting for work",
        file="src/edg/report.py",
        old=(
            "    awaiting = engine.total_awaiting_work(assessments)\n"
            "    if awaiting > 0.0:\n"
            "        lines.append(\n"
            "            f\"  {_money(awaiting)} of duty is behind paperwork that has to be \"\n"
            "            \"put right first\"\n"
            "        )\n"
        ),
        new=(
            "    awaiting = engine.total_awaiting_work(assessments)\n"
        ),
        caught_by=(
            "tests/test_edg_report.py::TestTheBook::"
            "test_the_book_reports_the_money_waiting_for_work"
        ),
    ),
    Revert(
        name="E28 -- the block did not show every gap",
        file="src/edg/report.py",
        old=(
            "        for gap in assessment.gaps:\n"
            "            lines.append(f\"    gap                 {gap.kind.value}\")\n"
            "            lines.append(f\"      {gap.reason_text}\")\n"
            "            lines.append(f\"      WHAT TO DO        {gap.action_text}\")\n"
        ),
        new=(
            "        for gap in assessment.gaps[:1]:\n"
            "            lines.append(f\"    gap                 {gap.kind.value}\")\n"
            "            lines.append(f\"      {gap.reason_text}\")\n"
            "            lines.append(f\"      WHAT TO DO        {gap.action_text}\")\n"
        ),
        caught_by=(
            "tests/test_edg_report.py::TestTheGaps::"
            "test_the_block_shows_every_gap"
        ),
    ),
    Revert(
        name="E29 -- the block did not show the net recovery",
        file="src/edg/report.py",
        old=(
            "    if assessment.net_recovery > 0.0:\n"
            "        lines.append(f\"    net recovery        {_money(assessment.net_recovery)}\")\n"
        ),
        new=(
            "    pass\n"
        ),
        caught_by=(
            "tests/test_edg_report.py::TestTheShipmentBlock::"
            "test_the_block_gives_the_net_recovery"
        ),
    ),
    Revert(
        name="E30 -- the block did not say when the window closed",
        file="src/edg/report.py",
        old=(
            "    if assessment.claim_deadline is not None:\n"
            "        lines.append(\n"
            "            f\"    claim window closes {assessment.claim_deadline.isoformat()}\"\n"
            "        )\n"
        ),
        new=(
            "    if False:\n"
            "        pass\n"
        ),
        caught_by=(
            "tests/test_edg_report.py::TestTheShipmentBlock::"
            "test_the_block_says_when_the_window_closes"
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
