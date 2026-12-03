#!/usr/bin/env python3
"""The demo.

A clinic's diary for a fortnight, and the report on the empty slots it
left. The README quotes this output word for word.

The clinic's booking history is in the same book, because that is how
the data arrives. The history bookings sit against slots that have
already gone by, and the tool keeps them apart from the slots in the
diary being reviewed.
"""

from __future__ import annotations

import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from nsr import (  # noqa: E402
    Book,
    Booking,
    BookingStatus,
    Clinician,
    Patient,
    Policy,
    Slot,
    WaitlistEntry,
    assess,
    assess_patients,
    render_report,
)

#: The clinic reviews its diary as at this date.
AS_AT = date(2025, 12, 1)

#: The day the clinic's diary starts.
DIARY_START = datetime.combine(AS_AT, time(9, 0))


def _slot(
    slot_id: str,
    clinician_id: str,
    day: int,
    hour: int,
    minute: int,
    duration: int,
    appointment_type: str,
) -> Slot:
    """A slot in the forward diary.

    The diary runs forward from the review date, so every slot is a
    fixed number of days ahead. The clock never comes from
    ``date.today()``: a demo that changes with the day it is run is a
    demo nobody can quote.
    """
    start = DIARY_START + timedelta(days=day, hours=hour - 9, minutes=minute)
    return Slot(
        slot_id=slot_id,
        clinician_id=clinician_id,
        start=start,
        duration_minutes=duration,
        appointment_type=appointment_type,
    )


def _past_slot(
    slot_id: str,
    clinician_id: str,
    days_ago: int,
    hour: int,
    duration: int,
    appointment_type: str,
) -> Slot:
    """A slot that has already gone by."""
    start = DIARY_START - timedelta(days=days_ago)
    start = start.replace(hour=hour, minute=0)
    return Slot(
        slot_id=slot_id,
        clinician_id=clinician_id,
        start=start,
        duration_minutes=duration,
        appointment_type=appointment_type,
    )


def build_book() -> Book:
    """The clinic's book."""
    policy = Policy(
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
        as_at=AS_AT,
    )

    clinicians = (
        Clinician(
            clinician_id="CL-01",
            name="Dr Amara Osei",
            specialty="cardiology",
            appointment_duration_minutes=30,
            session_cost_per_hour=110.0,
        ),
        Clinician(
            clinician_id="CL-02",
            name="Dr Ravi Menon",
            specialty="dermatology",
            appointment_duration_minutes=20,
            session_cost_per_hour=85.0,
        ),
        Clinician(
            clinician_id="CL-03",
            name="Dr Sofia Lindqvist",
            specialty="physiotherapy",
            appointment_duration_minutes=45,
            session_cost_per_hour=70.0,
        ),
    )

    slots = (
        # A clean attended slot. Nothing lost here at all.
        _slot("SL-0001", "CL-01", 1, 9, 0, 30, "cardiology_review"),
        # A plain no-show. A full slot of cardiology, nobody came.
        _slot("SL-0002", "CL-01", 1, 10, 0, 30, "cardiology_review"),
        # A late cancellation. The patient gave two hours' notice.
        _slot("SL-0003", "CL-02", 1, 11, 0, 20, "skin_consultation"),
        # A cancellation the clinic made. Nobody's fault.
        _slot("SL-0004", "CL-03", 1, 14, 0, 45, "physio_review"),
        # A backfillable slot: somebody is waiting for a cardiology
        # review and will take a short-notice one.
        _slot("SL-0005", "CL-01", 2, 9, 0, 30, "cardiology_review"),
        # A slot with no waitlist match, and it is well ahead of time.
        _slot("SL-0006", "CL-02", 2, 11, 0, 20, "skin_consultation"),
        # A slot too close to the day to fill. Nobody could have taken
        # it, however long the waiting list was.
        _slot("SL-0007", "CL-01", 0, 11, 0, 30, "cardiology_review"),
        # A small loss: a short slot at the end of a session.
        _slot("SL-0008", "CL-02", 3, 16, 0, 20, "skin_consultation"),
        # A big loss: a long physiotherapy slot nobody turned up for.
        _slot("SL-0009", "CL-03", 3, 10, 0, 45, "physio_review"),
        # A proper cancellation with plenty of notice. The clinic
        # could have refilled it and did not.
        _slot("SL-0010", "CL-01", 4, 9, 0, 30, "cardiology_review"),
        # A short slot in a cheap session, where a recovery call costs
        # more than the appointment fee it would bring back.
        _slot("SL-0011", "CL-03", 4, 11, 0, 10, "physio_review"),
        # A long surgical review. The biggest single loss on the book.
        _slot("SL-0012", "CL-01", 3, 13, 0, 150, "surgical_review"),
        # A slot offered to somebody on the waiting list, who then did
        # not turn up for it.
        _slot("SL-0013", "CL-02", 4, 14, 0, 20, "skin_consultation"),
    )

    # The clinic's booking history. These slots have all gone by; they
    # are here to give the no-show rates something to be worked out
    # from.
    history_slots = (
        _past_slot("HS-0001", "CL-01", 30, 10, 30, "cardiology_review"),
        _past_slot("HS-0002", "CL-03", 44, 10, 45, "physio_review"),
        _past_slot("HS-0003", "CL-02", 59, 11, 20, "skin_consultation"),
        _past_slot("HS-0004", "CL-03", 74, 10, 45, "physio_review"),
        _past_slot("HS-0005", "CL-01", 88, 9, 30, "cardiology_review"),
        _past_slot("HS-0006", "CL-01", 88, 10, 30, "cardiology_review"),
        _past_slot("HS-0007", "CL-02", 80, 11, 20, "skin_consultation"),
        _past_slot("HS-0008", "CL-03", 70, 10, 45, "physio_review"),
        _past_slot("HS-0009", "CL-01", 64, 9, 30, "cardiology_review"),
        _past_slot("HS-0010", "CL-02", 55, 11, 20, "skin_consultation"),
        _past_slot("HS-0011", "CL-03", 48, 10, 45, "physio_review"),
        _past_slot("HS-0012", "CL-01", 33, 10, 30, "cardiology_review"),
    )

    bookings = (
        Booking(
            booking_id="BK-0001",
            slot_id="SL-0001",
            patient_id="PT-1001",
            booked_on=date(2025, 10, 20),
            booked_appointment_type="cardiology_review",
            status=BookingStatus.ATTENDED,
        ),
        Booking(
            booking_id="BK-0002",
            slot_id="SL-0002",
            patient_id="PT-1002",
            booked_on=date(2025, 11, 3),
            booked_appointment_type="cardiology_review",
            status=BookingStatus.NO_SHOW,
        ),
        Booking(
            booking_id="BK-0003",
            slot_id="SL-0003",
            patient_id="PT-1003",
            booked_on=date(2025, 11, 5),
            booked_appointment_type="skin_consultation",
            status=BookingStatus.LATE_CANCELLATION,
            notice_hours=2.0,
        ),
        Booking(
            booking_id="BK-0004",
            slot_id="SL-0004",
            patient_id="PT-1004",
            booked_on=date(2025, 11, 6),
            booked_appointment_type="physio_review",
            status=BookingStatus.CANCELLED_BY_CLINIC,
            notice_hours=48.0,
        ),
        Booking(
            booking_id="BK-0005",
            slot_id="SL-0005",
            patient_id="PT-1005",
            booked_on=date(2025, 11, 7),
            booked_appointment_type="cardiology_review",
            status=BookingStatus.NO_SHOW,
        ),
        Booking(
            booking_id="BK-0006",
            slot_id="SL-0006",
            patient_id="PT-1006",
            booked_on=date(2025, 11, 8),
            booked_appointment_type="skin_consultation",
            status=BookingStatus.NO_SHOW,
        ),
        Booking(
            booking_id="BK-0007",
            slot_id="SL-0007",
            patient_id="PT-1007",
            booked_on=date(2025, 11, 9),
            booked_appointment_type="cardiology_review",
            status=BookingStatus.NO_SHOW,
        ),
        Booking(
            booking_id="BK-0008",
            slot_id="SL-0008",
            patient_id="PT-1008",
            booked_on=date(2025, 11, 10),
            booked_appointment_type="skin_consultation",
            status=BookingStatus.NO_SHOW,
        ),
        Booking(
            booking_id="BK-0009",
            slot_id="SL-0009",
            patient_id="PT-1009",
            booked_on=date(2025, 11, 11),
            booked_appointment_type="physio_review",
            status=BookingStatus.NO_SHOW,
        ),
        Booking(
            booking_id="BK-0010",
            slot_id="SL-0010",
            patient_id="PT-1010",
            booked_on=date(2025, 11, 12),
            booked_appointment_type="cardiology_review",
            status=BookingStatus.CANCELLED_BY_PATIENT,
            notice_hours=72.0,
        ),
        Booking(
            booking_id="BK-0011",
            slot_id="SL-0011",
            patient_id="PT-1012",
            booked_on=date(2025, 11, 13),
            booked_appointment_type="physio_review",
            status=BookingStatus.NO_SHOW,
        ),
        Booking(
            booking_id="BK-0012",
            slot_id="SL-0012",
            patient_id="PT-1013",
            booked_on=date(2025, 11, 14),
            booked_appointment_type="surgical_review",
            status=BookingStatus.NO_SHOW,
        ),
        Booking(
            booking_id="BK-0013",
            slot_id="SL-0013",
            patient_id="PT-1014",
            booked_on=date(2025, 11, 15),
            booked_appointment_type="skin_consultation",
            status=BookingStatus.NO_SHOW,
        ),
        # PT-1002's history. Six bookings in the window, six no-shows:
        # a chronic no-show.
        Booking(
            booking_id="BK-0101",
            slot_id="HS-0001",
            patient_id="PT-1002",
            booked_on=date(2025, 10, 28),
            booked_appointment_type="cardiology_review",
            status=BookingStatus.NO_SHOW,
        ),
        Booking(
            booking_id="BK-0102",
            slot_id="HS-0002",
            patient_id="PT-1002",
            booked_on=date(2025, 10, 14),
            booked_appointment_type="physio_review",
            status=BookingStatus.NO_SHOW,
        ),
        Booking(
            booking_id="BK-0103",
            slot_id="HS-0003",
            patient_id="PT-1002",
            booked_on=date(2025, 9, 29),
            booked_appointment_type="skin_consultation",
            status=BookingStatus.NO_SHOW,
        ),
        Booking(
            booking_id="BK-0104",
            slot_id="HS-0004",
            patient_id="PT-1002",
            booked_on=date(2025, 9, 14),
            booked_appointment_type="physio_review",
            status=BookingStatus.NO_SHOW,
        ),
        Booking(
            booking_id="BK-0105",
            slot_id="HS-0005",
            patient_id="PT-1002",
            booked_on=date(2025, 8, 31),
            booked_appointment_type="cardiology_review",
            status=BookingStatus.NO_SHOW,
        ),
        # PT-1011's history. The same number of no-shows, but many more
        # bookings, so a low rate. This is the patient the window and
        # the denominator catch.
        Booking(
            booking_id="BK-0201",
            slot_id="HS-0001",
            patient_id="PT-1011",
            booked_on=date(2025, 10, 28),
            booked_appointment_type="cardiology_review",
            status=BookingStatus.ATTENDED,
        ),
        Booking(
            booking_id="BK-0202",
            slot_id="HS-0002",
            patient_id="PT-1011",
            booked_on=date(2025, 10, 14),
            booked_appointment_type="physio_review",
            status=BookingStatus.ATTENDED,
        ),
        Booking(
            booking_id="BK-0203",
            slot_id="HS-0003",
            patient_id="PT-1011",
            booked_on=date(2025, 9, 29),
            booked_appointment_type="skin_consultation",
            status=BookingStatus.ATTENDED,
        ),
        Booking(
            booking_id="BK-0204",
            slot_id="HS-0004",
            patient_id="PT-1011",
            booked_on=date(2025, 9, 14),
            booked_appointment_type="physio_review",
            status=BookingStatus.ATTENDED,
        ),
        Booking(
            booking_id="BK-0205",
            slot_id="HS-0005",
            patient_id="PT-1011",
            booked_on=date(2025, 8, 31),
            booked_appointment_type="cardiology_review",
            status=BookingStatus.NO_SHOW,
        ),
        Booking(
            booking_id="BK-0206",
            slot_id="HS-0006",
            patient_id="PT-1011",
            booked_on=date(2025, 8, 31),
            booked_appointment_type="cardiology_review",
            status=BookingStatus.ATTENDED,
        ),
        Booking(
            booking_id="BK-0207",
            slot_id="HS-0007",
            patient_id="PT-1011",
            booked_on=date(2025, 8, 17),
            booked_appointment_type="skin_consultation",
            status=BookingStatus.ATTENDED,
        ),
        Booking(
            booking_id="BK-0208",
            slot_id="HS-0008",
            patient_id="PT-1011",
            booked_on=date(2025, 8, 27),
            booked_appointment_type="physio_review",
            status=BookingStatus.ATTENDED,
        ),
        Booking(
            booking_id="BK-0209",
            slot_id="HS-0009",
            patient_id="PT-1011",
            booked_on=date(2025, 8, 3),
            booked_appointment_type="cardiology_review",
            status=BookingStatus.ATTENDED,
        ),
        Booking(
            booking_id="BK-0210",
            slot_id="HS-0010",
            patient_id="PT-1011",
            booked_on=date(2025, 7, 12),
            booked_appointment_type="skin_consultation",
            status=BookingStatus.ATTENDED,
        ),
        Booking(
            booking_id="BK-0211",
            slot_id="HS-0011",
            patient_id="PT-1011",
            booked_on=date(2025, 7, 19),
            booked_appointment_type="physio_review",
            status=BookingStatus.ATTENDED,
        ),
        Booking(
            booking_id="BK-0212",
            slot_id="HS-0012",
            patient_id="PT-1011",
            booked_on=date(2025, 10, 25),
            booked_appointment_type="cardiology_review",
            status=BookingStatus.NO_SHOW,
        ),
    )

    patients = (
        Patient(
            patient_id="PT-1001",
            no_show_count=0,
            cancellation_count=0,
            total_bookings=1,
            on_waitlist=False,
        ),
        Patient(
            patient_id="PT-1002",
            no_show_count=6,
            cancellation_count=0,
            total_bookings=6,
            on_waitlist=False,
            deposit_previously_required=False,
        ),
        Patient(
            patient_id="PT-1003",
            no_show_count=0,
            cancellation_count=1,
            total_bookings=3,
            on_waitlist=False,
        ),
        Patient(
            patient_id="PT-1004",
            no_show_count=0,
            cancellation_count=0,
            total_bookings=2,
            on_waitlist=False,
        ),
        Patient(
            patient_id="PT-1005",
            no_show_count=1,
            cancellation_count=0,
            total_bookings=4,
            on_waitlist=False,
        ),
        Patient(
            patient_id="PT-1006",
            no_show_count=0,
            cancellation_count=0,
            total_bookings=1,
            on_waitlist=False,
        ),
        Patient(
            patient_id="PT-1007",
            no_show_count=2,
            cancellation_count=0,
            total_bookings=3,
            on_waitlist=False,
        ),
        Patient(
            patient_id="PT-1008",
            no_show_count=0,
            cancellation_count=0,
            total_bookings=1,
            on_waitlist=False,
        ),
        Patient(
            patient_id="PT-1009",
            no_show_count=1,
            cancellation_count=0,
            total_bookings=2,
            on_waitlist=False,
        ),
        Patient(
            patient_id="PT-1010",
            no_show_count=0,
            cancellation_count=1,
            total_bookings=2,
            on_waitlist=False,
        ),
        Patient(
            patient_id="PT-1011",
            no_show_count=3,
            cancellation_count=0,
            total_bookings=13,
            on_waitlist=False,
            deposit_previously_required=False,
        ),
        Patient(
            patient_id="PT-1012",
            no_show_count=1,
            cancellation_count=0,
            total_bookings=1,
            on_waitlist=False,
        ),
        Patient(
            patient_id="PT-1013",
            no_show_count=1,
            cancellation_count=0,
            total_bookings=1,
            on_waitlist=False,
        ),
        Patient(
            patient_id="PT-1014",
            no_show_count=1,
            cancellation_count=0,
            total_bookings=1,
            on_waitlist=True,
        ),
    )

    waitlist = (
        WaitlistEntry(
            patient_id="PT-2001",
            wanted_appointment_type="cardiology_review",
            willing_short_notice=True,
        ),
        WaitlistEntry(
            patient_id="PT-2002",
            wanted_appointment_type="physio_review",
            willing_short_notice=False,
        ),
    )

    return Book(
        clinicians=clinicians,
        slots=slots + history_slots,
        bookings=bookings,
        patients=patients,
        waitlist=waitlist,
        policy=policy,
    )


def main() -> int:
    """Print the report."""
    book = build_book()
    assessments = assess(book)
    patient_assessments = assess_patients(book)
    print(render_report(assessments, patient_assessments, book.policy))
    return 0


if __name__ == "__main__":
    sys.exit(main())
