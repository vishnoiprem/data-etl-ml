#!/usr/bin/env python3
"""Prove the tests guard the defects.

Every defect found while building this project is listed below as a
**revert**: a change that puts the defect back. The checker applies
each revert to a copy of the source, runs **that one test**, and
requires a `FAILED ` line.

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
        name="X1 -- a cancellation by the clinic was counted as a patient no-show",
        file="src/nsr/engine.py",
        old=(
            "    if booking.status is BookingStatus.CANCELLED_BY_CLINIC:\n"
            "        return None\n"
        ),
        new=(
            "    if booking.status is BookingStatus.CANCELLED_BY_CLINIC:\n"
            "        pass\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestWhatCountsAsAnEmptySlot::"
            "test_a_cancellation_by_the_clinic_is_not_a_patient_no_show"
        ),
    ),
    Revert(
        name="X2 -- a cancellation with enough notice was treated as a no-show",
        file="src/nsr/engine.py",
        old=(
            "    if booking.status is BookingStatus.CANCELLED_BY_PATIENT:\n"
            "        if not _is_late_cancellation(booking, policy):\n"
            "            return None\n"
        ),
        new=(
            "    if booking.status is BookingStatus.CANCELLED_BY_PATIENT:\n"
            "        pass\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestWhatCountsAsAnEmptySlot::"
            "test_a_cancellation_with_enough_notice_is_not_an_empty_slot"
        ),
    ),
    Revert(
        name="X3 -- the notice threshold was not the policy's own threshold",
        file="src/nsr/engine.py",
        old=(
            "    if booking.notice_hours is None:\n"
            "        return True\n"
            "    return booking.notice_hours < policy.late_cancellation_notice_hours\n"
        ),
        new=(
            "    if booking.notice_hours is None:\n"
            "        return True\n"
            "    return booking.notice_hours < 0.0\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestWhatCountsAsAnEmptySlot::"
            "test_the_notice_threshold_is_the_policys"
        ),
    ),
    Revert(
        name="X4 -- a slot that had already gone by was treated as an empty slot",
        file="src/nsr/engine.py",
        old=(
            "        if slot.start < now:\n"
            "            # A slot that has already gone by. It is history.\n"
            "            continue\n"
        ),
        new=(
            "        if False:\n"
            "            continue\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestWhatCountsAsAnEmptySlot::"
            "test_a_slot_that_has_already_gone_by_is_history_not_an_empty_slot"
        ),
    ),
    Revert(
        name="X5 -- the severity was cut on the recovery value, not the money at stake",
        file="src/nsr/engine.py",
        old=(
            "        action_text=(\n"
            "            f\"Call {booking.patient_id} and ask them to take the slot, or \"\n"
            "            f\"send a reminder for the next one.\"\n"
            "        ),\n"
            "        severity=_severity_for(\n"
            "            slot_cost + fee_loss - fee_collected, policy\n"
            "        ),\n"
        ),
        new=(
            "        action_text=(\n"
            "            f\"Call {booking.patient_id} and ask them to take the slot, or \"\n"
            "            f\"send a reminder for the next one.\"\n"
            "        ),\n"
            "        severity=_severity_for(recovery_value, policy),\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestTheSeverity::"
            "test_the_severity_is_cut_on_the_money_not_on_a_rate"
        ),
    ),
    Revert(
        name="X6 -- a call was counted as recovering the clinician's time as well as the fee",
        file="src/nsr/engine.py",
        old=(
            "    recovery_value = fee_loss\n"
            "    recovery_cost = policy.recovery_call_cost\n"
        ),
        new=(
            "    recovery_value = slot_cost + fee_loss\n"
            "    recovery_cost = policy.recovery_call_cost\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestTheRecoveryCall::"
            "test_a_call_recovers_the_fee_and_not_the_slot_cost"
        ),
    ),
    Revert(
        name="X7 -- a slot with nobody waiting for it was counted as recoverable",
        file="src/nsr/engine.py",
        old=(
            "    return sum(\n"
            "        assessment.recovery_value - assessment.recovery_cost\n"
            "        for assessment in assessments\n"
            "        if assessment.action is Action.CHASE_PATIENT\n"
            "    )\n"
        ),
        new=(
            "    return sum(\n"
            "        assessment.recovery_value - assessment.recovery_cost\n"
            "        for assessment in assessments\n"
            "        if assessment.event is SlotEvent.LOST\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestTheTotals::"
            "test_the_chaseable_total_leaves_out_the_small_slot"
        ),
    ),
    Revert(
        name="X8 -- the no-show fee was counted as the whole fee, not the collectible part",
        file="src/nsr/engine.py",
        old=(
            "        fee_collected = policy.no_show_fee * policy.fee_collection_rate\n"
        ),
        new=(
            "        fee_collected = policy.no_show_fee\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestTheMoney::"
            "test_the_no_show_fee_is_only_what_the_clinic_collects"
        ),
    ),
    Revert(
        name="X9 -- a fee was charged on a cancellation as well as a no-show",
        file="src/nsr/engine.py",
        old=(
            "    if booking.status is BookingStatus.NO_SHOW:\n"
            "        fee_collected = policy.no_show_fee * policy.fee_collection_rate\n"
            "    else:\n"
            "        fee_collected = 0.0\n"
        ),
        new=(
            "    fee_collected = policy.no_show_fee * policy.fee_collection_rate\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestTheMoney::"
            "test_no_fee_is_collected_on_a_cancellation"
        ),
    ),
    Revert(
        name="X10 -- a slot the waiting list filled was still counted as a loss",
        file="src/nsr/model.py",
        old=(
            "        if self.event is SlotEvent.BACKFILLED:\n"
            "            return 0.0\n"
        ),
        new=(
            "        if False:\n"
            "            return 0.0\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestTheTotals::"
            "test_the_lost_total_leaves_out_the_filled_slot"
        ),
    ),
    Revert(
        name="X11 -- the money the waiting list saves was the whole slot, not what it can expect",
        file="src/nsr/engine.py",
        old=(
            "        (assessment.slot_cost + assessment.fee_loss - assessment.fee_collected)\n"
            "        * assessment.backfill_probability\n"
        ),
        new=(
            "        (assessment.slot_cost + assessment.fee_loss - assessment.fee_collected)\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestTheTotals::"
            "test_the_backfilled_total_is_not_the_whole_slot"
        ),
    ),
    Revert(
        name="X12 -- a slot too late to fill was counted as recoverable",
        file="src/nsr/engine.py",
        old=(
            "    lead_hours = book.policy.backfill_lead_time_hours\n"
            "    return _hours_between(now, slot.start) >= lead_hours\n"
        ),
        new=(
            "    lead_hours = book.policy.backfill_lead_time_hours\n"
            "    return _hours_between(now, slot.start) >= 0.0\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestTheWaitlist::"
            "test_a_slot_too_close_to_the_day_cannot_be_filled"
        ),
    ),
    Revert(
        name="X13 -- the no-show history was measured over all time, not over the window",
        file="src/nsr/engine.py",
        old=(
            "    cutoff = now.date() - timedelta(days=window_days)\n"
        ),
        new=(
            "    cutoff = date(1900, 1, 1)\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestTheChronicNoShow::"
            "test_the_history_is_measured_over_the_window"
        ),
    ),
    Revert(
        name="X14 -- a patient was a chronic no-show on the count, not on the rate",
        file="src/nsr/engine.py",
        old=(
            "    rate = no_shows / total\n"
            "    if rate < policy.chronic_no_show_rate:\n"
        ),
        new=(
            "    rate = no_shows / total\n"
            "    if no_shows < 3:\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestTheChronicNoShow::"
            "test_the_same_count_over_many_bookings_is_not_a_chronic_no_show"
        ),
    ),
    Revert(
        name="X15 -- a deposit was counted as if it stopped every no-show",
        file="src/nsr/engine.py",
        old=(
            "    avoided_no_shows = no_shows * policy.deposit_effectiveness\n"
        ),
        new=(
            "    avoided_no_shows = float(no_shows)\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestTheChronicNoShow::"
            "test_the_deposit_is_worth_what_it_saves"
        ),
    ),
    Revert(
        name="X16 -- a patient with too few bookings was given a rate anyway",
        file="src/nsr/engine.py",
        old=(
            "    if total < policy.minimum_bookings_for_rate:\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestTheChronicNoShow::"
            "test_too_few_bookings_means_no_rate_and_no_deposit"
        ),
    ),
    Revert(
        name="X17 -- the chaseable total was the whole money at stake, not what chasing brings back",
        file="src/nsr/engine.py",
        old=(
            "    return sum(\n"
            "        assessment.recovery_value - assessment.recovery_cost\n"
            "        for assessment in assessments\n"
            "        if assessment.action is Action.CHASE_PATIENT\n"
            "    )\n"
        ),
        new=(
            "    return sum(\n"
            "        assessment.money_at_stake\n"
            "        for assessment in assessments\n"
            "        if assessment.action is Action.CHASE_PATIENT\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestTheTotals::"
            "test_the_chaseable_total_is_less_than_the_lost_total"
        ),
    ),
    Revert(
        name="X18 -- a patient who already paid a deposit was asked for another",
        file="src/nsr/engine.py",
        old=(
            "        if assessment.chronic and not assessment.deposit_already_required\n"
        ),
        new=(
            "        if assessment.chronic\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestTheChronicNoShow::"
            "test_a_patient_who_already_pays_a_deposit_is_not_asked_again"
        ),
    ),
    Revert(
        name="X19 -- the totals did not say how many slots they covered",
        file="src/nsr/report.py",
        old=(
            "    lost = lost_slot_count(assessments)\n"
        ),
        new=(
            "    lost = 0\n"
        ),
        caught_by=(
            "tests/test_nsr_report.py::TestTheHeadline::"
            "test_the_totals_say_how_many_slots_they_cover"
        ),
    ),
    Revert(
        name="X20 -- the slots the waiting list filled were listed as needing attention",
        file="src/nsr/report.py",
        old=(
            "    for assessment in _by_severity(assessments):\n"
            "        if assessment.action is Action.ALREADY_FILLED:\n"
            "            continue\n"
            "        lines.append(\n"
            "            f\"  {assessment.slot.slot_id}  \"\n"
        ),
        new=(
            "    for assessment in _by_severity(assessments):\n"
            "        lines.append(\n"
            "            f\"  {assessment.slot.slot_id}  \"\n"
        ),
        caught_by=(
            "tests/test_nsr_report.py::TestTheAttentionList::"
            "test_it_does_not_list_the_slots_the_waiting_list_filled"
        ),
    ),
    Revert(
        name="X21 -- a slot that is not worth a call was told to chase the patient",
        file="src/nsr/engine.py",
        old=(
            "    if recovery_value <= recovery_cost:\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestTheRecoveryCall::"
            "test_a_slot_worth_less_than_the_call_is_left_alone"
        ),
    ),
    Revert(
        name="X22 -- a slot too close to fill was reported as having nobody waiting",
        file="src/nsr/engine.py",
        old=(
            "    if not _is_fillable_in_time(slot, book, now):\n"
            "        hours = _hours_between(now, slot.start)\n"
            "        return (\n"
            "            f\"The slot starts in {hours:.0f} hours, which is too close to \"\n"
            "            f\"fill for an offer to be worth making\"\n"
            "        )\n"
        ),
        new=(
            "    if False:\n"
            "        return \"\"\n"
        ),
        caught_by=(
            "tests/test_nsr_report.py::TestTheSlotBlock::"
            "test_it_says_when_the_slot_is_too_close_to_fill"
        ),
    ),
    Revert(
        name="X23 -- every clinician's slot was costed at one flat rate",
        file="src/nsr/engine.py",
        old=(
            "    clinician = book.clinician(slot.clinician_id)\n"
            "    if clinician is not None and clinician.session_cost_per_hour > 0.0:\n"
            "        return clinician.session_cost_per_hour\n"
            "    return book.policy.slot_cost_per_hour\n"
        ),
        new=(
            "    return book.policy.slot_cost_per_hour\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestTheMoney::"
            "test_the_clinicians_own_rate_is_what_the_slot_costs"
        ),
    ),
    Revert(
        name=(
            "X24 -- a waitlisted patient who no-showed was reported as "
            "nobody waiting for the slot"
        ),
        file="src/nsr/engine.py",
        old=(
            "            backfill_patient_id=None,\n"
            "            no_waitlist_reason=(\n"
            "                f\"{booking.patient_id} was on the waiting list and was \"\n"
            "                f\"offered this slot, and did not turn up, so the slot was \"\n"
            "                f\"taken off the list and left empty\"\n"
            "            ),\n"
            "            recovery_value=recovery_value,\n"
            "            recovery_cost=recovery_cost,\n"
            "            action=Action.SEND_REMINDER,\n"
        ),
        new=(
            "            backfill_patient_id=None,\n"
            "            recovery_value=recovery_value,\n"
            "            recovery_cost=recovery_cost,\n"
            "            action=Action.SEND_REMINDER,\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestTheRecoveryCall::"
            "test_a_waitlisted_no_show_does_not_say_nobody_is_waiting"
        ),
    ),
    Revert(
        name=(
            "X25 -- the patient who no-showed was booked as the person "
            "who filled the slot"
        ),
        file="src/nsr/engine.py",
        old=(
            "    for entry in book.waitlist:\n"
            "        if booking is not None and entry.patient_id == booking.patient_id:\n"
            "            # The patient who let this slot go cannot fill it.\n"
            "            continue\n"
            "        if entry.wanted_appointment_type != slot.appointment_type:\n"
        ),
        new=(
            "    for entry in book.waitlist:\n"
            "        if entry.wanted_appointment_type != slot.appointment_type:\n"
        ),
        caught_by=(
            "tests/test_nsr_engine.py::TestTheWaitlist::"
            "test_the_patient_who_no_showed_cannot_fill_the_slot_they_no_showed"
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
