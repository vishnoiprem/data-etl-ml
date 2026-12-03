"""What the reader sees.

A report that says what the tool found and does not say two
contradictory things at once.
"""

from __future__ import annotations

from nsr.engine import (
    backfilled_slot_count,
    chaseable_slot_count,
    chronic_patient_count,
    lost_slot_count,
    no_show_counts,
    total_backfilled,
    total_deposit_value,
    total_recoverable,
    total_slot_loss,
    worst_severity,
)
from nsr.model import (
    Action,
    BookingStatus,
    PatientAssessment,
    Policy,
    Severity,
    SlotAssessment,
)


def _money(value: float) -> str:
    """A figure, to the cent."""
    return f"{value:,.2f}"


def _by_severity(
    assessments: tuple[SlotAssessment, ...],
) -> list[SlotAssessment]:
    """The slots, worst first.

    Within one severity the biggest amount at stake comes first,
    because that is the one the reader should open.
    """
    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    return sorted(
        assessments,
        key=lambda assessment: (
            order[assessment.severity],
            -assessment.money_at_stake,
            assessment.slot.slot_id,
        ),
    )


def _action_text(assessment: SlotAssessment) -> str:
    """What the clinic should do, in a few words."""
    if assessment.action is Action.ALREADY_FILLED:
        return "offer it to the waiting list"
    if assessment.action is Action.CHASE_PATIENT:
        return "chase the patient"
    if assessment.action is Action.SEND_REMINDER:
        return "send a reminder"
    if assessment.action is Action.LEAVE_ALONE:
        return "leave it alone"
    return "nothing to do"


def render_book(
    assessments: tuple[SlotAssessment, ...],
    patient_assessments: tuple[PatientAssessment, ...],
) -> str:
    """The book at the top of the page."""
    lines: list[str] = ["PATIENT NO-SHOW RECOVERY"]

    slot_count = len(assessments)
    lost = lost_slot_count(assessments)
    backfilled = backfilled_slot_count(assessments)
    chaseable = chaseable_slot_count(assessments)
    leave_alone = sum(
        1 for assessment in assessments if assessment.action is Action.LEAVE_ALONE
    )
    chronic = chronic_patient_count(patient_assessments)

    lines.append("")
    lines.append(f"  {slot_count} empty slots")
    lines.append(f"  {lost} of them cost the clinic money")
    lines.append(f"  {backfilled} of them were filled from the waiting list")
    lines.append(f"  {chaseable} of them are worth chasing")
    lines.append(f"  {leave_alone} of them are not worth the effort")
    lines.append(
        f"  {chronic} {'patient is' if chronic == 1 else 'patients are'} "
        f"a chronic no-show"
    )
    lines.append(f"  the worst of them is {worst_severity(assessments).value}")
    lines.append(
        f"  {_money(total_slot_loss(assessments))} is what the {lost} lost "
        f"slots cost the clinic"
    )
    lines.append(
        f"  {_money(total_recoverable(assessments))} comes back from chasing "
        f"the {chaseable} slots worth chasing, after what the calls cost"
    )
    lines.append(
        f"  {_money(total_backfilled(assessments))} was saved by the "
        f"waiting list over the {backfilled} slots it filled"
    )
    lines.append(
        f"  {_money(total_deposit_value(patient_assessments))} is what a "
        f"deposit from the {chronic} chronic no-show"
        f"{'s' if chronic != 1 else ''} would be worth"
    )

    counts = no_show_counts(assessments)
    found = ", ".join(
        f"{count} {kind}" for kind, count in counts.items() if count > 0
    )
    if found:
        lines.append(f"  the empty slots on the book are: {found}")
    lines.append("")
    lines.append("WHAT NEEDS ATTENTION")
    for assessment in _by_severity(assessments):
        if assessment.action is Action.ALREADY_FILLED:
            continue
        lines.append(
            f"  {assessment.slot.slot_id}  "
            f"{_money(assessment.money_at_stake)}  "
            f"{assessment.severity.value}  "
            f"{_action_text(assessment)}  "
            f"{assessment.booking.status.value}"
        )

    lines.append("")
    lines.append("WHAT TO DO")
    for assessment in _by_severity(assessments):
        if assessment.action is Action.ALREADY_FILLED:
            continue
        lines.append(f"  {assessment.slot.slot_id}")
        lines.append(f"    {_action_text(assessment).capitalize()}.")
        lines.append(f"      {assessment.reason_text}")
        lines.append(f"      WHAT TO DO        {assessment.action_text}")

    lines.append("")
    lines.append("THE CHRONIC NO-SHOWS")
    for assessment in patient_assessments:
        if not assessment.chronic:
            continue
        lines.append(f"  {assessment.patient.patient_id}")
        lines.append(
            f"    no-shows          {assessment.no_shows_in_window} of "
            f"{assessment.bookings_in_window} bookings in the window"
        )
        lines.append(f"    deposit           {_money(assessment.deposit_amount)}")
        lines.append(f"    worth             {_money(assessment.deposit_value)}")
        lines.append(f"      {assessment.reason_text}")
        lines.append(f"      WHAT TO DO        {assessment.action_text}")

    lines.append("")
    lines.append("WHAT THE EMPTY SLOTS MEAN")
    for status in BookingStatus:
        lines.append(f"  {status.value:<28} {_STATUS_MEANINGS[status]}")

    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.append("  critical     a lot of money went out of this slot")
    lines.append("  high         a meaningful amount went out of this slot")
    lines.append("  medium       worth working towards")
    lines.append("  low          worth knowing, not worth the work")
    lines.append("  none         nothing was lost here")

    return "\n".join(lines)


def render_slot(assessment: SlotAssessment, policy: Policy) -> list[str]:
    """One slot's block."""
    slot = assessment.slot
    lines: list[str] = [f"  {slot.slot_id}"]
    lines.append(f"    patient         {assessment.patient_id}")
    lines.append(f"    clinician       {slot.clinician_id}")
    lines.append(f"    starts          {slot.start.isoformat()}")
    lines.append(f"    appointment     {slot.appointment_type}")
    lines.append(f"    booked on       {assessment.booking.booked_on.isoformat()}")
    lines.append(f"    what happened   {assessment.booking.status.name}")
    lines.append(f"    slot cost       {_money(assessment.slot_cost)}")
    lines.append(f"    fee not taken   {_money(assessment.fee_loss)}")
    lines.append(f"    money at stake  {_money(assessment.money_at_stake)}")
    if assessment.backfill_patient_id is not None:
        lines.append(
            f"    waiting list    {assessment.backfill_patient_id} can take it"
        )
    elif assessment.no_waitlist_reason:
        lines.append(f"    waiting list    {assessment.no_waitlist_reason}")
    else:
        # Every branch that can leave a slot empty says why the
        # waiting list could not take it, so this should not be
        # reached. If it ever is, the report says what it actually
        # knows rather than guessing at a reason.
        lines.append("    waiting list    the tool did not say why this slot could not be filled")
    lines.append(
        f"    a call is worth  {_money(assessment.recovery_value)} and costs "
        f"{_money(assessment.recovery_cost)}"
    )
    lines.append(f"    verdict         {_action_text(assessment)}")
    lines.append(f"      {assessment.reason_text}")
    lines.append(f"      WHAT TO DO        {assessment.action_text}")
    return lines


def render_slots(
    assessments: tuple[SlotAssessment, ...],
    policy: Policy,
) -> str:
    """Every slot's block."""
    lines: list[str] = ["THE SLOTS"]
    for assessment in _by_severity(assessments):
        lines.append("")
        lines.extend(render_slot(assessment, policy))
    return "\n".join(lines)


def render_report(
    assessments: tuple[SlotAssessment, ...],
    patient_assessments: tuple[PatientAssessment, ...],
    policy: Policy,
) -> str:
    """The whole page."""
    parts = [
        render_book(assessments, patient_assessments),
        render_slots(assessments, policy),
    ]
    return "\n\n".join(parts)


#: What each kind of empty slot means.
_STATUS_MEANINGS = {
    BookingStatus.ATTENDED: "the patient came to the appointment",
    BookingStatus.NO_SHOW: "the patient did not turn up at all",
    BookingStatus.CANCELLED_BY_PATIENT: "the patient cancelled with notice",
    BookingStatus.CANCELLED_BY_CLINIC: "the clinic cancelled the appointment",
    BookingStatus.LATE_CANCELLATION: "the patient cancelled too late to refill it",
}
