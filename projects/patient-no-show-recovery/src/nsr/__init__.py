"""Patient no-show recovery.

A clinic books appointments into slots and some patients do not turn
up. Every one of those is an empty slot: the clinician is paid, the
room is blocked, and the appointment fee is not collected.

Some of the loss can be clawed back -- somebody on the waiting list can
be offered the slot, a patient who keeps not turning up can be asked
for a deposit, a reminder can be sent. Some of it cannot, and the most
useful thing a tool can say is "leave this one alone".

This package works out which empty slots are worth chasing, which
patients are worth a deposit, and which ones are not worth the effort.
"""

from nsr.engine import (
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
from nsr.model import (
    Action,
    Book,
    Booking,
    BookingStatus,
    Clinician,
    Patient,
    PatientAssessment,
    Policy,
    Slot,
    SlotAssessment,
    SlotEvent,
    Severity,
    WaitlistEntry,
)
from nsr.report import (
    render_book,
    render_report,
    render_slot,
    render_slots,
)

__all__ = [
    "Action",
    "Book",
    "Booking",
    "BookingStatus",
    "Clinician",
    "Patient",
    "PatientAssessment",
    "Policy",
    "Slot",
    "SlotAssessment",
    "SlotEvent",
    "Severity",
    "WaitlistEntry",
    "assess",
    "assess_patient",
    "assess_patients",
    "assess_slot",
    "backfilled_slot_count",
    "chaseable_slot_count",
    "chronic_patient_count",
    "lost_slot_count",
    "no_show_counts",
    "render_book",
    "render_report",
    "render_slot",
    "render_slots",
    "total_backfilled",
    "total_deposit_value",
    "total_recoverable",
    "total_slot_loss",
    "worst_severity",
]
