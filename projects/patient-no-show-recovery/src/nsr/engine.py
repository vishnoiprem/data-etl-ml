"""The judgement.

Which empty slots cost the clinic money, which of them can be filled
from the waiting list, which patients are worth a deposit, and which
ones are not worth the effort of a phone call.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from nsr.model import (
    Action,
    Book,
    Booking,
    BookingStatus,
    Patient,
    PatientAssessment,
    Policy,
    Slot,
    SlotAssessment,
    SlotEvent,
    Severity,
    WaitlistEntry,
)

#: How long before the slot a waitlisted patient has to be offered it
#: for the offer to be worth making. This is the clinic's own rule, and
#: it comes from the policy.
_DEFAULT_LEAD_HOURS = 12.0


def _hours_between(start: datetime, end: datetime) -> float:
    """The number of hours from one moment to another."""
    return (end - start).total_seconds() / 3600.0


def _slot_hours(slot: Slot) -> float:
    """How long the slot is, in hours."""
    return slot.duration_minutes / 60.0


def _is_late_cancellation(booking: Booking, policy: Policy) -> bool:
    """Whether a cancellation came too late for the clinic to refill.

    A cancellation with enough notice is a slot the clinic can offer
    to somebody else, and a cost the clinic may not incur at all. A
    cancellation with less notice than the clinic's threshold is the
    same trouble as a no-show as far as the diary is concerned.
    """
    if booking.notice_hours is None:
        return True
    return booking.notice_hours < policy.late_cancellation_notice_hours


def _severity_for(amount: float, policy: Policy) -> Severity:
    """How much an empty slot is worth worrying about.

    The band is cut on the **money at stake**, on the same figure the
    row prints. This is worth being explicit about, because the
    no-show rate is the more obvious thing to band on and it is the
    wrong one.

    A rate is a fraction of the money by construction: it cannot
    exceed one, and a real clinic's rate is a small fraction of one.
    Band on that and a slot that costs the clinic four hundred pounds
    is no worse than one that costs it thirty, because they are both
    "three no-shows in ten" -- and the band would be measuring how
    often the clinic is unlucky rather than how much it is out of
    pocket. The reader's question is "how much money is this", so
    that is what the band has to be cut on.
    """
    if amount >= policy.critical_value:
        return Severity.CRITICAL
    if amount >= policy.high_value:
        return Severity.HIGH
    if amount >= policy.medium_value:
        return Severity.MEDIUM
    if amount > 0.0:
        return Severity.LOW
    return Severity.NONE


def _bookings_on_live_slots(book: Book, now: datetime) -> list[Booking]:
    """The bookings against slots in the diary being reviewed.

    This is the scope, and nothing more. It does not decide which of
    these bookings left a slot empty: that is the judgement, and it
    belongs in one place so that the two cannot drift apart.

    Only slots in the diary being reviewed are in scope. The clinic
    keeps its whole booking history in the same book, and a no-show
    from September is history, not an empty slot somebody can still
    chase. Counting it would put the same slot in the report several
    times over and inflate every total.
    """
    found: list[Booking] = []
    for booking in book.bookings:
        slot = book.slot(booking.slot_id)
        if slot is None:
            continue
        if slot.start < now:
            # A slot that has already gone by. It is history.
            continue
        found.append(booking)
    return found


def _waitlist_match(
    slot: Slot,
    book: Book,
    now: datetime,
    booking: Booking | None = None,
) -> str | None:
    """The waitlisted patient who can take this slot, if there is one.

    Three things have to be true. Somebody has to be waiting for this
    kind of appointment, the slot has to be far enough away that the
    offer is worth making -- a slot starting in an hour is not a slot
    a clinic can fill from a list, however long that list is -- and
    the patient must not be the one who let the slot go in the first
    place.

    That last condition is the important one. A patient who no-showed
    a booking cannot be the person who backfills that same booking's
    slot: they were offered it, they did not turn up, and offering it
    to them again is not filling it, it is booking the same loss twice.
    The clinic would see through that immediately.

    The exclusion is scoped to **this slot**, not to the patient. A
    patient who let one slot go may well be on the waiting list for a
    different kind of appointment, and the clinic would be glad to
    offer them that one. So the rule is "not this patient for this
    slot", and the same patient stays on the list for everything else.

    A slot with no match is not recoverable, and the report has to say
    so, because the whole point of the chasing money is that it is
    money somebody can actually get.
    """
    if not _is_fillable_in_time(slot, book, now):
        return None

    for entry in book.waitlist:
        if booking is not None and entry.patient_id == booking.patient_id:
            # The patient who let this slot go cannot fill it.
            continue
        if entry.wanted_appointment_type != slot.appointment_type:
            continue
        if not entry.willing_short_notice:
            continue
        return entry.patient_id
    return None


def _is_fillable_in_time(slot: Slot, book: Book, now: datetime) -> bool:
    """Whether the slot is far enough away to be worth offering.

    A slot starting tomorrow morning cannot be filled from a list,
    however long the list is: there is no time to ring anybody and
    get an answer before the patient arrives.
    """
    lead_hours = book.policy.backfill_lead_time_hours
    return _hours_between(now, slot.start) >= lead_hours


def _why_no_waitlist(slot: Slot, book: Book, now: datetime) -> str:
    """Why the waiting list could not take this slot.

    The two reasons are different and the reader needs to know which
    one applies. "Nobody is waiting for a surgical appointment" is a
    fact about the clinic. "The slot is too close to fill" is a fact
    about the clock, and it is a problem the clinic can fix by
    running the waiting list earlier.

    The phrase is written to start a sentence, so it is capitalised
    and it reads as a clause rather than as a note.
    """
    if not _is_fillable_in_time(slot, book, now):
        hours = _hours_between(now, slot.start)
        return (
            f"The slot starts in {hours:.0f} hours, which is too close to "
            f"fill for an offer to be worth making"
        )
    return (
        f"Nobody on the waiting list is waiting for a "
        f"{slot.appointment_type} appointment"
    )


def _slot_costs(slot: Slot, clinician_hour_rate: float, policy: Policy) -> float:
    """What an empty slot costs the clinic.

    It is the clinician's time that was paid for and not used, and the
    overhead the slot still carries. The slot's own clock is not the
    cost: the clinic does not lose money because the clock ran.
    """
    return clinician_hour_rate * _slot_hours(slot)


def _clinician_hour_rate(book: Book, slot: Slot) -> float:
    """What the clinic pays the clinician for an hour.

    The clinician's own rate is the number to use where the clinic has
    one, because that is what the empty slot actually cost: a
    cardiology session and a physiotherapy session do not cost the
    clinic the same, and a single flat rate would say they did.

    The policy's rate is the fallback for a slot whose clinician the
    clinic has no rate for -- a locum, or a session booked in before
    the rate was agreed.
    """
    clinician = book.clinician(slot.clinician_id)
    if clinician is not None and clinician.session_cost_per_hour > 0.0:
        return clinician.session_cost_per_hour
    return book.policy.slot_cost_per_hour


def assess_slot(
    booking: Booking,
    book: Book,
    now: datetime,
) -> SlotAssessment | None:
    """Work out what one empty slot cost and what to do about it.

    Returns ``None`` where the booking did not leave the slot empty
    through the patient's fault -- an attended appointment, a
    cancellation the clinic made, or a cancellation with enough notice
    for the slot to have been refilled.
    """
    slot = book.slot(booking.slot_id)
    if slot is None:
        return None

    policy = book.policy

    # A cancellation the clinic made is nobody's fault and there is
    # nothing to chase. It is not a patient no-show, so it must not
    # appear in the no-show totals at all.
    if booking.status is BookingStatus.CANCELLED_BY_CLINIC:
        return None

    # A proper cancellation with enough notice is not an empty slot
    # either: the clinic could have offered the slot to somebody else,
    # and that is a different failure from a patient not turning up.
    if booking.status is BookingStatus.CANCELLED_BY_PATIENT:
        if not _is_late_cancellation(booking, policy):
            return None

    # An attended appointment. The patient came, the fee was collected,
    # and nothing is empty.
    if booking.status is BookingStatus.ATTENDED:
        return None

    hour_rate = _clinician_hour_rate(book, slot)
    slot_cost = _slot_costs(slot, hour_rate, policy)
    fee_loss = policy.fee_per_minute * slot.duration_minutes

    # The no-show fee the clinic may actually collect on this booking.
    #
    # A fee charged is not money in the bank. A share of the fees the
    # clinic charges for missed appointments is never paid, so the
    # money the fee brings in is the fee times the share that is
    # collected. This is money already on its way, so it comes off the
    # loss; it is not a recovery the clinic still has to work for.
    #
    # It is charged only on a genuine no-show. A cancellation, however
    # late, is not a missed appointment, so no fee is charged on it.
    if booking.status is BookingStatus.NO_SHOW:
        fee_collected = policy.no_show_fee * policy.fee_collection_rate
    else:
        fee_collected = 0.0

    match = _waitlist_match(slot, book, now, booking)

    # What a recovery call brings back is the appointment fee, because
    # the patient turning up is what collects the fee. The slot cost
    # is already spent: the clinician was paid whether the patient came
    # or not, so a call cannot get it back. Counting the slot cost as
    # recoverable would promise the clinic money it can never have.
    recovery_value = fee_loss
    recovery_cost = policy.recovery_call_cost

    # A patient who is on the waiting list and does not turn up is a
    # different case from one who simply forgot. The clinic offered
    # them a slot that somebody else could have had, and they left it
    # empty. Chasing them for the fee is not the point: the point is
    # that they should not be offered a slot without a deposit.
    #
    # This is why the waiting-list match above leaves the no-showing
    # patient out. If it did not, the patient who let the slot go
    # would be booked as the person who filled it, and the clinic
    # would be told it had lost nothing when it had lost a whole
    # appointment.
    no_show_patient = book.patient(booking.patient_id)
    waitlisted_no_show = (
        no_show_patient is not None
        and no_show_patient.on_waitlist
        and booking.status is BookingStatus.NO_SHOW
    )
    if match is None and waitlisted_no_show:
        return SlotAssessment(
            slot=slot,
            booking=booking,
            patient_id=booking.patient_id,
            event=SlotEvent.LOST,
            slot_cost=slot_cost,
            fee_loss=fee_loss,
            fee_collected=fee_collected,
            backfill_patient_id=None,
            no_waitlist_reason=(
                f"{booking.patient_id} was on the waiting list and was "
                f"offered this slot, and did not turn up, so the slot was "
                f"taken off the list and left empty"
            ),
            recovery_value=recovery_value,
            recovery_cost=recovery_cost,
            action=Action.SEND_REMINDER,
            reason_text=(
                f"{booking.patient_id} is on the waiting list and was "
                f"offered this slot, and did not turn up. A slot taken "
                f"off the waiting list and left empty is a slot another "
                f"patient could not have had."
            ),
            action_text=(
                f"Ask {booking.patient_id} for a deposit before the next "
                f"slot is offered to them, and confirm by text on the "
                f"day."
            ),
            severity=_severity_for(
                slot_cost + fee_loss - fee_collected, policy
            ),
        )

    if match is not None:
        # Somebody was waiting and could take it. The loss is
        # recovered, so the slot must not also be reported as a
        # recoverable opportunity -- that would count the same money
        # twice, once as recovered and once as still on the table.
        #
        # Where the patient who let the slot go was themselves on the
        # waiting list, the slot is still fillable but the clinic has
        # a second problem to say out loud: this patient took a slot
        # off the list and did not turn up for it, so the next one
        # they are offered needs a deposit.
        if waitlisted_no_show:
            reason_text = (
                f"{match} was on the waiting list for a "
                f"{slot.appointment_type} appointment and can take this "
                f"slot, so the slot can still be filled. But "
                f"{booking.patient_id} was on the waiting list too, was "
                f"offered this slot and did not turn up."
            )
            action_text = (
                f"Offer this slot to {match} and confirm the booking. "
                f"Ask {booking.patient_id} for a deposit before the next "
                f"slot is offered to them."
            )
        else:
            reason_text = (
                f"{match} was on the waiting list for a "
                f"{slot.appointment_type} appointment and can take this "
                f"slot. The slot was filled, so nothing was lost."
            )
            action_text = (
                f"Offer this slot to {match} and confirm the booking. "
                f"Nothing was lost here."
            )
        return SlotAssessment(
            slot=slot,
            booking=booking,
            patient_id=booking.patient_id,
            event=SlotEvent.BACKFILLED,
            slot_cost=slot_cost,
            fee_loss=fee_loss,
            fee_collected=fee_collected,
            backfill_patient_id=match,
            backfill_probability=policy.backfill_rate,
            recovery_value=0.0,
            recovery_cost=0.0,
            action=Action.ALREADY_FILLED,
            reason_text=reason_text,
            action_text=action_text,
            severity=_severity_for(0.0, policy),
        )

    # No waitlist match. The slot cannot be filled, so the money is
    # gone -- but chasing it has to be worth the cost of chasing.
    if recovery_value <= recovery_cost:
        # The call costs more than it recovers. Reporting a net
        # positive here would be reporting a number the clinic cannot
        # make by making the call.
        return SlotAssessment(
            slot=slot,
            booking=booking,
            patient_id=booking.patient_id,
            event=SlotEvent.LOST,
            slot_cost=slot_cost,
            fee_loss=fee_loss,
            fee_collected=fee_collected,
            backfill_patient_id=None,
            no_waitlist_reason=_why_no_waitlist(slot, book, now),
            recovery_value=recovery_value,
            recovery_cost=recovery_cost,
            action=Action.LEAVE_ALONE,
            reason_text=(
                f"A recovery call brings back {recovery_value:,.2f} of fee "
                f"and costs {recovery_cost:,.2f}. Chasing this patient "
                f"costs more than it recovers, so there is nothing to win "
                f"here."
            ),
            action_text=(
                f"Leave this one alone. A recovery call would cost more "
                f"than it recovers."
            ),
            severity=_severity_for(
                slot_cost + fee_loss - fee_collected, policy
            ),
        )

    # The slot is worth more than the call costs, and nobody on the
    # waiting list can take it. Chase the patient.
    return SlotAssessment(
        slot=slot,
        booking=booking,
        patient_id=booking.patient_id,
        event=SlotEvent.LOST,
        slot_cost=slot_cost,
        fee_loss=fee_loss,
        fee_collected=fee_collected,
        backfill_patient_id=None,
        no_waitlist_reason=_why_no_waitlist(slot, book, now),
        recovery_value=recovery_value,
        recovery_cost=recovery_cost,
        action=Action.CHASE_PATIENT,
        reason_text=(
            f"A recovery call brings back {recovery_value:,.2f} of fee and "
            f"costs {recovery_cost:,.2f}. {_why_no_waitlist(slot, book, now)}, "
            f"so the slot cannot be filled and the only way to get the "
            f"patient in is to chase them."
        ),
        action_text=(
            f"Call {booking.patient_id} and ask them to take the slot, or "
            f"send a reminder for the next one."
        ),
        severity=_severity_for(
            slot_cost + fee_loss - fee_collected, policy
        ),
    )


def assess(book: Book, now: datetime | None = None) -> tuple[SlotAssessment, ...]:
    """Work out what every empty slot on the book cost."""
    policy = book.policy
    if now is None:
        if policy.as_at is None:
            raise ValueError(
                "the book has no as-at date, so the tool cannot tell what "
                "is in the future; set one on the policy"
            )
        now = datetime.combine(policy.as_at, datetime.min.time())

    assessments: list[SlotAssessment] = []
    for booking in _bookings_on_live_slots(book, now):
        assessment = assess_slot(booking, book, now)
        if assessment is not None:
            assessments.append(assessment)
    return tuple(assessments)


def _bookings_in_window(
    patient: Patient,
    book: Book,
    now: datetime,
    window_days: int,
) -> tuple[Booking, ...]:
    """The patient's bookings inside the measurement window.

    The window is the point. A patient with three no-shows in two
    hundred bookings is not a chronic no-show; a patient with three
    no-shows in five bookings is. Measuring over all time cannot tell
    those two apart, so the history is measured over a stated window
    and the report says which window.
    """
    cutoff = now.date() - timedelta(days=window_days)
    return tuple(
        booking
        for booking in book.bookings
        if booking.patient_id == patient.patient_id
        and booking.booked_on >= cutoff
        and booking.booked_on <= now.date()
    )


def _patient_slots_in_window(
    patient: Patient,
    book: Book,
    now: datetime,
) -> list[tuple[Slot, Booking]]:
    """The patient's bookings in the window, with the slot each was for.

    The slot is needed because the appointment fee depends on how long
    the appointment was, and two bookings by the same patient can be
    for very different lengths of time.
    """
    policy = book.policy
    cutoff = now.date() - timedelta(days=policy.history_window_days)
    found: list[tuple[Slot, Booking]] = []
    for booking in book.bookings:
        if booking.patient_id != patient.patient_id:
            continue
        if booking.booked_on < cutoff or booking.booked_on > now.date():
            continue
        slot = book.slot(booking.slot_id)
        if slot is None:
            continue
        found.append((slot, booking))
    return found


def assess_patient(
    patient: Patient,
    book: Book,
    now: datetime,
) -> PatientAssessment:
    """Work out whether a patient is a chronic no-show, and what a
    deposit would be worth.
    """
    policy = book.policy
    bookings = _bookings_in_window(patient, book, now, policy.history_window_days)
    no_shows = sum(
        1
        for booking in bookings if booking.status is BookingStatus.NO_SHOW
    )
    total = len(bookings)

    if total < policy.minimum_bookings_for_rate:
        # Too few bookings in the window for a rate to mean anything.
        # A rate worked out from two bookings is not a rate.
        return PatientAssessment(
            patient=patient,
            bookings_in_window=total,
            no_shows_in_window=no_shows,
            no_show_rate=None,
            chronic=False,
            reason_text=(
                f"{patient.patient_id} has made {total} bookings in the "
                f"last {policy.history_window_days} days. That is fewer "
                f"than the {policy.minimum_bookings_for_rate} needed for "
                f"a no-show rate to mean anything, so no rate is worked "
                f"out and no deposit is asked for."
            ),
            action_text=(
                f"Send {patient.patient_id} a reminder before their next "
                f"appointment. There is not enough history to ask for a "
                f"deposit."
            ),
        )

    rate = no_shows / total
    if rate < policy.chronic_no_show_rate:
        return PatientAssessment(
            patient=patient,
            bookings_in_window=total,
            no_shows_in_window=no_shows,
            no_show_rate=rate,
            chronic=False,
            reason_text=(
                f"{patient.patient_id} has missed {no_shows} of {total} "
                f"bookings in the last {policy.history_window_days} days, "
                f"which is a rate of {rate:.0%}. That is below the "
                f"{policy.chronic_no_show_rate:.0%} at which a patient "
                f"is treated as a chronic no-show."
            ),
            action_text=(
                f"Send {patient.patient_id} a reminder before their next "
                f"appointment. They are not a chronic no-show."
            ),
        )

    # A chronic no-show. What is the deposit worth?
    #
    # A deposit is not the whole fee. It is the share of the
    # appointment fee the clinic holds back, and a deposit does not
    # stop every no-show -- it stops the share the policy says it
    # stops. The money is what it saves on the no-shows that do not
    # happen any more, not the fee times the no-shows.
    #
    # The fee is worked out from the patient's own no-showed
    # appointments, because a deposit is taken against the appointment
    # the patient is actually going to book. A patient whose no-shows
    # were all twenty-minute slots owes a fifth of what one whose
    # no-shows were all hour-long slots owes.
    no_show_fees = [
        policy.fee_per_minute * slot.duration_minutes
        for slot, booking in _patient_slots_in_window(patient, book, now)
        if booking.status is BookingStatus.NO_SHOW
    ]
    if no_show_fees:
        average_fee = sum(no_show_fees) / len(no_show_fees)
    else:
        average_fee = policy.fee_per_minute * 30.0

    avoided_no_shows = no_shows * policy.deposit_effectiveness
    deposit_amount = average_fee * policy.deposit_percentage
    deposit_value = avoided_no_shows * deposit_amount

    return PatientAssessment(
        patient=patient,
        bookings_in_window=total,
        no_shows_in_window=no_shows,
        no_show_rate=rate,
        chronic=True,
        deposit_value=deposit_value,
        deposit_amount=deposit_amount,
        deposit_already_required=patient.deposit_previously_required,
        reason_text=(
            f"{patient.patient_id} has missed {no_shows} of {total} "
            f"bookings in the last {policy.history_window_days} days, "
            f"which is a rate of {rate:.0%}. That is at or above the "
            f"{policy.chronic_no_show_rate:.0%} at which a patient is "
            f"treated as a chronic no-show."
        ),
        action_text=(
            f"Ask {patient.patient_id} for a deposit of "
            f"{deposit_amount:,.2f} on their next booking. On the "
            f"no-shows they have caused in the last "
            f"{policy.history_window_days} days that is worth "
            f"{deposit_value:,.2f}."
        ),
    )


def assess_patients(
    book: Book,
    now: datetime | None = None,
) -> tuple[PatientAssessment, ...]:
    """Work out what every patient on the book is worth chasing for."""
    policy = book.policy
    if now is None:
        if policy.as_at is None:
            raise ValueError(
                "the book has no as-at date, so the tool cannot tell what "
                "is in the future; set one on the policy"
            )
        now = datetime.combine(policy.as_at, datetime.min.time())

    return tuple(
        assess_patient(patient, book, now) for patient in book.patients
    )


def _lost_slots(
    assessments: tuple[SlotAssessment, ...],
) -> tuple[SlotAssessment, ...]:
    """The slots the clinic actually lost.

    A slot somebody on the waiting list took was not lost. Counting
    it as lost would count the same money twice: once as money gone
    and once as money recovered.
    """
    return tuple(
        assessment
        for assessment in assessments
        if assessment.event is SlotEvent.LOST
    )


def total_slot_loss(assessments: tuple[SlotAssessment, ...]) -> float:
    """What the empty slots cost the clinic.

    This covers the slots that were actually lost -- the ones nobody
    filled. A slot that was refilled cost nothing.
    """
    return sum(assessment.money_at_stake for assessment in _lost_slots(assessments))


def total_recoverable(assessments: tuple[SlotAssessment, ...]) -> float:
    """What the clinic can get back by chasing.

    This is limited to the slots that can actually be recovered. A slot
    with nobody waiting for its kind of appointment cannot be filled,
    so the money in it is not recoverable by offering it to the
    waiting list -- and a recovery call that costs more than the slot
    is worth is not worth making either.

    It is what chasing the patient brings back, net of what the calls
    cost. Chasing recovers the appointment fee, because the patient
    turning up is what collects the fee; the slot cost is already
    spent and no call can get it back. Reporting the whole money at
    stake here would promise the clinic money it cannot get.
    """
    return sum(
        assessment.recovery_value - assessment.recovery_cost
        for assessment in assessments
        if assessment.action is Action.CHASE_PATIENT
    )


def total_backfilled(assessments: tuple[SlotAssessment, ...]) -> float:
    """What the waiting list is expected to save.

    An offer to somebody on the waiting list is not a certainty: not
    everybody on a list answers the phone. So this is the money the
    clinic can expect to save, which is the money at stake on the slot
    times the share of offers that are taken, and not the full value of
    the slot. Reporting the full value would be promising the clinic
    money it is not going to get.
    """
    return sum(
        (assessment.slot_cost + assessment.fee_loss - assessment.fee_collected)
        * assessment.backfill_probability
        for assessment in assessments
        if assessment.event is SlotEvent.BACKFILLED
    )


def total_deposit_value(
    assessments: tuple[PatientAssessment, ...],
) -> float:
    """What a deposit from every chronic no-show would be worth."""
    return sum(
        assessment.deposit_value
        for assessment in assessments
        if assessment.chronic and not assessment.deposit_already_required
    )


def worst_severity(assessments: tuple[SlotAssessment, ...]) -> Severity:
    """The worst severity on the book."""
    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    if not assessments:
        return Severity.NONE
    return min((assessment.severity for assessment in assessments), key=order.get)


def lost_slot_count(assessments: tuple[SlotAssessment, ...]) -> int:
    """How many slots were actually lost."""
    return len(_lost_slots(assessments))


def backfilled_slot_count(assessments: tuple[SlotAssessment, ...]) -> int:
    """How many slots the waiting list filled."""
    return sum(
        1
        for assessment in assessments
        if assessment.event is SlotEvent.BACKFILLED
    )


def chaseable_slot_count(assessments: tuple[SlotAssessment, ...]) -> int:
    """How many slots are worth chasing."""
    return sum(
        1 for assessment in assessments if assessment.action is Action.CHASE_PATIENT
    )


def chronic_patient_count(assessments: tuple[PatientAssessment, ...]) -> int:
    """How many patients are chronic no-shows."""
    return sum(1 for assessment in assessments if assessment.chronic)


def no_show_counts(
    assessments: tuple[SlotAssessment, ...],
) -> dict[str, int]:
    """How many of each kind of empty slot there are on the book."""
    counts: dict[str, int] = {}
    for assessment in assessments:
        key = assessment.booking.status.value
        counts[key] = counts.get(key, 0) + 1
    return counts
