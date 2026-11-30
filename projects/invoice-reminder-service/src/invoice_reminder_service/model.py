"""
model.py -- invoices, their status, and the money they represent.

This module holds the data model and the pure arithmetic: how much is
owed, how old each invoice is, what a late invoice costs you in time,
and what a dunning schedule is worth.

Nothing here sends anything. The reminders are generated separately.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from enum import Enum


class InvoiceStatus(str, Enum):
    """Where an invoice sits in its life."""

    DRAFT = "draft"
    SENT = "sent"
    PARTIALLY_PAID = "partially_paid"
    PAID = "paid"
    OVERDUE = "overdue"
    DISPUTED = "disputed"
    WRITTEN_OFF = "written_off"


class ReminderStage(str, Enum):
    """Which step of the dunning ladder an invoice has reached.

    The ladder is deliberately conservative. Each stage is a step
    escalation, not a repeat: by the time a customer gets the third
    reminder they should be told what happens next, not nudged again.
    """

    NONE = "none"
    COURTESY = "courtesy"
    SECOND = "second"
    FINAL = "final"
    ESCALATION = "escalation"


#: How many days after the due date each stage begins.
STAGE_AFTER_DAYS: dict[ReminderStage, int] = {
    ReminderStage.COURTESY: 1,
    ReminderStage.SECOND: 7,
    ReminderStage.FINAL: 21,
    ReminderStage.ESCALATION: 45,
}

#: The stages in escalation order, excluding ``NONE``.
STAGE_ORDER: tuple[ReminderStage, ...] = (
    ReminderStage.COURTESY,
    ReminderStage.SECOND,
    ReminderStage.FINAL,
    ReminderStage.ESCALATION,
)


@dataclass(frozen=True)
class Invoice:
    """One invoice.

    Attributes:
        invoice_id: A stable identifier.
        customer: Who owes the money.
        amount: The face value of the invoice.
        issued_on: The day it was issued.
        due_on: The day it is due.
        paid_on: The day it was paid, if it has been.
        status: Where it sits in its life.
        dispute_reason: Set when the customer has contested it.
        contact_email: Where reminders should go.
        notes: Free text carried through to the reminder.
    """

    invoice_id: str
    customer: str
    amount: float
    issued_on: dt.date
    due_on: dt.date
    paid_on: dt.date | None = None
    status: InvoiceStatus = InvoiceStatus.SENT
    dispute_reason: str = ""
    contact_email: str = ""
    notes: str = ""

    def __post_init__(self) -> None:
        if self.amount < 0:
            raise ValueError("invoice amount cannot be negative")
        if self.due_on < self.issued_on:
            raise ValueError("due date cannot be before the issue date")
        if self.paid_on is not None and self.paid_on < self.issued_on:
            raise ValueError("payment date cannot be before the issue date")

    @property
    def is_paid(self) -> bool:
        """Whether the invoice has been settled."""
        return self.status is InvoiceStatus.PAID

    @property
    def is_open(self) -> bool:
        """Whether the invoice still needs collecting.

        Drafts have not been sent, written-off invoices are gone, and
        disputed invoices need a human rather than a reminder.
        """
        return self.status in {
            InvoiceStatus.SENT,
            InvoiceStatus.PARTIALLY_PAID,
            InvoiceStatus.OVERDUE,
        }

    def days_overdue(self, as_of: dt.date) -> int:
        """How many days past due the invoice is.

        Returns 0 when the invoice is not yet due, or has been paid.
        """
        if self.is_paid or self.status is InvoiceStatus.WRITTEN_OFF:
            return 0
        return max(0, (as_of - self.due_on).days)

    def days_since_issued(self, as_of: dt.date) -> int:
        """How long the invoice has been outstanding in total."""
        return max(0, (as_of - self.issued_on).days)

    def age_bucket(self, as_of: dt.date) -> str:
        """A coarse age label, useful for grouping and reporting."""
        days = self.days_overdue(as_of)
        if days == 0:
            return "current"
        if days <= 7:
            return "1-7 days late"
        if days <= 30:
            return "8-30 days late"
        if days <= 60:
            return "31-60 days late"
        return "60+ days late"


@dataclass(frozen=True)
class DunningPolicy:
    """How aggressively to chase.

    Attributes:
        stages: The ladder to climb, in order.
        grace_days: Days after the due date before the first reminder.
        stop_at_stage: The stage at which to stop sending reminders.
        minimum_amount: Never chase an invoice smaller than this.
        contact_after_final: Whether to switch to a human/collections
            once the final stage is reached.
        early_reminder_days: Send a heads-up this many days *before* the
            due date. Zero disables it.
    """

    stages: tuple[ReminderStage, ...] = STAGE_ORDER
    grace_days: int = 3
    stop_at_stage: ReminderStage = ReminderStage.FINAL
    minimum_amount: float = 0.0
    contact_after_final: bool = True
    early_reminder_days: int = 0

    def __post_init__(self) -> None:
        if self.grace_days < 0:
            raise ValueError("grace_days cannot be negative")
        if self.minimum_amount < 0:
            raise ValueError("minimum_amount cannot be negative")
        if self.early_reminder_days < 0:
            raise ValueError("early_reminder_days cannot be negative")

    def stage_for(self, days_overdue: int) -> ReminderStage:
        """Which stage an invoice this far overdue has reached.

        Returns ``NONE`` if it is not yet due, and the deepest stage it
        has qualified for otherwise.
        """
        if days_overdue <= 0:
            return ReminderStage.NONE
        reached = ReminderStage.NONE
        for stage in self.stages:
            threshold = self.grace_days + STAGE_AFTER_DAYS[stage]
            if days_overdue >= threshold:
                reached = stage
        return reached

    def should_escalate_to_human(self, days_overdue: int) -> bool:
        """Whether this invoice has run out of automated reminders."""
        if not self.contact_after_final:
            return False
        final = STAGE_AFTER_DAYS[ReminderStage.FINAL]
        return days_overdue >= self.grace_days + final

    def is_past_auto_send(self, days_overdue: int) -> bool:
        """Whether an invoice has aged beyond the auto-sending stage.

        This is deliberately separate from :meth:`should_escalate_to_human`.
        An invoice past the auto-send stage still needs *attention* -- it
        is simply no longer a template to fire. Dropping those invoices
        silently is the classic receivables leak: the ones you are
        most worried about are the ones nobody touches.
        """
        try:
            stop_index = self.stages.index(self.stop_at_stage)
        except ValueError:
            return False
        stage = self.stage_for(days_overdue)
        try:
            stage_index = self.stages.index(stage)
        except ValueError:
            return False
        return stage_index > stop_index


@dataclass(frozen=True)
class Reminder:
    """One reminder, ready to send.

    Attributes:
        invoice_id: The invoice it concerns.
        customer: Who it is for.
        stage: Which rung of the ladder this is.
        days_overdue: How late the invoice was when the reminder fired.
        subject: The subject line.
        body: The message body.
        amount_due: How much is owed.
        to_email: Where to send it.
        requires_human: Whether this should be handed to a person
            rather than sent automatically.
    """

    invoice_id: str
    customer: str
    stage: ReminderStage
    days_overdue: int
    subject: str
    body: str
    amount_due: float
    to_email: str = ""
    requires_human: bool = False
    is_handoff: bool = False

    @property
    def is_sendable(self) -> bool:
        """Whether this reminder is an email to the customer.

        A handoff is an internal note -- it goes to whoever owns
        collections, not to the customer. A reminder that has reached the
        end of the automatic ladder is still sendable, but it should be
        read by a person before it goes out.
        """
        return not self.is_handoff

    def as_dict(self) -> dict:
        """A JSON-friendly representation."""
        return {
            "invoice_id": self.invoice_id,
            "customer": self.customer,
            "stage": self.stage.value,
            "days_overdue": self.days_overdue,
            "subject": self.subject,
            "body": self.body,
            "amount_due": round(self.amount_due, 2),
            "to_email": self.to_email,
            "requires_human": self.requires_human,
            "is_handoff": self.is_handoff,
        }


@dataclass
class Portfolio:
    """A set of invoices and the policy applied to them.

    Attributes:
        invoices: Every invoice on the books.
        policy: The dunning policy.
        collected_on: Which day "now" is, for age calculations.
    """

    invoices: list[Invoice] = field(default_factory=list)
    policy: DunningPolicy = field(default_factory=DunningPolicy)
    collected_on: dt.date = field(default_factory=dt.date.today)

    def open_invoices(self) -> list[Invoice]:
        """Every invoice that still needs collecting, oldest first."""
        return sorted(
            (i for i in self.invoices if i.is_open),
            key=lambda i: i.due_on,
        )

    def overdue_invoices(self) -> list[Invoice]:
        """Open invoices that are past their due date."""
        return [i for i in self.open_invoices() if i.days_overdue(self.collected_on) > 0]

    def total_outstanding(self) -> float:
        """The face value of everything still owed."""
        return sum(i.amount for i in self.open_invoices())

    def total_overdue(self) -> float:
        """The face value of everything overdue."""
        return sum(i.amount for i in self.overdue_invoices())

    def total_paid(self) -> float:
        """The face value of everything settled."""
        return sum(i.amount for i in self.invoices if i.is_paid)

    def collection_rate(self) -> float:
        """The share of invoiced value that has been paid.

        Returns 0.0 when nothing has been invoiced, so a fresh portfolio
        does not report a 100% success rate.
        """
        total = sum(i.amount for i in self.invoices)
        if total <= 0:
            return 0.0
        return self.total_paid() / total

    def aging_buckets(self) -> dict[str, list[Invoice]]:
        """Open invoices grouped by how late they are."""
        buckets: dict[str, list[Invoice]] = {
            "current": [],
            "1-7 days late": [],
            "8-30 days late": [],
            "31-60 days late": [],
            "60+ days late": [],
        }
        for inv in self.open_invoices():
            buckets[inv.age_bucket(self.collected_on)].append(inv)
        return buckets

    def weighted_average_days_to_pay(self) -> float | None:
        """How long the paid invoices actually took, weighted by value.

        Returns None when nothing has been paid yet.
        """
        paid = [i for i in self.invoices if i.is_paid and i.paid_on is not None]
        if not paid:
            return None
        total_value = sum(i.amount for i in paid)
        if total_value <= 0:
            return None
        weighted = sum(
            (i.paid_on - i.issued_on).days * i.amount for i in paid  # type: ignore[operator]
        )
        return weighted / total_value

    def on_time_rate(self) -> float | None:
        """The share of paid invoices that were paid by the due date.

        Returns None when nothing has been paid yet.
        """
        paid = [i for i in self.invoices if i.is_paid and i.paid_on is not None]
        if not paid:
            return None
        on_time = sum(1 for i in paid if i.paid_on <= i.due_on)  # type: ignore[operator]
        return on_time / len(paid)
