"""
reminders.py -- turn overdue invoices into messages worth sending.

The tone ladder is the point of this module. A first reminder is a
courtesy; the second is a statement of fact; the third tells the
customer what happens next; the fourth hands the account to a human.

Every message names the amount, the invoice, the days late, and what
happens if nothing changes. A reminder that does not tell the customer
what happens next is just an annoyance.
"""

from __future__ import annotations

import datetime as dt

from .model import (
    DunningPolicy,
    Invoice,
    InvoiceStatus,
    Portfolio,
    Reminder,
    ReminderStage,
)


def _money(amount: float) -> str:
    """Format an amount the way it should appear in a message."""
    return f"${amount:,.2f}"


def _subject(invoice: Invoice, stage: ReminderStage, days_overdue: int) -> str:
    """The subject line for a reminder at a given stage."""
    if stage is ReminderStage.COURTESY:
        return f"Reminder: invoice {invoice.invoice_id} is due"
    if stage is ReminderStage.SECOND:
        return f"Overdue invoice {invoice.invoice_id} - {_money(invoice.amount)} outstanding"
    if stage is ReminderStage.FINAL:
        return f"Final notice: invoice {invoice.invoice_id}"
    return f"Escalation: invoice {invoice.invoice_id}"


def _body(invoice: Invoice, stage: ReminderStage, days_overdue: int) -> str:
    """The message body for a reminder at a given stage."""
    who = invoice.customer
    amount = _money(invoice.amount)
    ref = invoice.invoice_id
    due = invoice.due_on.strftime("%d %B %Y")
    late = (
        f"It is {days_overdue} day{'s' if days_overdue != 1 else ''} past due."
        if days_overdue > 0
        else ""
    )

    if stage is ReminderStage.COURTESY:
        return (
            f"Hi {who},\n\n"
            f"This is a friendly reminder that invoice {ref} for {amount} "
            f"was due on {due}. {late}\n\n"
            f"If you have already sent payment, please ignore this message.\n\n"
            f"Otherwise, you can pay online or reply to this email if there "
            f"is anything we can help with.\n\n"
            f"Thanks,\nAccounts"
        )

    if stage is ReminderStage.SECOND:
        return (
            f"Hi {who},\n\n"
            f"Invoice {ref} for {amount} remains unpaid. It was due on {due}. "
            f"{late}\n\n"
            f"Payment is needed to keep your account in good standing. If "
            f"payment is on its way, let us know the expected date and we "
            f"will note it against the invoice.\n\n"
            f"Regards,\nAccounts"
        )

    if stage is ReminderStage.FINAL:
        return (
            f"Hi {who},\n\n"
            f"This is a final reminder for invoice {ref} for {amount}, "
            f"which was due on {due}. {late}\n\n"
            f"If we do not receive payment within 7 days of this message, "
            f"the invoice will be passed to our collections team and may "
            f"affect your account status.\n\n"
            f"If you believe this invoice is wrong, or you are disputing it, "
            f"reply to this message now and we will pause collection while "
            f"we review it.\n\n"
            f"Regards,\nAccounts"
        )

    return (
        f"Hi {who},\n\n"
        f"Invoice {ref} for {amount} is {days_overdue} days overdue and has "
        f"been referred to our collections team. {due}\n\n"
        f"Please contact us to arrange payment. If there is a dispute, "
        f"raise it now and we will work through it with you.\n\n"
        f"Regards,\nAccounts"
    )


def _handoff_body(invoice: Invoice, days_overdue: int) -> str:
    """Body for an invoice that has aged past automatic reminders.

    This is not sent to the customer. It is the note that goes to
    whoever owns collections, so the invoice does not fall through the
    cracks just because the templates ran out.
    """
    return (
        f"Internal handoff -- invoice {invoice.invoice_id} for "
        f"{_money(invoice.amount)} ({invoice.customer}) is {days_overdue} days "
        f"past due and has passed the automatic reminder stage.\n\n"
        f"It needs a human decision: contact the customer directly, agree a "
        f"payment plan, or write it off."
    )


def _early_subject(invoice: Invoice) -> str:
    """Subject line for the pre-due-date heads-up."""
    return f"Invoice {invoice.invoice_id} is due on {invoice.due_on.strftime('%d %B %Y')}"


def _early_body(invoice: Invoice) -> str:
    """Body for the pre-due-date heads-up."""
    return (
        f"Hi {invoice.customer},\n\n"
        f"A quick note that invoice {invoice.invoice_id} for "
        f"{_money(invoice.amount)} is due on "
        f"{invoice.due_on.strftime('%d %B %Y')}.\n\n"
        f"No action is needed if you have it scheduled. If anything looks "
        f"wrong with the amount, tell us before the due date and we will "
        f"sort it out.\n\n"
        f"Thanks,\nAccounts"
    )


def reminder_for(invoice: Invoice, policy: DunningPolicy, as_of: dt.date) -> Reminder | None:
    """Build the reminder for one invoice, if one is due.

    Returns None when the invoice needs no contact: it is paid, not yet
    due, disputed, written off, below the policy minimum, or already at
    the stage the policy has stopped at.
    """
    if not invoice.is_open:
        return None

    days_overdue = invoice.days_overdue(as_of)

    # A heads-up before the due date, if the policy asks for one.
    if days_overdue == 0 and policy.early_reminder_days > 0:
        days_until_due = (invoice.due_on - as_of).days
        if days_until_due <= policy.early_reminder_days:
            return Reminder(
                invoice_id=invoice.invoice_id,
                customer=invoice.customer,
                stage=ReminderStage.NONE,
                days_overdue=0,
                subject=_early_subject(invoice),
                body=_early_body(invoice),
                amount_due=invoice.amount,
                to_email=invoice.contact_email,
            )
        return None

    if days_overdue == 0:
        return None

    if invoice.amount < policy.minimum_amount:
        return None

    stage = policy.stage_for(days_overdue)
    if stage is ReminderStage.NONE:
        return None

    # Past the auto-send stage: do not fire a template, but do not drop
    # the invoice either. It becomes a handoff to a person.
    if policy.is_past_auto_send(days_overdue):
        return Reminder(
            invoice_id=invoice.invoice_id,
            customer=invoice.customer,
            stage=stage,
            days_overdue=days_overdue,
            subject=f"Past auto-reminder stage: invoice {invoice.invoice_id}",
            body=_handoff_body(invoice, days_overdue),
            amount_due=invoice.amount,
            to_email=invoice.contact_email,
            requires_human=True,
            is_handoff=True,
        )

    requires_human = policy.should_escalate_to_human(days_overdue)

    return Reminder(
        invoice_id=invoice.invoice_id,
        customer=invoice.customer,
        stage=stage,
        days_overdue=days_overdue,
        subject=_subject(invoice, stage, days_overdue),
        body=_body(invoice, stage, days_overdue),
        amount_due=invoice.amount,
        to_email=invoice.contact_email,
        requires_human=requires_human,
    )


def generate_reminders(portfolio: Portfolio) -> list[Reminder]:
    """Build every reminder the portfolio calls for, most urgent first.

    Disputed invoices are skipped entirely: a collection reminder sent
    to a customer who has already contested the invoice makes the
    dispute worse.
    """
    reminders: list[Reminder] = []
    for invoice in portfolio.open_invoices():
        if invoice.status is InvoiceStatus.DISPUTED:
            continue
        reminder = reminder_for(invoice, portfolio.policy, portfolio.collected_on)
        if reminder is not None:
            reminders.append(reminder)

    # Most overdue first, and within that the most money.
    reminders.sort(key=lambda r: (-r.days_overdue, -r.amount_due))
    return reminders


def reminders_needing_human(reminders: list[Reminder]) -> list[Reminder]:
    """The subset that should go to a person rather than be auto-sent."""
    return [r for r in reminders if r.requires_human]
