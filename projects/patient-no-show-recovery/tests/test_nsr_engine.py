"""The judgement.

Every test here pins a rule the tool has to keep. The ones that look
fussy are fussy on purpose: each of them was a defect that got
through, and each of them is written so that it fails if the defect
comes back.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

import pytest

from nsr import (
    Action,
    Book,
    Booking,
    BookingStatus,
    Clinician,
    Patient,
    Policy,
    Slot,
    SlotEvent,
    Severity,
    WaitlistEntry,
    assess,
    assess_patient,
    assess_patients,
    assess_slot,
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

#: The moment the clinic reviews its diary. Every test works against
#: this date and never against the day the test happens to be run.
NOW = datetime(2025, 12, 1, 9, 0)

#: The clinic's own policy, with whatever a test wants changed.
POLICY = Policy(
    slot_cost_per_hour=90.0,
    late_cancellation_notice_hours=24.0,
    backfill_lead_time_hours=12.0,
    backfill_rate=0.8,
    fee_collection_rate=0.7,
    no_show_fee=35.0,
    fee_per_minute=2.0,
    recovery_call_cost=25.0,
    deposit_effectiveness=0.6,
    history_window_days=180,
    minimum_bookings_for_rate=5,
    chronic_no_show_rate=0.3,
    deposit_percentage=0.5,
    critical_value=400.0,
    high_value=200.0,
    medium_value=75.0,
    as_at=date(2025, 12, 1),
)


def policy(**overrides: object) -> Policy:
    """The policy, with whatever the test wants changed."""
    return Policy(**overrides)


def make_slot(
    slot_id: str = "SL-0001",
    clinician_id: str = "CL-01",
    start: datetime | None = None,
    duration: int = 30,
    appointment_type: str = "cardiology_review",
) -> Slot:
    """A slot in the diary."""
    return Slot(
        slot_id=slot_id,
        clinician_id=clinician_id,
        start=start if start is not None else NOW + timedelta(days=3),
        duration_minutes=duration,
        appointment_type=appointment_type,
    )


def make_booking(
    booking_id: str = "BK-0001",
    slot_id: str = "SL-0001",
    patient_id: str = "PT-1001",
    status: BookingStatus = BookingStatus.NO_SHOW,
    booked_on: date | None = None,
    notice_hours: float | None = None,
    booked_appointment_type: str = "cardiology_review",
) -> Booking:
    """A booking the tests can vary."""
    return Booking(
        booking_id=booking_id,
        slot_id=slot_id,
        patient_id=patient_id,
        booked_on=booked_on if booked_on is not None else date(2025, 11, 3),
        booked_appointment_type=booked_appointment_type,
        status=status,
        notice_hours=notice_hours,
    )


def make_patient(
    patient_id: str = "PT-1001",
    no_show_count: int = 0,
    cancellation_count: int = 0,
    total_bookings: int = 1,
    on_waitlist: bool = False,
    deposit_previously_required: bool = False,
) -> Patient:
    """A patient the tests can vary."""
    return Patient(
        patient_id=patient_id,
        no_show_count=no_show_count,
        cancellation_count=cancellation_count,
        total_bookings=total_bookings,
        on_waitlist=on_waitlist,
        deposit_previously_required=deposit_previously_required,
    )


def make_book(
    slots: tuple[Slot, ...] = (),
    bookings: tuple[Booking, ...] = (),
    patients: tuple[Patient, ...] = (),
    waitlist: tuple[WaitlistEntry, ...] = (),
    clinicians: tuple[Clinician, ...] = (),
    book_policy: Policy | None = None,
) -> Book:
    """A book the tests can vary."""
    return Book(
        clinicians=clinicians,
        slots=slots,
        bookings=bookings,
        patients=patients,
        waitlist=waitlist,
        policy=book_policy if book_policy is not None else POLICY,
    )


def one_slot_book(
    slot: Slot | None = None,
    booking: Booking | None = None,
    waitlist: tuple[WaitlistEntry, ...] = (),
    patients: tuple[Patient, ...] = (),
    clinicians: tuple[Clinician, ...] = (),
    book_policy: Policy | None = None,
) -> Book:
    """A book with one slot and one booking on it."""
    the_slot = slot if slot is not None else make_slot()
    the_booking = booking if booking is not None else make_booking()
    return make_book(
        slots=(the_slot,),
        bookings=(the_booking,),
        patients=patients,
        waitlist=waitlist,
        clinicians=clinicians,
        book_policy=book_policy,
    )


class TestWhatCountsAsAnEmptySlot:
    """Which bookings left a slot empty."""

    def test_a_no_show_is_an_empty_slot(self):
        book = one_slot_book()
        assessments = assess(book, NOW)
        assert len(assessments) == 1
        assert assessments[0].booking.status is BookingStatus.NO_SHOW

    def test_an_attended_appointment_is_not_an_empty_slot(self):
        """Nothing was lost. There is nothing to recover."""
        book = one_slot_book(
            booking=make_booking(status=BookingStatus.ATTENDED)
        )
        assert assess(book, NOW) == ()

    def test_a_cancellation_by_the_clinic_is_not_a_patient_no_show(self):
        """The clinic cancelled. It is nobody's fault.

        Counting this against the patient would put the clinic's own
        cancellations into the patient's no-show rate, and the
        patient's record would say something untrue.
        """
        book = one_slot_book(
            booking=make_booking(
                status=BookingStatus.CANCELLED_BY_CLINIC, notice_hours=48.0
            )
        )
        assert assess(book, NOW) == ()

    def test_a_cancellation_with_enough_notice_is_not_an_empty_slot(self):
        """The clinic could have refilled it. That is not a no-show.

        A cancellation with notice is a slot somebody else could have
        had, and a cost the clinic may not incur at all. Treating it
        the same as a no-show inflates every number in the report.
        """
        book = one_slot_book(
            booking=make_booking(
                status=BookingStatus.CANCELLED_BY_PATIENT, notice_hours=48.0
            )
        )
        assert assess(book, NOW) == ()

    def test_a_cancellation_with_too_little_notice_is_an_empty_slot(self):
        """Too late to refill it, so the clinic was stuck with it."""
        book = one_slot_book(
            booking=make_booking(
                status=BookingStatus.CANCELLED_BY_PATIENT, notice_hours=2.0
            )
        )
        assessments = assess(book, NOW)
        assert len(assessments) == 1

    def test_a_late_cancellation_is_an_empty_slot(self):
        book = one_slot_book(
            booking=make_booking(
                status=BookingStatus.LATE_CANCELLATION, notice_hours=2.0
            )
        )
        assessments = assess(book, NOW)
        assert len(assessments) == 1
        assert assessments[0].booking.status is BookingStatus.LATE_CANCELLATION

    def test_the_notice_threshold_is_the_policys(self):
        """The threshold is the number of hours the clinic sets.

        Two hours' notice is not enough, so the slot is the clinic's
        problem. Exactly the clinic's threshold is enough, so the
        patient has done what the clinic asked and the slot could
        have been refilled. A threshold that was not the policy's own
        would get one of those two wrong.
        """
        too_late = one_slot_book(
            booking=make_booking(
                status=BookingStatus.CANCELLED_BY_PATIENT, notice_hours=2.0
            )
        )
        assert len(assess(too_late, NOW)) == 1

        just_in_time = one_slot_book(
            booking=make_booking(
                status=BookingStatus.CANCELLED_BY_PATIENT, notice_hours=24.0
            )
        )
        assert assess(just_in_time, NOW) == ()

    def test_a_slot_that_has_already_gone_by_is_history_not_an_empty_slot(self):
        """The clinic's whole booking history is in the same book.

        A no-show from September is not an empty slot somebody can
        still chase, and counting it would put the same slot in the
        report several times over.
        """
        past = make_slot(slot_id="HS-0001", start=NOW - timedelta(days=30))
        book = one_slot_book(slot=past, booking=make_booking(slot_id="HS-0001"))
        assert assess(book, NOW) == ()

    def test_a_booking_with_no_slot_is_ignored(self):
        """The booking refers to a slot the clinic does not have."""
        book = make_book(
            slots=(),
            bookings=(make_booking(slot_id="SL-NOT-HERE"),),
        )
        assert assess(book, NOW) == ()


class TestTheWaitlist:
    """Filling an empty slot from the waiting list."""

    def test_a_slot_with_a_waitlist_match_is_filled(self):
        slot = make_slot(appointment_type="cardiology_review")
        book = one_slot_book(
            slot=slot,
            waitlist=(
                WaitlistEntry(
                    patient_id="PT-2001",
                    wanted_appointment_type="cardiology_review",
                    willing_short_notice=True,
                ),
            ),
        )
        assessments = assess(book, NOW)
        assert len(assessments) == 1
        assert assessments[0].event is SlotEvent.BACKFILLED
        assert assessments[0].backfill_patient_id == "PT-2001"

    def test_a_slot_with_no_waitlist_match_is_not_filled(self):
        """Nobody is waiting for this kind of appointment.

        A slot with no match must not be reported as recoverable,
        however much money it is worth.
        """
        slot = make_slot(appointment_type="skin_consultation")
        book = one_slot_book(
            slot=slot,
            waitlist=(
                WaitlistEntry(
                    patient_id="PT-2001",
                    wanted_appointment_type="cardiology_review",
                    willing_short_notice=True,
                ),
            ),
        )
        assessments = assess(book, NOW)
        assert assessments[0].event is SlotEvent.LOST
        assert assessments[0].backfill_patient_id is None
        assert assessments[0].recoverable is False

    def test_a_waitlisted_patient_who_will_not_take_short_notice_is_no_match(self):
        slot = make_slot(appointment_type="cardiology_review")
        book = one_slot_book(
            slot=slot,
            waitlist=(
                WaitlistEntry(
                    patient_id="PT-2001",
                    wanted_appointment_type="cardiology_review",
                    willing_short_notice=False,
                ),
            ),
        )
        assessments = assess(book, NOW)
        assert assessments[0].backfill_patient_id is None

    def test_a_slot_too_close_to_the_day_cannot_be_filled(self):
        """It starts tomorrow morning. There is no time to offer it.

        A slot that is too late to fill is not a recoverable slot, even
        though somebody on the waiting list wants that kind of
        appointment.
        """
        slot = make_slot(
            start=NOW + timedelta(hours=6), appointment_type="cardiology_review"
        )
        book = one_slot_book(
            slot=slot,
            waitlist=(
                WaitlistEntry(
                    patient_id="PT-2001",
                    wanted_appointment_type="cardiology_review",
                    willing_short_notice=True,
                ),
            ),
        )
        assessments = assess(book, NOW)
        assert assessments[0].backfill_patient_id is None

    def test_a_slot_just_inside_the_lead_time_can_be_filled(self):
        slot = make_slot(
            start=NOW + timedelta(hours=13), appointment_type="cardiology_review"
        )
        book = one_slot_book(
            slot=slot,
            waitlist=(
                WaitlistEntry(
                    patient_id="PT-2001",
                    wanted_appointment_type="cardiology_review",
                    willing_short_notice=True,
                ),
            ),
        )
        assessments = assess(book, NOW)
        assert assessments[0].backfill_patient_id == "PT-2001"

    def test_the_patient_who_no_showed_cannot_fill_the_slot_they_no_showed(self):
        """The clinic cannot fill a slot with the patient who let it go.

        This is the defect this test is here for. The patient was on
        the waiting list for this kind of appointment and was offered
        the slot. They did not turn up. If the waiting-list match
        counts them as the person who filled the slot, the tool tells
        the clinic the slot cost nothing and that the waiting list
        saved money, when in truth the clinic has lost a whole
        appointment and the slot is still sitting there empty.

        The fixture puts the no-showing patient at the head of the
        waiting list, so the old code finds them first and books them
        as the backfill.
        """
        slot = make_slot(duration=60, appointment_type="physio_review")
        book = one_slot_book(
            slot=slot,
            booking=make_booking(patient_id="PT-1001"),
            patients=(make_patient(patient_id="PT-1001", on_waitlist=True),),
            waitlist=(
                WaitlistEntry(
                    patient_id="PT-1001",
                    wanted_appointment_type="physio_review",
                    willing_short_notice=True,
                ),
            ),
        )
        assessment = assess(book, NOW)[0]
        assert assessment.event is SlotEvent.LOST
        assert assessment.backfill_patient_id is None
        assert assessment.money_at_stake > 0.0
        assert total_slot_loss(assess(book, NOW)) == pytest.approx(
            assessment.money_at_stake
        )

    def test_another_waitlisted_patient_can_still_fill_the_slot(self):
        """The exclusion is about this patient, not about the list.

        Somebody else on the waiting list can take the slot, so the
        slot is not a loss. But the patient who did not turn up still
        needs a deposit before the next slot is offered to them, and
        the report has to say so.
        """
        slot = make_slot(duration=60, appointment_type="physio_review")
        book = one_slot_book(
            slot=slot,
            booking=make_booking(patient_id="PT-1001"),
            patients=(make_patient(patient_id="PT-1001", on_waitlist=True),),
            waitlist=(
                WaitlistEntry(
                    patient_id="PT-1001",
                    wanted_appointment_type="physio_review",
                    willing_short_notice=True,
                ),
                WaitlistEntry(
                    patient_id="PT-2001",
                    wanted_appointment_type="physio_review",
                    willing_short_notice=True,
                ),
            ),
        )
        assessment = assess(book, NOW)[0]
        assert assessment.event is SlotEvent.BACKFILLED
        assert assessment.backfill_patient_id == "PT-2001"
        assert "deposit" in assessment.action_text
        assert "PT-1001" in assessment.reason_text

    def test_the_no_showing_patient_is_still_on_the_list_for_other_slots(self):
        """The rule is scoped to the slot, not to the patient.

        A patient who let one appointment go may well be on the
        waiting list for a different kind of appointment, and the
        clinic would be glad to offer them that one. So the same
        patient must still be able to fill a slot they did not miss.

        The fixture gives PT-1001 a physio no-show of their own and
        then a dermatology slot that PT-2002 let go. PT-1001 is
        waiting for a dermatology review, so PT-1001 is the one who
        can take it.
        """
        physio_slot = make_slot(
            slot_id="SL-0001",
            duration=60,
            appointment_type="physio_review",
        )
        derm_slot = make_slot(
            slot_id="SL-0002",
            duration=60,
            appointment_type="dermatology_review",
        )
        book = make_book(
            slots=(physio_slot, derm_slot),
            bookings=(
                make_booking(
                    booking_id="BK-0001",
                    slot_id="SL-0001",
                    patient_id="PT-1001",
                    booked_appointment_type="physio_review",
                ),
                make_booking(
                    booking_id="BK-0002",
                    slot_id="SL-0002",
                    patient_id="PT-2002",
                    booked_appointment_type="dermatology_review",
                ),
            ),
            patients=(
                make_patient(patient_id="PT-1001", on_waitlist=True),
                make_patient(patient_id="PT-2002"),
            ),
            waitlist=(
                WaitlistEntry(
                    patient_id="PT-1001",
                    wanted_appointment_type="dermatology_review",
                    willing_short_notice=True,
                ),
            ),
        )
        assessments = assess(book, NOW)
        by_slot = {a.slot.slot_id: a for a in assessments}

        # PT-1001 let the physio slot go, so that slot is lost.
        assert by_slot["SL-0001"].event is SlotEvent.LOST
        assert by_slot["SL-0001"].backfill_patient_id is None

        # PT-1001 is still on the list, and can take the dermatology
        # slot that PT-2002 let go.
        assert by_slot["SL-0002"].event is SlotEvent.BACKFILLED
        assert by_slot["SL-0002"].backfill_patient_id == "PT-1001"


class TestTheMoney:
    """What an empty slot costs."""

    def test_the_slot_cost_is_the_clinicians_time_and_the_overhead(self):
        """A thirty-minute slot at ninety an hour."""
        book = one_slot_book(slot=make_slot(duration=30))
        assessment = assess(book, NOW)[0]
        assert assessment.slot_cost == pytest.approx(45.0)

    def test_a_longer_slot_costs_more(self):
        short = assess(one_slot_book(slot=make_slot(duration=30)), NOW)[0]
        long = assess(one_slot_book(slot=make_slot(duration=60)), NOW)[0]
        assert long.slot_cost > short.slot_cost

    def test_the_clinicians_own_rate_is_what_the_slot_costs(self):
        """A cardiology session and a physiotherapy session do not cost
        the clinic the same.

        A single flat rate for every clinician would say they did, and
        would mis-price every slot in the clinic but one.
        """
        cardiologist = Clinician(
            clinician_id="CL-01",
            name="Dr Amara Osei",
            specialty="cardiology",
            appointment_duration_minutes=30,
            session_cost_per_hour=110.0,
        )
        physiotherapist = Clinician(
            clinician_id="CL-03",
            name="Dr Sofia Lindqvist",
            specialty="physiotherapy",
            appointment_duration_minutes=45,
            session_cost_per_hour=70.0,
        )
        card = assess(
            one_slot_book(
                slot=make_slot(clinician_id="CL-01", duration=60),
                clinicians=(cardiologist,),
            ),
            NOW,
        )[0]
        physio = assess(
            one_slot_book(
                slot=make_slot(clinician_id="CL-03", duration=60),
                clinicians=(physiotherapist,),
            ),
            NOW,
        )[0]
        assert card.slot_cost == pytest.approx(110.0)
        assert physio.slot_cost == pytest.approx(70.0)
        assert card.slot_cost > physio.slot_cost

    def test_the_policy_rate_is_used_when_the_clinic_has_no_rate(self):
        """A locum, or a session booked in before the rate was agreed."""
        book = one_slot_book(
            slot=make_slot(clinician_id="CL-99", duration=60),
            book_policy=Policy(
                slot_cost_per_hour=90.0,
                fee_per_minute=2.0,
                no_show_fee=35.0,
                fee_collection_rate=0.7,
                recovery_call_cost=25.0,
                backfill_lead_time_hours=12.0,
                as_at=date(2025, 12, 1),
            ),
        )
        assessment = assess(book, NOW)[0]
        assert assessment.slot_cost == pytest.approx(90.0)

    def test_the_fee_missed_depends_on_the_length_of_the_appointment(self):
        """A twenty-minute appointment earns a fifth of a hundred-minute one."""
        short = assess(one_slot_book(slot=make_slot(duration=20)), NOW)[0]
        long = assess(one_slot_book(slot=make_slot(duration=100)), NOW)[0]
        assert short.fee_loss == pytest.approx(40.0)
        assert long.fee_loss == pytest.approx(200.0)

    def test_the_no_show_fee_is_only_what_the_clinic_collects(self):
        """A fee charged is not money in the bank.

        Seven parts in ten of the fees are paid. The money the fee
        brings in is the fee times the share collected, not the fee.
        """
        book = one_slot_book()
        assessment = assess(book, NOW)[0]
        assert assessment.fee_collected == pytest.approx(35.0 * 0.7)

    def test_no_fee_is_collected_on_a_cancellation(self):
        """A cancellation is not a missed appointment."""
        book = one_slot_book(
            booking=make_booking(
                status=BookingStatus.LATE_CANCELLATION, notice_hours=2.0
            )
        )
        assessment = assess(book, NOW)[0]
        assert assessment.fee_collected == 0.0

    def test_the_money_at_stake_is_the_loss_net_of_the_collected_fee(self):
        book = one_slot_book(slot=make_slot(duration=30))
        assessment = assess(book, NOW)[0]
        assert assessment.money_at_stake == pytest.approx(
            assessment.slot_cost + assessment.fee_loss - assessment.fee_collected
        )

    def test_a_filled_slot_costs_nothing(self):
        """Somebody took it. Nothing was lost."""
        slot = make_slot(appointment_type="cardiology_review")
        book = one_slot_book(
            slot=slot,
            waitlist=(
                WaitlistEntry(
                    patient_id="PT-2001",
                    wanted_appointment_type="cardiology_review",
                    willing_short_notice=True,
                ),
            ),
        )
        assessment = assess(book, NOW)[0]
        assert assessment.money_at_stake == 0.0
        assert assessment.severity is Severity.NONE


class TestTheRecoveryCall:
    """Whether chasing a patient is worth doing."""

    def test_a_slot_worth_more_than_the_call_is_worth_chasing(self):
        """A long appointment, so the fee is well over the call cost."""
        book = one_slot_book(slot=make_slot(duration=60))
        assessment = assess(book, NOW)[0]
        assert assessment.action is Action.CHASE_PATIENT
        assert assessment.recovery_value > assessment.recovery_cost

    def test_a_slot_worth_less_than_the_call_is_left_alone(self):
        """A ten-minute slot. The call costs more than it brings back.

        This is the judgement the clinic almost never makes, and it is
        the one that stops the tool telling the clinic to spend money
        it will not get back.
        """
        book = one_slot_book(slot=make_slot(duration=10))
        assessment = assess(book, NOW)[0]
        assert assessment.action is Action.LEAVE_ALONE
        assert assessment.recovery_value < assessment.recovery_cost

    def test_a_call_recovers_the_fee_and_not_the_slot_cost(self):
        """The clinician was paid whether the patient came or not.

        A call cannot get the slot cost back, so counting it as
        recoverable would promise the clinic money it can never have.
        """
        book = one_slot_book(slot=make_slot(duration=60))
        assessment = assess(book, NOW)[0]
        assert assessment.recovery_value == pytest.approx(assessment.fee_loss)

    def test_a_patient_on_the_waitlist_who_no_shows_wants_a_deposit(self):
        """The clinic offered them a slot and they left it empty."""
        book = one_slot_book(
            slot=make_slot(duration=60),
            booking=make_booking(patient_id="PT-1002"),
            patients=(make_patient(patient_id="PT-1002", on_waitlist=True),),
        )
        assessment = assess(book, NOW)[0]
        assert assessment.action is Action.SEND_REMINDER
        assert "deposit" in assessment.action_text

    def test_a_waitlisted_no_show_does_not_say_nobody_is_waiting(self):
        """The slot was taken off the waiting list and left empty.

        Saying "nobody is waiting for this kind of slot" about a patient
        who is on the waiting list and was offered the slot is the wrong
        answer to a question the reader is about to ask: the clinic
        knows exactly who took the slot off the list and let it go.
        """
        book = one_slot_book(
            slot=make_slot(duration=60),
            booking=make_booking(patient_id="PT-1002"),
            patients=(make_patient(patient_id="PT-1002", on_waitlist=True),),
        )
        assessment = assess(book, NOW)[0]
        assert assessment.no_waitlist_reason
        assert "PT-1002" in assessment.no_waitlist_reason
        assert "nobody" not in assessment.no_waitlist_reason.lower()


class TestTheSeverity:
    """How much an empty slot is worth worrying about."""

    def test_the_severity_is_cut_on_the_money_not_on_a_rate(self):
        """The band is about the size of the problem.

        The no-show rate is a fraction of the money by construction, so
        a band cut on it would call every slot "low" and would be
        measuring how often the clinic is unlucky rather than how much
        it is out of pocket.

        The slot here is worth more than four hundred pounds and is
        therefore critical, even though the fee a call could bring
        back is well under that.
        """
        book = one_slot_book(slot=make_slot(duration=150))
        assessment = assess(book, NOW)[0]
        assert assessment.money_at_stake > 400.0
        assert assessment.recovery_value < 400.0
        assert assessment.severity is Severity.CRITICAL

    def test_a_big_loss_is_critical(self):
        book = one_slot_book(slot=make_slot(duration=150))
        assessment = assess(book, NOW)[0]
        assert assessment.severity is Severity.CRITICAL

    def test_a_loss_just_under_the_top_band_is_high(self):
        """A ninety-minute appointment, just under four hundred pounds."""
        book = one_slot_book(slot=make_slot(duration=90))
        assessment = assess(book, NOW)[0]
        assert 200.0 <= assessment.money_at_stake < 400.0
        assert assessment.severity is Severity.HIGH

    def test_a_medium_loss_is_medium(self):
        book = one_slot_book(slot=make_slot(duration=45))
        assessment = assess(book, NOW)[0]
        assert assessment.severity is Severity.MEDIUM

    def test_a_small_loss_is_low(self):
        book = one_slot_book(slot=make_slot(duration=20))
        assessment = assess(book, NOW)[0]
        assert assessment.severity is Severity.LOW

    def test_a_slot_that_was_filled_is_none(self):
        slot = make_slot(appointment_type="cardiology_review")
        book = one_slot_book(
            slot=slot,
            waitlist=(
                WaitlistEntry(
                    patient_id="PT-2001",
                    wanted_appointment_type="cardiology_review",
                    willing_short_notice=True,
                ),
            ),
        )
        assessment = assess(book, NOW)[0]
        assert assessment.severity is Severity.NONE


class TestTheChronicNoShow:
    """Which patients are worth a deposit."""

    def _history(
        self,
        patient_id: str,
        no_shows: int,
        attended: int,
    ) -> tuple[Book, Patient]:
        """A book with a patient's history in it.

        The no-shows and the attendances are spread over the window so
        that the rate is the only thing that differs between the two
        patients the rule is about.
        """
        slots: list[Slot] = []
        bookings: list[Booking] = []
        counter = 0
        for index in range(no_shows + attended):
            slot = make_slot(
                slot_id=f"HS-{counter:04d}",
                start=NOW - timedelta(days=10 + index * 3),
                duration=30,
            )
            slots.append(slot)
            bookings.append(
                Booking(
                    booking_id=f"HB-{counter:04d}",
                    slot_id=slot.slot_id,
                    patient_id=patient_id,
                    booked_on=slot.start.date() - timedelta(days=5),
                    booked_appointment_type="cardiology_review",
                    status=(
                        BookingStatus.NO_SHOW
                        if index < no_shows
                        else BookingStatus.ATTENDED
                    ),
                )
            )
            counter += 1
        patient = make_patient(
            patient_id=patient_id,
            no_show_count=no_shows,
            total_bookings=no_shows + attended,
        )
        book = make_book(
            slots=tuple(slots),
            bookings=tuple(bookings),
            patients=(patient,),
        )
        return book, patient

    def test_a_high_rate_over_few_bookings_is_a_chronic_no_show(self):
        """Three no-shows in five bookings. That is a pattern."""
        book, patient = self._history("PT-2001", no_shows=3, attended=2)
        assessment = assess_patient(patient, book, NOW)
        assert assessment.chronic is True
        assert assessment.no_show_rate == pytest.approx(0.6)

    def test_the_same_count_over_many_bookings_is_not_a_chronic_no_show(self):
        """Three no-shows in fifteen bookings. That is just life.

        The rate is what matters, and the denominator is what tells
        the two apart. A rule that counted absolute no-shows would
        call this patient a problem too, and it is not.
        """
        book, patient = self._history("PT-2002", no_shows=3, attended=12)
        assessment = assess_patient(patient, book, NOW)
        assert assessment.chronic is False
        assert assessment.no_show_rate == pytest.approx(0.2)

    def test_too_few_bookings_means_no_rate_and_no_deposit(self):
        """Two bookings cannot make a rate.

        The clinic's own all-time count says nothing here, and a rate
        worked out from two bookings is not a rate.
        """
        book, patient = self._history("PT-2003", no_shows=2, attended=0)
        assessment = assess_patient(patient, book, NOW)
        assert assessment.no_show_rate is None
        assert assessment.chronic is False

    def test_the_history_is_measured_over_the_window(self):
        """A no-show from last year says nothing about this year.

        The clinic keeps the whole history. Measuring over all of it
        would call a patient who has not missed an appointment in
        eighteen months a chronic no-show.
        """
        old_slot = make_slot(
            slot_id="HS-OLD",
            start=NOW - timedelta(days=400),
            duration=30,
        )
        recent_slot = make_slot(
            slot_id="HS-NEW",
            start=NOW - timedelta(days=20),
            duration=30,
        )
        bookings = (
            Booking(
                booking_id="HB-OLD",
                slot_id="HS-OLD",
                patient_id="PT-2004",
                booked_on=date(2024, 10, 1),
                booked_appointment_type="cardiology_review",
                status=BookingStatus.NO_SHOW,
            ),
            Booking(
                booking_id="HB-NEW",
                slot_id="HS-NEW",
                patient_id="PT-2004",
                booked_on=date(2025, 11, 5),
                booked_appointment_type="cardiology_review",
                status=BookingStatus.ATTENDED,
            ),
        )
        book = make_book(
            slots=(old_slot, recent_slot),
            bookings=bookings,
            patients=(make_patient(patient_id="PT-2004", no_show_count=9),),
        )
        assessment = assess_patient(book.patients[0], book, NOW)
        assert assessment.bookings_in_window == 1
        assert assessment.no_shows_in_window == 0
        assert assessment.chronic is False

    def test_the_deposit_is_worth_what_it_saves(self):
        """A deposit does not stop every no-show.

        It stops the share the policy says it stops, and the money is
        what it saves on the no-shows that do not happen any more.
        """
        book, patient = self._history("PT-2005", no_shows=4, attended=2)
        assessment = assess_patient(patient, book, NOW)
        assert assessment.chronic is True
        # Four no-shows, three fifths of them avoided, on a deposit of
        # half a thirty-minute appointment.
        expected = 4 * 0.6 * (30.0 * 2.0 * 0.5)
        assert assessment.deposit_value == pytest.approx(expected)

    def test_a_patient_who_already_pays_a_deposit_is_not_asked_again(self):
        book, patient = self._history("PT-2006", no_shows=3, attended=2)
        already = Patient(
            patient_id="PT-2006",
            no_show_count=3,
            cancellation_count=0,
            total_bookings=5,
            on_waitlist=False,
            deposit_previously_required=True,
        )
        book = make_book(
            slots=book.slots,
            bookings=book.bookings,
            patients=(already,),
        )
        assessment = assess_patient(already, book, NOW)
        assert assessment.chronic is True
        assert assessment.deposit_already_required is True
        assert total_deposit_value((assessment,)) == 0.0

    def test_a_patient_who_is_not_chronic_is_asked_for_nothing(self):
        book, patient = self._history("PT-2007", no_shows=1, attended=9)
        assessment = assess_patient(patient, book, NOW)
        assert assessment.chronic is False
        assert assessment.deposit_value == 0.0


class TestTheTotals:
    """The figures at the top of the report."""

    def _book(self) -> tuple:
        """A book with one of everything.

        Two slots of the same kind of appointment, one with somebody
        waiting for it and one without, so that a rule that treats
        them the same gives a different answer.
        """
        filled_slot = make_slot(
            slot_id="SL-FILLED",
            start=NOW + timedelta(days=3),
            appointment_type="cardiology_review",
        )
        unfilled_slot = make_slot(
            slot_id="SL-UNFILLED",
            start=NOW + timedelta(days=4),
            appointment_type="skin_consultation",
        )
        small_slot = make_slot(
            slot_id="SL-SMALL",
            start=NOW + timedelta(days=5),
            duration=10,
            appointment_type="skin_consultation",
        )
        waitlist = (
            WaitlistEntry(
                patient_id="PT-2001",
                wanted_appointment_type="cardiology_review",
                willing_short_notice=True,
            ),
        )
        return assess(
            make_book(
                slots=(filled_slot, unfilled_slot, small_slot),
                bookings=(
                    make_booking(
                        booking_id="BK-F",
                        slot_id="SL-FILLED",
                        patient_id="PT-1001",
                    ),
                    make_booking(
                        booking_id="BK-U",
                        slot_id="SL-UNFILLED",
                        patient_id="PT-1002",
                    ),
                    make_booking(
                        booking_id="BK-S",
                        slot_id="SL-SMALL",
                        patient_id="PT-1003",
                    ),
                ),
                waitlist=waitlist,
            ),
            NOW,
        )

    def test_the_lost_total_leaves_out_the_filled_slot(self):
        """The same money must not be counted as lost and as saved."""
        assessments = self._book()
        filled = [
            a for a in assessments if a.event is SlotEvent.BACKFILLED
        ]
        assert len(filled) == 1
        assert filled[0].money_at_stake == 0.0
        assert total_slot_loss(assessments) == pytest.approx(
            sum(
                a.money_at_stake
                for a in assessments
                if a.event is SlotEvent.LOST
            )
        )

    def test_the_chaseable_total_leaves_out_the_small_slot(self):
        """A slot the call costs more than is not worth chasing."""
        assessments = self._book()
        chaseable = [
            a for a in assessments if a.action is Action.CHASE_PATIENT
        ]
        assert len(chaseable) == 1
        assert total_recoverable(assessments) == pytest.approx(
            sum(a.recovery_value - a.recovery_cost for a in chaseable)
        )

    def test_the_chaseable_total_is_less_than_the_lost_total(self):
        """The clinic cannot chase back everything it lost.

        Some of the loss is the clinician's time, which is spent
        whether the patient turns up or not, and some slots are not
        worth a phone call. So what comes back from chasing is less
        than what went out.
        """
        assessments = self._book()
        chaseable = [
            a for a in assessments if a.action is Action.CHASE_PATIENT
        ]
        assert len(chaseable) == 1
        assert total_recoverable(assessments) == pytest.approx(
            chaseable[0].recovery_value - chaseable[0].recovery_cost
        )
        assert total_recoverable(assessments) < total_slot_loss(assessments)
        assert total_recoverable(assessments) < chaseable[0].money_at_stake

    def test_the_backfilled_total_is_what_the_clinic_can_expect(self):
        """An offer is not a certainty.

        Not everybody on a waiting list answers the phone, so the
        money the waiting list saves is what the clinic can expect,
        not the whole value of the slot.
        """
        assessments = self._book()
        filled = [
            a for a in assessments if a.event is SlotEvent.BACKFILLED
        ][0]
        assert total_backfilled(assessments) == pytest.approx(
            (filled.slot_cost + filled.fee_loss - filled.fee_collected)
            * POLICY.backfill_rate
        )

    def test_the_backfilled_total_is_not_the_whole_slot(self):
        """An offer is not a certainty.

        Not everybody on a waiting list answers the phone, so the
        money the waiting list saves is what the clinic can expect,
        not the whole value of the slot.
        """
        assessments = self._book()
        filled = [
            a for a in assessments if a.event is SlotEvent.BACKFILLED
        ][0]
        whole = filled.slot_cost + filled.fee_loss - filled.fee_collected
        assert total_backfilled(assessments) < whole
        assert total_backfilled(assessments) == pytest.approx(
            whole * POLICY.backfill_rate
        )

    def test_the_counts_say_which_slots_they_cover(self):
        assessments = self._book()
        assert lost_slot_count(assessments) == 2
        assert backfilled_slot_count(assessments) == 1
        assert chaseable_slot_count(assessments) == 1
        assert len(assessments) == 3

    def test_the_no_show_counts_only_cover_the_slots_on_the_book(self):
        assessments = self._book()
        counts = no_show_counts(assessments)
        assert sum(counts.values()) == len(assessments)
        assert counts["no_show"] == 3


class TestTheBook:
    """The book as a whole."""

    def test_the_worst_severity_is_the_worst_on_the_book(self):
        assessments = assess(
            make_book(
                slots=(
                    make_slot(
                        slot_id="SL-A", start=NOW + timedelta(days=3), duration=90
                    ),
                    make_slot(
                        slot_id="SL-B", start=NOW + timedelta(days=4), duration=20
                    ),
                ),
                bookings=(
                    make_booking(booking_id="BK-A", slot_id="SL-A"),
                    make_booking(booking_id="BK-B", slot_id="SL-B"),
                ),
            ),
            NOW,
        )
        assert worst_severity(assessments) is Severity.HIGH

    def test_an_empty_book_has_no_severity(self):
        assert worst_severity(()) is Severity.NONE

    def test_the_chronic_patient_count_is_the_number_of_chronic_patients(self):
        slots = []
        bookings = []
        for index in range(6):
            slot = make_slot(
                slot_id=f"HS-{index}", start=NOW - timedelta(days=10 + index * 3)
            )
            slots.append(slot)
            bookings.append(
                Booking(
                    booking_id=f"HB-{index}",
                    slot_id=slot.slot_id,
                    patient_id="PT-3001",
                    booked_on=slot.start.date() - timedelta(days=5),
                    booked_appointment_type="cardiology_review",
                    status=BookingStatus.NO_SHOW,
                )
            )
        book = make_book(
            slots=tuple(slots),
            bookings=tuple(bookings),
            patients=(make_patient(patient_id="PT-3001", no_show_count=6),),
        )
        assessments = assess_patients(book, NOW)
        assert chronic_patient_count(assessments) == 1

    def test_a_book_with_no_as_at_date_cannot_be_assessed(self):
        """The tool will not guess what day it is.

        A report that changes with the day it is run is a report
        nobody can quote, so the clock has to be stated.
        """
        book = make_book(
            slots=(make_slot(),),
            bookings=(make_booking(),),
            book_policy=Policy(as_at=None),
        )
        with pytest.raises(ValueError):
            assess(book)

    def test_assess_uses_the_as_at_date_when_no_clock_is_given(self):
        """The policy's own date is the clock."""
        slot = make_slot(start=datetime(2025, 12, 5, 9, 0))
        book = make_book(
            slots=(slot,),
            bookings=(make_booking(),),
            book_policy=Policy(as_at=date(2025, 12, 1)),
        )
        assessments = assess(book)
        assert len(assessments) == 1


class TestAssessSlotDirectly:
    """The one-slot entry point."""

    def test_it_returns_none_for_a_clean_attendance(self):
        book = one_slot_book(
            booking=make_booking(status=BookingStatus.ATTENDED)
        )
        assert assess_slot(book.bookings[0], book, NOW) is None

    def test_it_returns_an_assessment_for_a_no_show(self):
        book = one_slot_book()
        assert assess_slot(book.bookings[0], book, NOW) is not None
