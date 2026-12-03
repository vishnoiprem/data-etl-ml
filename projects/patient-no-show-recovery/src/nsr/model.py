"""The inputs: the clinic's slots, the bookings on them, and what it knows.

A clinic books appointments into slots. Some fraction of the patients who
book do not turn up. Every one of those is an empty slot: the clinician
is paid, the room is blocked, and the appointment fee is not collected.

The clinic cannot easily see which slots it loses money on, because the
slot time itself is not a cost. The cost is the clinician's time and the
overhead the empty slot still carries. Some of the loss can be clawed
back -- a waitlisted patient can be offered the slot, and a patient who
keeps not turning up can be asked for a deposit. Some of it cannot, and
the most useful thing a tool can say is "leave this one alone".

This package works out which empty slots are worth chasing, which
patients are worth a deposit, and which ones are not worth the effort.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from enum import Enum


class BookingStatus(str, Enum):
    """What happened to a booking.

    These are not all the same thing and the difference is the whole
    point of the tool. A patient who does not turn up is the clinic's
    problem. A patient who gives notice is not: the clinic can offer
    the slot to somebody else. A cancellation the clinic itself made is
    nobody's fault and must never be counted against the patient.
    """

    #: The patient came to the appointment.
    ATTENDED = "attended"

    #: The patient did not turn up at all.
    NO_SHOW = "no_show"

    #: The patient cancelled, with notice.
    CANCELLED_BY_PATIENT = "cancelled_by_patient"

    #: The clinic cancelled. Not the patient's fault.
    CANCELLED_BY_CLINIC = "cancelled_by_clinic"

    #: The patient cancelled so late the clinic could not refill it.
    LATE_CANCELLATION = "late_cancellation"

    @property
    def name(self) -> str:
        """The status as a reader would say it."""
        return _STATUS_NAMES[self]


class SlotEvent(str, Enum):
    """What happened to an empty slot."""

    #: Nobody came. The slot was lost.
    LOST = "lost"

    #: Somebody from the waitlist took it.
    BACKFILLED = "backfilled"

    #: The slot was released and the cost accepted.
    RELEASED = "released"


class Action(str, Enum):
    """What the clinic should do about an empty slot."""

    #: Offer the slot to somebody on the waitlist.
    OFFER_TO_WAITLIST = "offer_to_waitlist"

    #: Chase the patient: a call, or a reminder, to get them in.
    CHASE_PATIENT = "chase_patient"

    #: Send the patient a reminder and leave it at that.
    SEND_REMINDER = "send_reminder"

    #: Do nothing. The slot is worth less than it costs to recover.
    LEAVE_ALONE = "leave_alone"

    #: There is nothing to do -- the slot was already filled.
    ALREADY_FILLED = "already_filled"

    #: The clinic cancelled. There is no patient to chase.
    NOT_THE_PATIENTS_FAULT = "not_the_patients_fault"


class Severity(str, Enum):
    """How much an empty slot is worth worrying about."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class Clinician:
    """One clinician the clinic pays for.

    The clinic does not lose money on an empty slot because the clock
    ran. It loses money because the clinician was paid for a session
    that had nothing in it, and because the room stayed blocked. So the
    clinician's own cost is the anchor for what an empty slot costs.
    """

    #: The clinic's own reference for the clinician.
    clinician_id: str

    #: The clinician's name, as the patient sees it.
    name: str

    #: What the clinician does.
    specialty: str

    #: How long one of the clinician's appointments runs.
    appointment_duration_minutes: int

    #: What the clinic pays the clinician for an hour of their time.
    session_cost_per_hour: float


@dataclass(frozen=True, slots=True)
class Slot:
    """One bookable slot in the clinic's diary."""

    #: The clinic's own reference for the slot.
    slot_id: str

    #: The clinician whose session this slot is in.
    clinician_id: str

    #: When the slot starts.
    start: datetime

    #: How long the slot runs.
    duration_minutes: int

    #: The kind of appointment this slot is for.
    appointment_type: str


@dataclass(frozen=True, slots=True)
class Booking:
    """One patient's booking of one slot."""

    #: The clinic's own reference for the booking.
    booking_id: str

    #: The slot that was booked.
    slot_id: str

    #: The patient who booked it.
    patient_id: str

    #: When the booking was made.
    booked_on: date

    #: The kind of appointment the patient booked for.
    booked_appointment_type: str

    #: What happened to it.
    status: BookingStatus

    #: How many hours' notice the patient gave, for a cancellation.
    notice_hours: float | None = None


@dataclass(frozen=True, slots=True)
class Patient:
    """One patient of the clinic.

    The counts here are the clinic's own running totals. The tool does
    not trust them for the chronic no-show judgement: a patient with
    three no-shows in two hundred bookings is not a problem, and a
    patient with three no-shows in five bookings is. The rate is worked
    out from the bookings in the window, not read off this row.
    """

    #: The clinic's own reference for the patient.
    patient_id: str

    #: How many times the patient has not turned up, all time.
    no_show_count: int = 0

    #: How many times the patient has cancelled, all time.
    cancellation_count: int = 0

    #: How many bookings the patient has made, all time.
    total_bookings: int = 0

    #: Whether the patient is on the waiting list.
    on_waitlist: bool = False

    #: Whether the patient has already been asked for a deposit.
    deposit_previously_required: bool = False


@dataclass(frozen=True, slots=True)
class WaitlistEntry:
    """One patient waiting for an appointment."""

    #: The patient who is waiting.
    patient_id: str

    #: The kind of appointment they are waiting for.
    wanted_appointment_type: str

    #: Whether the patient will take a slot at short notice.
    willing_short_notice: bool


@dataclass(frozen=True, slots=True)
class Policy:
    """The business's own assumptions.

    These are the numbers the clinic sets, not the numbers anybody else
    sets, and every one of them has to be used by the engine. A setting
    that changes nothing is a setting that lies to the reader.
    """

    #: What an empty slot costs the clinic per hour, where the clinic
    #: has no rate of its own for the clinician who was in it. This is
    #: the clinician's time and the overhead the slot still carries.
    #: Where the clinic does have a rate for that clinician, that rate
    #: is the one used, because a cardiology session and a
    #: physiotherapy session do not cost the clinic the same.
    slot_cost_per_hour: float = 90.0

    #: How many hours' notice a patient has to give for the clinic to
    #: treat a cancellation as a proper one rather than a late one.
    late_cancellation_notice_hours: float = 24.0

    #: How long before the slot the clinic has to give up on filling
    #: it. Past this the slot is too close to fill and the offer is
    #: not worth making.
    backfill_lead_time_hours: float = 12.0

    #: The share of waitlisted patients who will actually take a
    #: short-notice slot when one is offered. Not everybody on a list
    #: answers the phone, so an offer is not a certainty.
    backfill_rate: float = 0.8

    #: The share of no-show fees that are actually collected. A fee
    #: charged is not money in the bank.
    fee_collection_rate: float = 0.7

    #: What the clinic charges for a missed appointment.
    no_show_fee: float = 35.0

    #: What the appointment fee works out at for every minute of the
    #: appointment. A twenty-minute slot earns a fifth of what a
    #: hundred-minute slot earns, and an empty short slot is worth a
    #: fifth of what an empty long one is.
    fee_per_minute: float = 2.0

    #: What it costs the clinic to make one recovery call or send one
    #: reminder.
    recovery_call_cost: float = 12.0

    #: The share of a chronic no-show patient's bookings that a deposit
    #: would stop. A deposit does not stop all of them.
    deposit_effectiveness: float = 0.6

    #: The window the no-show history is measured over, in days. A
    #: no-show three years ago says nothing about this year.
    history_window_days: int = 180

    #: How many bookings a patient needs in the window before their
    #: no-show rate means anything.
    minimum_bookings_for_rate: int = 5

    #: The no-show rate at or above which a patient is a chronic
    #: no-show.
    chronic_no_show_rate: float = 0.3

    #: The share of the appointment fee taken as a deposit from a
    #: chronic no-show patient.
    deposit_percentage: float = 0.5

    #: The value bands the severity is cut at.
    critical_value: float = 400.0
    high_value: float = 200.0
    medium_value: float = 75.0

    #: The date the review is done as at.
    as_at: date | None = None


@dataclass(frozen=True, slots=True)
class Book:
    """The clinic's bookings and the policy they are judged against."""

    #: The clinicians the clinic pays.
    clinicians: tuple[Clinician, ...] = ()

    #: The slots in the diary.
    slots: tuple[Slot, ...] = ()

    #: The bookings made against those slots.
    bookings: tuple[Booking, ...] = ()

    #: The patients the clinic knows about.
    patients: tuple[Patient, ...] = ()

    #: The people waiting for an appointment.
    waitlist: tuple[WaitlistEntry, ...] = ()

    #: The business's own assumptions.
    policy: Policy = field(default_factory=Policy)

    def clinician(self, clinician_id: str) -> Clinician | None:
        """The clinician with this id, if the clinic has one."""
        for clinician in self.clinicians:
            if clinician.clinician_id == clinician_id:
                return clinician
        return None

    def slot(self, slot_id: str) -> Slot | None:
        """The slot with this id, if the diary has one."""
        for slot in self.slots:
            if slot.slot_id == slot_id:
                return slot
        return None

    def patient(self, patient_id: str) -> Patient | None:
        """The patient with this id, if the clinic has one."""
        for patient in self.patients:
            if patient.patient_id == patient_id:
                return patient
        return None

    def bookings_for_slot(self, slot_id: str) -> tuple[Booking, ...]:
        """The bookings made against one slot."""
        return tuple(
            booking for booking in self.bookings if booking.slot_id == slot_id
        )


@dataclass(frozen=True, slots=True)
class SlotAssessment:
    """What the tool worked out about one empty slot."""

    #: The slot that was booked and then lost.
    slot: Slot

    #: The booking that lost it.
    booking: Booking

    #: The patient who did not turn up.
    patient_id: str

    #: What happened to the slot.
    event: SlotEvent

    #: What the empty slot costs the clinic.
    slot_cost: float

    #: What the clinic misses in appointment fees.
    fee_loss: float

    #: What the clinic should do.
    action: Action

    #: Why.
    reason_text: str

    #: What to do about it.
    action_text: str

    #: What the money at stake is.
    severity: Severity

    #: The no-show fee the clinic may actually collect on this slot.
    #: A fee charged is not money in the bank, so this is the fee
    #: times the share that is collected.
    fee_collected: float = 0.0

    #: The waitlisted patient who can take the slot, if there is one.
    backfill_patient_id: str | None = None

    #: Why the waiting list could not take this slot, when it could
    #: not. The two reasons are different and the reader needs to know
    #: which one applies: nobody wants this kind of appointment is a
    #: fact about the clinic, and the slot is too close to fill is a
    #: fact about the clock.
    no_waitlist_reason: str = ""

    #: The chance that the waitlisted patient actually takes the slot.
    #: An offer is not a certainty: not everybody on a list answers the
    #: phone, so the money saved by a backfill is what the clinic can
    #: expect, not what it is guaranteed.
    backfill_probability: float = 0.0

    #: The money a recovery call would bring back.
    recovery_value: float = 0.0

    #: What the recovery call costs.
    recovery_cost: float = 0.0

    @property
    def money_at_stake(self) -> float:
        """What the reader weighs this slot by.

        This is the money the clinic loses on the slot, and it is the
        same figure the row prints and the same figure the severity is
        cut on. It is never the no-show rate: a rate is a fraction of
        the money by construction, so banding on it would measure how
        often the clinic is unlucky rather than how much it is out of
        pocket.

        The no-show fee the clinic may actually collect comes off it,
        because that money is already on its way into the clinic's
        account and calling it a loss would be counting it twice.

        A slot somebody on the waiting list took is not a loss at all,
        so it is worth nothing here. Its value is counted on the
        backfill line, where it is money the waiting list saved rather
        than money the clinic lost.
        """
        if self.event is SlotEvent.BACKFILLED:
            return 0.0
        return self.slot_cost + self.fee_loss - self.fee_collected

    @property
    def recoverable(self) -> bool:
        """Whether anybody on the waitlist can actually take the slot.

        A slot with nobody waiting for its kind of appointment is not
        recoverable, however much money it is worth. The chasing money
        has to be limited to the slots a waitlisted patient can take,
        or the report promises a recovery that cannot happen.
        """
        return self.backfill_patient_id is not None


@dataclass(frozen=True, slots=True)
class PatientAssessment:
    """What the tool worked out about one patient."""

    #: The patient.
    patient: Patient

    #: How many bookings the patient made in the window.
    bookings_in_window: int

    #: How many of those the patient did not turn up for.
    no_shows_in_window: int

    #: The no-show rate over the window, where there are enough
    #: bookings for it to mean something.
    no_show_rate: float | None

    #: Whether the patient is a chronic no-show.
    chronic: bool

    #: What a deposit would be worth to the clinic over the window.
    deposit_value: float = 0.0

    #: What the deposit would be, as a figure.
    deposit_amount: float = 0.0

    #: Whether the patient has already been asked for one.
    deposit_already_required: bool = False

    #: Why the patient is or is not a chronic no-show.
    reason_text: str = ""

    #: What to do about the patient.
    action_text: str = ""

    @property
    def amount_at_stake(self) -> float:
        """What the reader weighs this patient by.

        The money the patient costs the clinic over the window. On a
        patient who is not a chronic no-show there is nothing at stake
        beyond what their own slots say, and that is counted on the
        slots, so this is zero.
        """
        return self.deposit_value


#: What each booking status is called, in words.
_STATUS_NAMES = {
    BookingStatus.ATTENDED: "attended",
    BookingStatus.NO_SHOW: "no-show",
    BookingStatus.CANCELLED_BY_PATIENT: "cancelled by the patient",
    BookingStatus.CANCELLED_BY_CLINIC: "cancelled by the clinic",
    BookingStatus.LATE_CANCELLATION: "late cancellation",
}
