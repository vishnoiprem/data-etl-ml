"""What the reader sees.

The report is what the tool is for. These tests are about the things
that would mislead a reader: a total that does not say what it covers,
a slot labelled one way and told to do another, and a figure that is
not available where it cannot be.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from nsr import (
    Action,
    Book,
    Booking,
    BookingStatus,
    Policy,
    Patient,
    Slot,
    WaitlistEntry,
    assess,
    assess_patients,
    render_book,
    render_report,
    render_slot,
)

#: The moment the clinic reviews its diary.
NOW = datetime(2025, 12, 1, 9, 0)

#: The clinic's own policy.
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


def make_slot(
    slot_id: str,
    start: datetime | None = None,
    duration: int = 30,
    appointment_type: str = "cardiology_review",
) -> Slot:
    """A slot in the diary."""
    return Slot(
        slot_id=slot_id,
        clinician_id="CL-01",
        start=start if start is not None else NOW + timedelta(days=3),
        duration_minutes=duration,
        appointment_type=appointment_type,
    )


def make_booking(
    booking_id: str,
    slot_id: str,
    patient_id: str,
    status: BookingStatus = BookingStatus.NO_SHOW,
) -> Booking:
    """A booking the tests can vary."""
    return Booking(
        booking_id=booking_id,
        slot_id=slot_id,
        patient_id=patient_id,
        booked_on=date(2025, 11, 3),
        booked_appointment_type="cardiology_review",
        status=status,
    )


def build_book() -> Book:
    """A book with one of everything.

    A filled slot, a slot with no waitlist match, a slot too small to
    be worth a call, a big loss, a clean attendance and a clinic
    cancellation, so that every line the report can print is
    exercised.
    """
    slots = (
        make_slot("SL-RPT-0001", NOW + timedelta(days=3), 30, "cardiology_review"),
        make_slot("SL-RPT-0002", NOW + timedelta(days=4), 30, "skin_consultation"),
        make_slot("SL-RPT-0003", NOW + timedelta(days=5), 10, "skin_consultation"),
        make_slot("SL-RPT-0004", NOW + timedelta(days=6), 30, "cardiology_review"),
        make_slot("SL-RPT-0005", NOW + timedelta(days=7), 30, "cardiology_review"),
        make_slot("SL-RPT-0006", NOW + timedelta(days=8), 30, "physio_review"),
        make_slot("SL-RPT-0007", NOW + timedelta(days=9), 90, "surgical_review"),
    )
    bookings = (
        make_booking("BK-RPT-0001", "SL-RPT-0001", "PT-1001"),
        make_booking("BK-RPT-0002", "SL-RPT-0002", "PT-1002"),
        make_booking("BK-RPT-0003", "SL-RPT-0003", "PT-1003"),
        make_booking(
            "BK-RPT-0004", "SL-RPT-0004", "PT-1004", BookingStatus.ATTENDED
        ),
        make_booking(
            "BK-RPT-0005", "SL-RPT-0005", "PT-1005", BookingStatus.CANCELLED_BY_CLINIC
        ),
        make_booking("BK-RPT-0006", "SL-RPT-0006", "PT-1006"),
        make_booking("BK-RPT-0007", "SL-RPT-0007", "PT-1007"),
    )
    waitlist = (
        WaitlistEntry(
            patient_id="PT-2001",
            wanted_appointment_type="cardiology_review",
            willing_short_notice=True,
        ),
    )
    patients = (
        Patient(patient_id="PT-1001", total_bookings=1),
        Patient(patient_id="PT-1002", total_bookings=1),
        Patient(patient_id="PT-1003", total_bookings=1),
        Patient(patient_id="PT-1004", total_bookings=1),
        Patient(patient_id="PT-1005", total_bookings=1),
        Patient(patient_id="PT-1006", total_bookings=1),
        Patient(patient_id="PT-1007", total_bookings=1),
    )

    # One patient with a history: four no-shows out of six bookings in
    # the window, which makes them a chronic no-show.
    history_slots = []
    history_bookings = []
    for index in range(6):
        history_slot = make_slot(
            f"HS-RPT-{index}",
            NOW - timedelta(days=10 + index * 3),
            30,
        )
        history_slots.append(history_slot)
        history_bookings.append(
            Booking(
                booking_id=f"HB-RPT-{index}",
                slot_id=history_slot.slot_id,
                patient_id="PT-3001",
                booked_on=history_slot.start.date() - timedelta(days=5),
                booked_appointment_type="cardiology_review",
                status=(
                    BookingStatus.NO_SHOW
                    if index < 4
                    else BookingStatus.ATTENDED
                ),
            )
        )

    return Book(
        slots=slots + tuple(history_slots),
        bookings=bookings + tuple(history_bookings),
        patients=patients + (Patient(patient_id="PT-3001", total_bookings=6),),
        waitlist=waitlist,
        policy=POLICY,
    )


def _assessed():
    """The book, assessed."""
    book = build_book()
    return assess(book, NOW), assess_patients(book, NOW)


class TestTheHeadline:
    """The top of the page."""

    def test_it_counts_the_empty_slots(self):
        assessments, patients = _assessed()
        text = render_book(assessments, patients)
        assert f"{len(assessments)} empty slots" in text

    def test_it_says_how_many_of_them_cost_the_clinic_money(self):
        assessments, patients = _assessed()
        lost = sum(
            1
            for a in assessments
            if a.event.value == "lost"
        )
        text = render_book(assessments, patients)
        assert f"{lost} of them cost the clinic money" in text

    def test_it_says_how_many_the_waiting_list_filled(self):
        assessments, patients = _assessed()
        filled = sum(
            1 for a in assessments if a.event.value == "backfilled"
        )
        text = render_book(assessments, patients)
        assert f"{filled} of them were filled from the waiting list" in text

    def test_it_counts_the_slots_that_are_not_worth_the_effort(self):
        assessments, patients = _assessed()
        alone = sum(
            1 for a in assessments if a.action is Action.LEAVE_ALONE
        )
        text = render_book(assessments, patients)
        assert f"{alone} of them are not worth the effort" in text

    def test_the_totals_say_how_many_slots_they_cover(self):
        """A total without a population is a number the reader has to
        guess at.
        """
        assessments, patients = _assessed()
        lost = sum(1 for a in assessments if a.event.value == "lost")
        chaseable = sum(
            1 for a in assessments if a.action is Action.CHASE_PATIENT
        )
        text = render_book(assessments, patients)
        assert f"is what the {lost} lost slots cost the clinic" in text
        assert f"chasing the {chaseable} slots worth chasing" in text

    def test_it_names_the_worst_severity(self):
        assessments, patients = _assessed()
        text = render_book(assessments, patients)
        assert "the worst of them is high" in text

    def test_it_lists_the_empty_slots_it_found(self):
        assessments, patients = _assessed()
        text = render_book(assessments, patients)
        assert "the empty slots on the book are:" in text

    def test_the_deposit_total_says_how_many_patients(self):
        assessments, patients = _assessed()
        chronic = sum(1 for a in patients if a.chronic)
        text = render_book(assessments, patients)
        assert f"deposit from the {chronic} chronic no-show" in text

    def test_one_patient_does_not_read_as_more_than_one(self):
        """The plural has to agree with the number.

        "1 patient is a chronic no-show" and "2 patients are a chronic
        no-show" are both wrong in different ways, and the second is
        the worse one, because it sounds like a mistake somewhere
        else.
        """
        assessments, patients = _assessed()
        text = render_book(assessments, patients)
        assert "1 patient is a chronic no-show" in text
        assert "patients are a chronic no-show" not in text


class TestTheAttentionList:
    """The slots the reader should open."""

    def test_it_lists_the_lost_slots(self):
        assessments, patients = _assessed()
        text = render_book(assessments, patients)
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "SL-RPT-0002" in attention
        assert "SL-RPT-0005" not in attention

    def test_it_does_not_list_the_slots_the_waiting_list_filled(self):
        """Those slots cost nothing.

        Putting a filled slot on the list of what needs attention would
        send somebody to deal with a slot that was dealt with.
        """
        assessments, patients = _assessed()
        text = render_book(assessments, patients)
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "SL-RPT-0001" not in attention

    def test_the_figure_beside_a_slot_is_the_money_at_stake(self):
        assessments, patients = _assessed()
        text = render_book(assessments, patients)
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        slot = [
            a for a in assessments if a.slot.slot_id == "SL-RPT-0002"
        ][0]
        assert f"{slot.money_at_stake:,.2f}" in attention

    def test_it_says_what_to_do_about_each_slot(self):
        assessments, patients = _assessed()
        text = render_book(assessments, patients)
        assert "chase the patient" in text
        assert "leave it alone" in text

    def test_the_slots_are_in_the_worst_first(self):
        assessments, patients = _assessed()
        text = render_book(assessments, patients)
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert attention.index("SL-RPT-0007") < attention.index("SL-RPT-0002")


class TestWhatToDo:
    """The instructions."""

    def test_it_gives_the_reason_and_the_action(self):
        assessments, patients = _assessed()
        text = render_book(assessments, patients)
        assert "WHAT TO DO" in text
        assert text.count("WHAT TO DO        ") >= 2

    def test_it_explains_why_a_slot_should_be_left_alone(self):
        assessments, patients = _assessed()
        text = render_book(assessments, patients)
        assert "costs more than it recovers" in text

    def test_it_says_the_call_costs_what_it_costs(self):
        assessments, patients = _assessed()
        text = render_book(assessments, patients)
        assert f"costs {POLICY.recovery_call_cost:,.2f}" in text


class TestTheSlotBlock:
    """One slot's own block."""

    def _block(self, slot_id: str) -> list[str]:
        assessments, _ = _assessed()
        for assessment in assessments:
            if assessment.slot.slot_id == slot_id:
                return render_slot(assessment, POLICY)
        raise AssertionError(f"no slot {slot_id}")

    def test_it_shows_the_patient_the_time_and_the_type(self):
        block = self._block("SL-RPT-0002")
        text = "\n".join(block)
        assert "PT-1002" in text
        assert "cardiology_review" in text or "skin_consultation" in text
        assert "2025-12-05" in text

    def test_it_shows_the_money_at_stake(self):
        assessments, _ = _assessed()
        slot = [
            a for a in assessments if a.slot.slot_id == "SL-RPT-0002"
        ][0]
        block = self._block("SL-RPT-0002")
        text = "\n".join(block)
        assert f"money at stake  {slot.money_at_stake:,.2f}" in text

    def test_it_says_when_nobody_is_waiting(self):
        """The slot cannot be filled. The report has to say so."""
        block = self._block("SL-RPT-0002")
        text = "\n".join(block)
        assert "Nobody on the waiting list is waiting for a" in text

    def test_it_says_when_the_slot_is_too_close_to_fill(self):
        """A different reason, and the reader needs to know which one.

        "Nobody wants this kind of appointment" is a fact about the
        clinic. "The slot is too close to fill" is a fact about the
        clock, and the clinic can do something about that one.
        """
        slot = make_slot("SL-RPT-LATE", NOW + timedelta(hours=3), 30, "cardiology_review")
        book = Book(
            slots=(slot,),
            bookings=(make_booking("BK-RPT-LATE", "SL-RPT-LATE", "PT-1008"),),
            waitlist=(
                WaitlistEntry(
                    patient_id="PT-2001",
                    wanted_appointment_type="cardiology_review",
                    willing_short_notice=True,
                ),
            ),
            policy=POLICY,
        )
        assessments = assess(book, NOW)
        block = render_slot(assessments[0], POLICY)
        text = "\n".join(block)
        assert "too close to fill" in text
        assert "nobody on the waiting list" not in text

    def test_it_names_the_waitlisted_patient_when_there_is_one(self):
        block = self._block("SL-RPT-0001")
        text = "\n".join(block)
        assert "PT-2001 can take it" in text

    def test_it_says_what_to_do(self):
        block = self._block("SL-RPT-0002")
        text = "\n".join(block)
        assert "verdict         chase the patient" in text

    def test_it_shows_what_a_call_is_worth_and_what_it_costs(self):
        block = self._block("SL-RPT-0002")
        text = "\n".join(block)
        assert "a call is worth" in text
        assert f"costs {POLICY.recovery_call_cost:,.2f}" in text


class TestTheChronicNoShows:
    """The patients section."""

    def test_a_chronic_no_show_is_listed_with_their_numbers(self):
        """A book where one patient has missed four of six bookings."""
        slots = []
        bookings = []
        for index in range(6):
            slot = make_slot(
                f"HS-{index}",
                NOW - timedelta(days=10 + index * 3),
                30,
            )
            slots.append(slot)
            bookings.append(
                Booking(
                    booking_id=f"HB-{index}",
                    slot_id=slot.slot_id,
                    patient_id="PT-3001",
                    booked_on=slot.start.date() - timedelta(days=5),
                    booked_appointment_type="cardiology_review",
                    status=(
                        BookingStatus.NO_SHOW
                        if index < 4
                        else BookingStatus.ATTENDED
                    ),
                )
            )
        book = Book(
            slots=tuple(slots),
            bookings=tuple(bookings),
            patients=(Patient(patient_id="PT-3001", total_bookings=6),),
            policy=POLICY,
        )
        patients = assess_patients(book, NOW)
        text = render_book((), patients)
        assert "PT-3001" in text
        assert "4 of 6 bookings in the window" in text

    def test_a_patient_who_is_not_chronic_is_not_listed(self):
        assessments, patients = _assessed()
        text = render_book(assessments, patients)
        section = text.split("THE CHRONIC NO-SHOWS")[1].split("WHAT THE EMPTY SLOTS MEAN")[0]
        assert "PT-1001" not in section


class TestTheWholeReport:
    """The whole page."""

    def test_it_has_every_heading(self):
        assessments, patients = _assessed()
        text = render_report(assessments, patients, POLICY)
        for heading in (
            "PATIENT NO-SHOW RECOVERY",
            "WHAT NEEDS ATTENTION",
            "WHAT TO DO",
            "THE CHRONIC NO-SHOWS",
            "WHAT THE EMPTY SLOTS MEAN",
            "WHAT THE SEVERITIES MEAN",
            "THE SLOTS",
        ):
            assert heading in text

    def test_it_explains_every_kind_of_empty_slot(self):
        assessments, patients = _assessed()
        text = render_report(assessments, patients, POLICY)
        for status in (
            "attended",
            "no_show",
            "cancelled_by_patient",
            "cancelled_by_clinic",
            "late_cancellation",
        ):
            assert status in text

    def test_it_explains_every_severity(self):
        assessments, patients = _assessed()
        text = render_report(assessments, patients, POLICY)
        for severity in ("critical", "high", "medium", "low", "none"):
            assert severity in text

    def test_every_slot_gets_a_block(self):
        assessments, patients = _assessed()
        text = render_report(assessments, patients, POLICY)
        for slot_id in ("SL-RPT-0001", "SL-RPT-0002", "SL-RPT-0003"):
            assert slot_id in text

    def test_an_empty_book_does_not_crash(self):
        book = Book(slots=(), bookings=(), policy=POLICY)
        text = render_report(assess(book, NOW), assess_patients(book, NOW), POLICY)
        assert "0 empty slots" in text
